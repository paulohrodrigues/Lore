"""Replay C20 without loading models. Errors never count as valid abstentions."""

import json
from collections import Counter
from math import ceil, isfinite, log2, sqrt
from pathlib import Path
from typing import TypedDict

from benchmarks.evidence import Project
from benchmarks.field_service import generate
from benchmarks.field_trial import DIGEST

RESULTS = Path(__file__).with_name("field-results")


class Observation(TypedDict):
    case: int
    cycle: str
    status: str
    category: str
    ms: float
    complete: bool
    evidence: list[str]
    delivered: list[str]
    bytes: int


def interval(n: int, total: int) -> tuple[float, float]:
    z = 1.96
    p = n / total
    center = p + z * z / (2 * total)
    width = z * sqrt((p * (1 - p) + z * z / (4 * total)) / total)
    return tuple_limits(center, width, 1 + z * z / total)


def tuple_limits(center: float, width: float, scale: float) -> tuple[float, float]:
    return round(100 * (center - width) / scale, 1), round(
        100 * (center + width) / scale, 1
    )


def score(project: Project, rows: list[Observation], cycle: str) -> Counter[str]:
    eligible = {n.key for n in project.notes if n.state == "shared"}
    stats = Counter[str]()
    for i, (q, r) in enumerate(zip(project.questions, rows, strict=True)):
        evidence = r["evidence"]
        ids = r["delivered"]
        returned = r["status"] == "returned"
        error = r["status"] == "error"
        expected = set(q.keys)
        ok = expected <= set(evidence) if expected else r["status"] == "empty"
        if (
            r["case"] != i
            or r["cycle"] != cycle
            or q.category != r["category"]
            or r["status"] not in {"returned", "empty", "error"}
            or type(r["bytes"]) is not int
            or not 0 <= r["bytes"] <= 1750
            or (r["bytes"] > 0) != returned
            or bool(ids) != returned
            or len(ids) > 10
            or len(set(ids)) != len(ids)
            or len(set(evidence)) != len(evidence)
            or not set(evidence) <= set(ids) <= eligible
            or not isfinite(r["ms"])
            or r["ms"] < 0
            or r["complete"] is not ok
        ):
            raise ValueError(f"Invalid observation {i}")
        stats["delivered"] += len(ids)
        stats["partial"] += len(ids) - len(evidence)
        stats["hits"] += len(expected.intersection(evidence))
        stats["bytes"] += r["bytes"]
        stats[q.category + "_ok"] += ok
        if expected:
            stats["complete"] += ok
            stats["positive_errors"] += error
        else:
            stats["abstained"] += ok
            stats["negative_errors"] += error
            stats["negative_returns"] += returned
            stats[q.category + "_returned"] += returned
    return stats


def ranking(project: Project, rows: list[Observation]) -> tuple[float, float, float]:
    """Macro source coverage, reciprocal rank and binary nDCG on supported requests."""
    coverage = reciprocal = ndcg = 0.0
    total = 0
    for q, r in zip(project.questions, rows, strict=True):
        if not q.keys:
            continue
        total += 1
        relevant = set(r["evidence"]).intersection(q.keys)
        ranks = [i for i, k in enumerate(r["delivered"], 1) if k in relevant]
        coverage += len(ranks) / len(q.keys)
        reciprocal += 1 / ranks[0] if ranks else 0
        ideal = sum(1 / log2(i + 2) for i in range(len(q.keys)))
        ndcg += sum(1 / log2(i + 1) for i in ranks) / ideal
    return coverage / total, reciprocal / total, ndcg / total


def report(path: Path, *, project: Project | None = None, digest: str = DIGEST) -> None:
    project = project or generate()
    if project.digest() != digest:
        raise ValueError("Fixture changed")
    data: list[Observation] = [
        json.loads(line) for line in path.read_text().splitlines()
    ]
    n = len(project.questions)
    if len(data) != 2 * n:
        raise ValueError("Incomplete cycles")
    for cycle, rows in (("initial", data[:n]), ("warm", data[n:])):
        counts = score(project, rows, cycle)
        times = sorted(r["ms"] for r in rows)
        print(path.name, cycle, dict(counts))
        print("coverage MRR nDCG", ranking(project, rows))
        print("first ms", rows[0]["ms"])
        print("p50 p95 p99", [times[ceil(p * n) - 1] for p in (0.5, 0.95, 0.99)])
        print(
            "coverage abstention negative returns",
            interval(counts["complete"], 200),
            interval(counts["abstained"], 100),
            interval(counts["negative_returns"], 100),
        )


if __name__ == "__main__":
    for name in ("base", "candidate"):
        report(RESULTS / f"{name}.jsonl")
