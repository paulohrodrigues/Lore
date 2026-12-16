"""C19. Reuse ranked synthetic candidates with Lore's actual context packer."""

import json
import re
from collections import Counter
from collections.abc import Iterator
from functools import lru_cache

from benchmarks.clarification import mmr
from benchmarks.conflict_search import RESULTS as C16
from benchmarks.conflict_search import inputs
from benchmarks.conflict_tasks import fixture as conflicts
from benchmarks.evidence import Note, Project
from benchmarks.exception_report import Snapshot, decode
from benchmarks.exception_trial import RESULTS, Task, fixture
from benchmarks.hook_trial import verify
from benchmarks.prepare import memory
from benchmarks.scope_search import key
from benchmarks.version_search import fuse, lexical, shared_delivery
from lore.memory import Memory
from lore.recall import pack

BUDGET = 1750


def candidates(name: str) -> tuple[dict[str, str], list[Task], list[list[str]]]:
    if name == "profiles":
        texts, tasks = fixture()
        texts.update({key(t): t for t in shared_delivery().values()})
        data: Snapshot = json.loads(RESULTS.read_text())
        rows = decode(data, texts, tasks)
    elif name == "conflicts":
        texts, _, queries = inputs()
        dense: dict[str, list[str]] = json.loads((C16 / "dense.json").read_text())
        if set(dense) != set(queries) or any(
            len(r) != 128 or len(set(r)) != 128 or set(r) - texts.keys()
            for r in dense.values()
        ):
            raise ValueError("Invalid C16 ranking")
        tasks = [
            Task(
                "ambiguous" if c.conflict else "specific",
                c.question,
                tuple(map(key, c.conflict or c.required)),
            )
            for c in conflicts()[1]
        ]
        rows = [dense[t.question] for t in tasks]
    else:
        raise ValueError("Unknown dataset")
    bm = lexical(texts, [t.question for t in tasks], depth=128)
    return (
        texts,
        tasks,
        [fuse(bm[t.question], r, depth=128) for t, r in zip(tasks, rows, strict=True)],
    )


def rerank(q: str, ids: list[str], texts: dict[str, str]) -> list[str]:
    """Rerank by Jaccard similarity, preserving hyphenated identifiers and ties."""

    def words(text: str) -> set[str]:
        return set(re.findall(r"\w+(?:-\w+)*", text.casefold()))

    query = words(q)

    def score(k: str) -> float:
        doc = words(texts[k])
        return len(query & doc) / max(1, len(query | doc))

    return sorted(ids, key=score, reverse=True)


def policies(
    q: str, seeds: list[str], texts: dict[str, str]
) -> Iterator[tuple[str, list[str]]]:
    yield "fusion", seeds[:32]
    yield "mmr", mmr(seeds, texts)
    diverse = mmr(seeds, texts, weight=0.75)
    yield "mmr75", diverse
    yield "lexical", rerank(q, seeds[:32], texts)
    yield "diverse_lexical", rerank(q, diverse, texts)


class Packer:
    def __init__(self, name: str, texts: dict[str, str]):
        project = Project(name, 19, [], [])

        @lru_cache(maxsize=4096)
        def resolve(k: str) -> Memory:
            return memory(project, Note(k, texts[k]))

        self._memory = resolve
        self._project = project
        self._texts = texts

    def deliver(
        self, ids: list[str], budget: int = BUDGET
    ) -> tuple[list[str], int, int]:
        sources: dict[str, tuple[str, str, str]] = {}
        items: dict[str, Memory] = {}
        for k in ids:
            uid = self._project.uid(k)
            item = self._memory(k)
            sources[uid] = (k, self._texts[k], item.revision)
            items[uid] = item
        if len(items) != len(ids):
            raise ValueError("Repeated source")
        selected = {
            uid: (None, uid, 0, revision, text)
            for uid, (_, text, revision) in sources.items()
        }
        result = pack(list(items), [], [], selected, items.__getitem__, budget)
        size = len(result.context.encode())
        if size > budget or len(result.delivered) > 10:
            raise ValueError("Context limit exceeded")
        complete = verify(result.context, sources)
        return complete, len(result.delivered), size


def evaluate(name: str) -> dict[str, Counter[str]]:
    texts, tasks, rows = candidates(name)
    packer = Packer(name, texts)
    stats: dict[str, Counter[str]] = {}
    for task, row in zip(tasks, rows, strict=True):
        for method, ids in policies(task.question, row, texts):
            full, n, size = packer.deliver(ids)
            counts = stats.setdefault(method, Counter[str]())
            counts["bytes"] += size
            counts["partial"] += n - len(full)
            hits = len(set(task.targets).intersection(full))
            if task.kind == "ambiguous":
                counts["both"] += hits == 2
                counts["one"] += hits == 1
                counts["neither"] += hits == 0
                counts["nonempty"] += n > 0
            else:
                counts["complete"] += hits == len(task.targets)
                counts["hits"] += hits
                counts["returned"] += n
    return stats


if __name__ == "__main__":
    for name in ("conflicts", "profiles"):
        for method, counts in evaluate(name).items():
            print(name, method, dict(counts), flush=True)
