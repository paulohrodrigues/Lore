"""Validate case order, evidence and scores before summarizing hook observations."""

import json
import sys
from math import ceil, isfinite
from pathlib import Path
from typing import Any

from benchmarks import evidence, travel
from benchmarks.gemma_trial import COMMERCE, TRAVEL


def summarize(
    project: evidence.Project, rows: list[dict[str, Any]], cycle: str
) -> dict[str, Any]:
    allowed = {n.key for n in project.notes if n.state == "shared"}
    times: list[float] = []
    hits: dict[str, int] = {}
    errors = negative = empty = 0
    for i, (question, row) in enumerate(zip(project.questions, rows, strict=True)):
        keys: list[str] = row["evidence"]
        status = row["status"]
        if (
            row["cycle"] != cycle
            or row["case"] != i
            or row["category"] != question.category
            or status not in ("returned", "empty", "error")
            or not isfinite(row["ms"])
            or row["ms"] < 0
            or len(keys) > 10
            or len(keys) != len(set(keys))
            or not allowed.issuperset(keys)
            or (status != "returned" and keys)
        ):
            raise ValueError(f"Invalid observation {i}")
        complete = (
            set(question.keys).issubset(keys) if question.keys else status == "empty"
        )
        if complete is not row["complete"]:
            raise ValueError(f"Wrong score {i}")
        times.append(row["ms"])
        if question.keys:
            hits[question.category] = hits.get(question.category, 0) + complete
        else:
            negative += status == "returned"
            empty += status == "empty"
        errors += status == "error"
    times.sort()
    return {
        "cycle": cycle,
        "positives": sum(hits.values()),
        "negative_returns": negative,
        "abstentions": empty,
        "errors": errors,
        "ms": [times[ceil(p * len(times)) - 1] for p in (0.5, 0.95, 0.99)],
        "groups": hits,
    }


def report(folder: Path) -> None:
    for name in (
        "candidate-commerce",
        "base-travel",
        "candidate-travel",
        "inline-travel",
    ):
        dev = name.endswith("commerce")
        project = evidence.generate() if dev else travel.generate()
        if project.digest() != (COMMERCE if dev else TRAVEL):
            raise ValueError("Unexpected project")
        rows = [
            json.loads(line)
            for line in (folder / f"{name}.jsonl").read_text().splitlines()
        ]
        for cycle, group in (("initial", rows[:300]), ("warm", rows[300:])):
            print(name, json.dumps(summarize(project, group, cycle)))


if __name__ == "__main__":
    report(Path(sys.argv[1]))
