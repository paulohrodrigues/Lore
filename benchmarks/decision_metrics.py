"""Measure source coverage and call counts, independent of semantic answer grading."""

import json

from benchmarks.decision import Trial, decisions, generate
from benchmarks.fts5 import ROOT, Case
from benchmarks.natural import corpus


def compare(
    cases: list[Case],
    trials: list[Trial],
    initial: list[list[str]],
    expanded: list[list[str]],
) -> dict[str, dict[str, int]]:
    rows = list(zip(cases, trials, initial, expanded, strict=True))
    counts: dict[str, dict[str, int]] = {}
    for name in ("never", "selective", "always"):
        metrics = {
            "complete": 0,
            "found": 0,
            "calls": len(rows),
            "negative_searches": 0,
            "searches": 0,
            "lost_complete": 0,
            "gained_complete": 0,
        }
        for i, (case, trial, first, second) in enumerate(rows, 1):
            if (
                trial.question != i
                or len(first) != 3
                or second[:3] != first
                or not 3 <= len(second) <= 10
                or len(set(second)) != len(second)
            ):
                raise ValueError("Invalid decision record")
            search = name == "always" or (name == "selective" and trial.decision.search)
            metrics["searches"] += int(search)
            metrics["calls"] += int(search)
            if not case.expected:
                metrics["negative_searches"] += int(search)
                continue
            labels = set(case.expected)
            selected = second if search else first
            metrics["complete"] += int(labels <= set(selected))
            metrics["found"] += len(labels.intersection(selected))
            metrics["lost_complete"] += int(
                labels <= set(second) and not labels <= set(selected)
            )
            metrics["gained_complete"] += int(
                labels <= set(selected) and not labels <= set(first)
            )
        counts[name] = metrics
    return counts


def report() -> dict[str, dict[str, int]]:
    cases, pool = corpus(decision=True)
    allowed = {doc.id for doc in pool}
    initial = [p.ids for p in generate("first")]
    results = [
        json.loads(line)
        for line in (ROOT / "decision-always.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    if any(
        row["question"] != i or not set(row["ids"]) <= allowed or not row["answer"]
        for i, row in enumerate(results, 1)
    ):
        raise ValueError("Invalid expanded output")
    return compare(cases, decisions(), initial, [row["ids"] for row in results])


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
