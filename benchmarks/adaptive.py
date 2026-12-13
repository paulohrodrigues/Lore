"""Replay verified dense rankings and measure context budgets on dev only."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from benchmarks.artifacts import MANIFEST
from benchmarks.distractors import distractors
from benchmarks.fts5 import ROOT, Case, Document, materialize
from benchmarks.multi import coverage, interleave, parts
from benchmarks.ranking import partial
from lore.index import database, rebuild


def policies(
    split: list[str], whole: list[str], lexical: list[str]
) -> dict[str, list[str]]:
    # Preserve the three split leaders even when expanding the context.
    prefix = split[:3]
    overlap = len(set(prefix).intersection(whole[:3]))
    limit = (10, 5, 3, 3)[overlap]
    dense = interleave([whole, split])
    hybrid = interleave([lexical, whole, split])

    def expand(tail: list[str]) -> list[str]:
        return list(dict.fromkeys(prefix + tail))[:10]

    return {
        "split3": prefix,
        "split5": split[:5],
        "split10": split[:10],
        "combined10": dense[:10],
        "dense10": expand(dense),
        "hybrid10": expand(hybrid),
        "adaptive_split": split[:limit],
        "adaptive": expand(dense)[:limit],
        "adaptive_hybrid": expand(hybrid)[:limit],
    }


def lexical_lists(docs: list[Document], cases: list[Case]) -> list[list[str]]:
    with TemporaryDirectory(prefix="lore-bm25-") as folder:
        records, eligible = materialize(Path(folder), "loja", docs)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            return [
                interleave([list(partial(db, q, eligible)) for q in parts(c.query)])[
                    :10
                ]
                for c in cases
            ]


def validate(hits: list[list[str]], count: int, allowed: set[str]) -> None:
    if len(hits) != count or any(
        len(row) != 10 or len(set(row)) != 10 or not set(row) <= allowed for row in hits
    ):
        raise ValueError("Invalid replay data")


def evaluate(
    cases: list[Case],
    sizes: dict[str, int],
    split: list[list[str]],
    whole: list[list[str]],
    lexical: list[list[str]],
) -> dict[str, Any]:
    validate(split, len(cases), set(sizes))
    validate(whole, len(cases), set(sizes))
    selections = [
        policies(s, w, l) for s, w, l in zip(split, whole, lexical, strict=True)
    ]
    results: dict[str, Any] = {}
    for key in selections[0]:
        hits = [row[key] for row in selections]
        results[key] = {
            **coverage(cases, hits, 10),
            "positions": sum(map(len, hits)),
            "bytes": sum(sizes[i] for row in hits for i in row),
            "hits": hits,
        }
    return results


def run() -> dict[str, Any]:
    source = (ROOT / "memories.jsonl").read_text(encoding="utf-8")
    labels = (ROOT / "multi.jsonl").read_text(encoding="utf-8")
    raw = (ROOT / "multi-cpu.jsonl").read_text(encoding="utf-8")
    docs = [Document.model_validate_json(line) for line in source.splitlines()]
    pool = [d for d in docs if d.project == "loja" and d.status == "active"]
    cases = [Case.model_validate_json(line) for line in labels.splitlines()]
    if any(
        c.split != "dev"
        or c.project != "loja"
        or not c.expected
        or not set(c.expected) <= {d.id for d in pool}
        for c in cases
    ):
        raise ValueError("Invalid labels")
    noise = distractors()
    digest = hashlib.sha256((source + "\0" + labels).encode()).hexdigest()
    noise_digest = hashlib.sha256("\n".join(d.text for d in noise).encode()).hexdigest()
    models = {"mini-uint8": "mini", "bge-fp32": "bge-full"}
    records = [json.loads(line) for line in raw.splitlines()]
    if sorted(r["variant"] for r in records) != sorted(models):
        raise ValueError("Missing or duplicate model")
    for r in records:
        if (
            r["revision"] != MANIFEST[models[r["variant"]]].revision
            or r["sha256"] != digest
            or r["noise_sha256"] != noise_digest
        ):
            raise ValueError("Stale replay")
    scales: dict[str, Any] = {}
    for n in (0, 256, 1024, 2048):
        batch = pool + noise[:n]
        sizes = {d.id: len(d.text.encode()) for d in batch}
        lexical = lexical_lists(batch, cases)
        scale = str(len(batch))
        scales[scale] = {}
        for record in records:
            hits = record["scales"][scale]["hits"]
            scales[scale][record["variant"]] = evaluate(
                cases, sizes, hits["split"], hits["whole"], lexical
            )
    return {
        "input_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "sqlite": sqlite3.sqlite_version,
        "scales": scales,
    }


if __name__ == "__main__":
    print(json.dumps(run()))
