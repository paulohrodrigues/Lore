"""Replay the v1 abstention decision from the two CPU development runs."""

import hashlib
import json
from pathlib import Path
from typing import Any

from benchmarks.fts5 import ROOT
from lore.retrieval import MODEL, REVISION, accepts

CORPUS = "7f8c337860629eeca7d0cc72214b2d0ec88499a706a0cab4a3c2aeff829b6600"
PAIRS = "134b66e087809644d63a576ad21d54c7f8c240eb2ca7c7479ecf2fbddf569354"


def load(path: Path, digest: str) -> dict[str, Any]:
    (row,) = (
        data
        for line in path.read_text(encoding="utf-8").splitlines()
        if (data := json.loads(line))["variant"] == MODEL
    )
    if (row["revision"], row["split"], row["sha256"]) != (REVISION, "dev", digest):
        raise ValueError("Unexpected development run")
    return row


def replay() -> dict[str, dict[str, int]]:
    source, labels, extra = [
        (ROOT / name).read_text(encoding="utf-8")
        for name in ("memories.jsonl", "queries.jsonl", "pairs.jsonl")
    ]
    for text, digest in ((labels, CORPUS), (labels + "\0" + extra, PAIRS)):
        if hashlib.sha256((source + "\0" + text).encode()).hexdigest() != digest:
            raise ValueError("Corpus changed")
    dev = load(ROOT / "dev-cpu.jsonl", CORPUS)
    pairs = load(ROOT / "pairs-cpu.jsonl", PAIRS)
    return {
        "dev": count([(q["expected"], q["first"], q["score"]) for q in dev["queries"]]),
        "pairs": count(
            [
                (expected, first, signals["score"])
                for expected, first, signals in pairs["results"]
            ]
        ),
    }


def count(rows: list[tuple[list[str], dict[str, str | None], float]]) -> dict[str, int]:
    correct = missed = false_positive = abstained = 0
    for expected, first, score in rows:
        # Logs store only the two possible winners, not full rankings.
        strict, rrf = first["fts5"], first["rrf"]
        result = rrf if accepts(score) else strict
        if expected:
            correct += result in expected
            missed += result is None
        else:
            false_positive += result is not None
            abstained += result is None
    return {
        "correct": correct,
        "missed": missed,
        "false_positive": false_positive,
        "abstained": abstained,
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
