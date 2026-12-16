"""Compare full-question retrieval under C20's unchanged delivery budget."""

import json
import sys
from pathlib import Path
from typing import cast

from benchmarks.evidence import Project
from benchmarks.field_answers import correct, prompts, sample
from benchmarks.field_hook import select
from benchmarks.field_report import Observation, ranking, score
from benchmarks.field_service import generate
from benchmarks.field_trial import DIGEST
from benchmarks.field_volume import volume
from benchmarks.hook_trial import verify
from benchmarks.peers import check, eligible
from benchmarks.prepare import memory
from benchmarks.rank_tools import mmr
from benchmarks.scope_search import key
from lore.recall import pack

HERE = Path(__file__).with_name("field-peers")
ENGINES = ("ai", "chroma", "mem0", "mem0-bm25", "graphiti", "qmd-dense")


def export(folder: Path) -> None:
    p = generate()
    if p.digest() != DIGEST:
        raise ValueError("Project changed")
    notes = folder / "notes"
    notes.mkdir()
    for n in p.notes:
        if n.state == "shared":
            (notes / f"{p.uid(n.key)}.md").write_text(
                memory(p, n).body, encoding="utf8"
            )
    data = {"questions": [q.prompt for q in p.questions], "sample": sample(p)}
    with (folder / "data.json").open("x") as out:
        json.dump(data, out)


def collect(p: Project, folder: Path, engine: str) -> None:
    if engine not in ENGINES:
        raise ValueError("Unknown engine")
    data = json.loads((folder / "data.json").read_text())
    if data != {"questions": [q.prompt for q in p.questions], "sample": sample(p)}:
        raise ValueError("Questions changed")
    ids = {uid: i for i, uid in enumerate(eligible(p))}
    allowed = set(ids)
    ranks: list[list[str]] = json.loads((folder / f"{engine}.json").read_text())
    lines = [p.digest()]
    for row, _ in zip(ranks, p.questions, strict=True):
        check(row, allowed)
        lines.append(json.dumps([ids[k] for k in row], separators=(",", ":")))
    with (HERE / f"{engine}.txt").open("x") as out:
        out.write("\n".join(lines) + "\n")


def decode(p: Project, path: Path) -> list[list[str]]:
    digest, *lines = path.read_text().splitlines()
    if digest != DIGEST or p.digest() != digest or len(lines) != len(p.questions):
        raise ValueError("Invalid project or query count")
    ids = eligible(p)
    allowed = set(ids)
    ranks: list[list[str]] = []
    for line in lines:
        indices: object = json.loads(line)
        if not isinstance(indices, list) or any(
            type(i) is not int or not 0 <= i < len(ids)
            for i in cast(list[int], indices)
        ):
            raise ValueError("Invalid position")
        row = [ids[i] for i in cast(list[int], indices)]
        check(row, allowed)
        ranks.append(row)
    return ranks


def deliver(p: Project, ranks: list[list[str]]) -> list[Observation]:
    # Every frame in this frozen corpus has the same UUID, revision and
    # metadata widths. Even ten empty frames exceed the byte limit.
    used = {uid for row in ranks for uid in row[:10]}
    notes = [n for n in p.notes if n.state == "shared" and p.uid(n.key) in used]
    items = {p.uid(n.key): memory(p, n) for n in notes}
    sources = {
        p.uid(n.key): (n.key, n.text, items[p.uid(n.key)].revision) for n in notes
    }
    rows: list[Observation] = []
    for i, (q, row) in enumerate(zip(p.questions, ranks, strict=True)):
        row = row[:10]
        selected = {k: (None, k, 0, sources[k][2], sources[k][1]) for k in row}
        result = pack(row, [], [], selected, items.__getitem__, 1750)
        hits = verify(result.context, sources)
        rows.append(
            Observation(
                case=i,
                cycle="initial",
                category=q.category,
                status="returned" if result.context else "empty",
                ms=0,
                delivered=[sources[k][0] for k in result.delivered],
                evidence=hits,
                bytes=len(result.context.encode()),
                complete=set(q.keys) <= set(hits) if q.keys else not result.context,
            )
        )
    return rows


