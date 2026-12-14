"""Compare synthetic ranking policies without deadlines, with identical packing."""

import json
import sys
from importlib import import_module
from itertools import batched
from pathlib import Path
from typing import Any

from benchmarks import evidence, gemma, gemma_formats, subjects, travel
from benchmarks.gemma_trial import COMMERCE, TRAVEL
from benchmarks.hook_trial import verify
from benchmarks.prepare import memory
from benchmarks.quality_stress import generate_mixed
from benchmarks.subject_hook import GAP
from lore.recall import pack


def measure(project: evidence.Project, results: list[list[str]]) -> dict[str, Any]:
    eligible = {n.key for n in project.notes if n.state == "shared"}
    hits = positive = negative = returned = required = 0
    by_group: dict[str, int] = {}
    for q, keys in zip(project.questions, results, strict=True):
        if (
            len(set(keys)) != len(keys)
            or len(keys) > 10
            or not eligible.issuperset(keys)
        ):
            raise ValueError("Invalid evidence")
        hits += len(set(q.keys).intersection(keys))
        returned += len(keys)
        required += len(q.keys)
        if q.keys:
            success = set(q.keys).issubset(keys)
            positive += success
            by_group[q.category] = by_group.get(q.category, 0) + success
        else:
            negative += bool(keys)
    return {
        "complete": positive,
        "negative": negative,
        "relevant": hits,
        "required": required,
        "returned": returned,
        "groups": by_group,
    }


def compare(
    project: evidence.Project,
    root: Path,
    gaps: list[float],
    shortlist: Path | None = None,
    width: int = 10,
) -> dict[str, list[list[str]]]:
    np = import_module("numpy")
    notes = {n.key: n for n in project.notes if n.state == "shared"}
    texts = {k: n.text for k, n in notes.items()}
    groups = subjects.group(texts)
    catalog = set(groups)
    cases = [subjects.parse(q.prompt, catalog) for q in project.questions]
    queries = sorted({q for case in cases if case for q in case.clauses})
    views = sorted({view for index in groups.values() for view in index})
    model = root / "embeddinggemma-300M-Q8_0.gguf"
    vectors = np.asarray(gemma_formats.encode(model, queries), dtype="float32")
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    provider = gemma.local(root)
    encode: Any = provider.encode
    docs = np.concatenate(
        [encode(list(batch), documents=True) for batch in batched(views, 8)]
    )
    docs /= np.linalg.norm(docs, axis=1, keepdims=True)
    scores = vectors @ docs.T
    if scores.shape != (2 * len(queries), len(views)) or not np.isfinite(scores).all():
        raise ValueError("Invalid ranking matrix")
    print(
        project.name,
        len(groups),
        len(views),
        len(queries),
        sum(bool(c) for c in cases),
        flush=True,
    )
    if shortlist is not None:
        if project.digest() != MIXED:
            raise ValueError("Stress test only")
        with shortlist.open("x") as stream:
            json.dump(
                {
                    query: sorted(
                        {
                            views[int(k)]
                            for row in scores[j * 2 : j * 2 + 2]
                            for k in np.argsort(-row, kind="stable")[:width]
                        }
                    )
                    for j, query in enumerate(queries)
                },
                stream,
            )
    keys = {project.uid(k): k for k in notes}
    items = {uid: memory(project, notes[k]) for uid, k in keys.items()}
    sources = {uid: (k, texts[k], items[uid].revision) for uid, k in keys.items()}
    selected = {
        uid: (None, uid, 0, rev, text) for uid, (_, text, rev) in sources.items()
    }
    cache: dict[tuple[str, ...], list[str]] = {}
    output: dict[str, list[list[str]]] = {}
    for offset, style in enumerate(("raw", "formatted")):
        ranks: dict[str, list[tuple[str, float]]] = {}
        for j, q in enumerate(queries):
            row = scores[2 * j + offset]
            ranks[q] = [
                (views[i], float(row[i])) for i in np.argsort(-row, kind="stable")
            ]
        for gap in gaps:
            observations: list[list[str]] = []
            for case in cases:
                candidates = subjects.select(case, groups, ranks, gap) if case else []
                ids = tuple(project.uid(k) for k in candidates)
                if ids not in cache:
                    packed = pack(list(ids), [], [], selected, items.__getitem__, 1750)
                    if len(packed.delivered) != len(verify(packed.context, sources)):
                        raise ValueError("Partial passage")
                    cache[ids] = verify(packed.context, sources)
                observations.append(cache[ids])
            name = f"{style}-{gap}"
            print(name, measure(project, observations), flush=True)
            output[name] = observations
    return output


MIXED = "8b599d08e69f6ccf3826c523602253dea988e82a56f4f2578b4c0636d1d5c863"

if __name__ == "__main__":
    name, models, target = sys.argv[1:]
    builder, digest = {
        "commerce": (evidence.generate, COMMERCE),
        "travel": (travel.generate, TRAVEL),
        "mixed": (generate_mixed, MIXED),
    }[name]
    project = builder()
    if project.digest() != digest:
        raise ValueError("Unexpected project")
    data = compare(
        project, Path(models), [GAP] if name == "mixed" else [0, 0.01, 0.025, 0.05, 0.1]
    )
    with Path(target).open("x") as file:
        json.dump(data, file)
