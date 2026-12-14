"""Recheck all recorded evidence, keeping partial and failed responses distinct."""

import json
import sys
from pathlib import Path
from typing import Any

from benchmarks import delivery, evidence, travel
from benchmarks.gemma_report import summarize
from benchmarks.gemma_trial import COMMERCE, TRAVEL
from benchmarks.quality import MIXED, measure
from benchmarks.quality_stress import generate_mixed
from benchmarks.quality_trial import DIGEST


def direct(project: evidence.Project, rows: list[dict[str, Any]]) -> dict[str, Any]:
    allowed = {n.key for n in project.notes if n.state == "shared"}
    full: list[list[str]] = []
    total = negative = 0
    for i, (q, row) in enumerate(zip(project.questions, rows, strict=True)):
        keys: list[str] = row["delivered"]
        if (
            row["case"] != i
            or not set(row["evidence"]).issubset(keys)
            or not allowed.issuperset(keys)
            or len(keys) > 10
            or len(keys) != len(set(keys))
        ):
            raise ValueError("Unexpected packed context")
        full.append(row["evidence"])
        total += len(keys)
        negative += not q.keys and bool(keys)
    result = measure(project, full)
    result["partial"] = total - result["returned"]
    result["all_items"] = total
    result["negative"] = negative
    return result


def report(folder: Path) -> None:
    project = delivery.generate()
    mixed = generate_mixed()
    if (
        project.digest() != DIGEST
        or mixed.digest() != MIXED
        or evidence.generate().digest() != COMMERCE
        or travel.generate().digest() != TRAVEL
    ):
        raise ValueError("Corpus drift")
    for variant in ("inline", "subject"):
        rows = [
            json.loads(line)
            for line in (folder / f"{variant}-untimed.jsonl").read_text().splitlines()
        ]
        print(variant, "untimed", direct(project, rows))
        timed = [
            json.loads(line)
            for line in (folder / f"{variant}-hook.jsonl").read_text().splitlines()
        ]
        print(variant, summarize(project, timed[:300], "initial"))
        print(variant, summarize(project, timed[300:], "warm"))
    for corpus in (evidence.generate(), travel.generate(), mixed):
        results = json.loads((folder / f"{corpus.name}.json").read_text())
        gaps = [0.05] if corpus.name == "mixed" else [0, 0.01, 0.025, 0.05, 0.1]
        if set(results) != {
            f"{style}-{gap}" for gap in gaps for style in ("raw", "formatted")
        }:
            raise ValueError("Missing or extra ranking policy")
        for policy, lists in results.items():
            print(corpus.name, policy, measure(corpus, lists))


if __name__ == "__main__":
    report(Path(sys.argv[1]))