def diagnostics(engine: str) -> None:
    p = generate()
    ranks = decode(p, HERE / f"{engine}.txt")
    texts = {p.uid(n.key): n.text for n in p.notes if n.state == "shared"}
    for diverse in (False, True):
        gated = [
            select(q.prompt, mmr(row, texts, weight=0.75) if diverse else row, texts)
            for q, row in zip(p.questions, ranks, strict=True)
        ]
        counts = score(p, deliver(p, gated), "initial")
        print(
            engine,
            "MMR + code" if diverse else "code only",
            counts["complete"],
            counts["negative_returns"],
            counts["hits"],
            counts["delivered"],
        )
    for depth in (6, 10, 50):
        print(
            engine,
            depth,
            sum(
                bool(q.keys) and {p.uid(k) for k in q.keys} <= set(row[:depth])
                for q, row in zip(p.questions, ranks, strict=True)
            ),
        )


def scale(size: int, *, collapse: bool = False) -> list[tuple[int, int]]:
    prefix = "collapse" if collapse else "scale"
    labels = ("original", "collapsed") if collapse else ("dense", "chroma", "policy")
    metrics: list[tuple[int, int]] = []
    p = volume(size)
    digest, *lines = (HERE / f"{prefix}-{size}.jsonl").read_text().splitlines()
    if json.loads(digest) != p.digest() or len(lines) != len(p.questions):
        raise ValueError("Scale fixture mismatch")
    ids = eligible(p)
    allowed = set(ids)
    columns: list[list[list[str]]] = [[] for _ in labels]
    if collapse:
        original = (HERE / f"scale-{size}.jsonl").read_text().splitlines()
        if (
            original[0] != digest
            or len(original) != len(lines) + 1
            or any(
                json.loads(line)[0] != json.loads(base)[2]
                for line, base in zip(lines, original[1:], strict=True)
            )
        ):
            raise ValueError("Unpaired comparison")
    for line in lines:
        record: list[list[int]] = json.loads(line)
        for col, indices in zip(columns, record, strict=True):
            if any(type(i) is not int or not 0 <= i < len(ids) for i in indices):
                raise ValueError("Invalid scaled rank")
            row = [ids[i] for i in indices]
            check(row, allowed, 10)
            col.append(row)
    for name, ranks in zip(labels, columns, strict=True):
        stats = score(p, deliver(p, ranks), "initial")
        metrics.append((stats["complete"], stats["negative_returns"]))
        print(
            size,
            name,
            stats["complete"],
            stats["negative_returns"],
            stats["hits"],
            stats["delivered"],
        )

    return metrics


def replay(engine: str) -> list[Observation]:
    p = generate()
    ranks = decode(p, HERE / f"{engine}.txt")
    rows = deliver(p, ranks)
    counts = score(p, rows, "initial")
    print(engine, dict(counts), ranking(p, rows))
    return rows


def answers(engine: str, rows: list[Observation]) -> tuple[int, int, int]:
    p = generate()
    replies = json.loads((HERE / f"{engine}.json").read_text())
    messages = prompts(rows)
    if replies.keys() != messages.keys():
        raise ValueError("Missing reply")
    supported = negative = tokens = 0
    for label, msg in messages.items():
        r = replies[label]
        if (
            r["model"] != "gpt-6.3-astra"
            or r["prompt_hash"] != key(msg)
            or type(r["tokens"]) is not int
            or r["tokens"] < 1
        ):
            raise ValueError("Unexpected response metadata")
        i = int(label)
        tokens += r["tokens"]
        if correct(p, i, r["answer"], rows[i]["evidence"]):
            if p.questions[i].keys:
                supported += 1
            else:
                negative += 1
    return supported, negative, tokens


if __name__ == "__main__":
    if sys.argv[1:2] == ["--export"]:
        export(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["--scale"]:
        for size in (1000, 10000, 100000):
            scale(size)
        scale(100000, collapse=True)
    elif len(sys.argv) > 1:
        collect(generate(), Path(sys.argv[1]), sys.argv[2])
    else:
        for name in ENGINES:
            print(name, answers(name, replay(name)))
            diagnostics(name)
