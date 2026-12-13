"""Measure the production lexical search on the synthetic development split."""

import hashlib
import json
import math
import platform
import sqlite3
import statistics
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any

from lore.evaluation import AS_OF, VERSION, Case, Document, materialize, metrics
from lore.index import rebuild, search

__all__ = [
    "AS_OF",
    "ROOT",
    "VERSION",
    "Case",
    "Document",
    "evaluate",
    "materialize",
    "metrics",
]

ROOT = Path(__file__).parent


def evaluate() -> dict[str, Any]:
    source = (ROOT / "memories.jsonl").read_text(encoding="utf-8")
    labels = (ROOT / "queries.jsonl").read_text(encoding="utf-8")
    docs = [Document.model_validate_json(line) for line in source.splitlines()]
    cases = [
        case
        for line in labels.splitlines()
        if (case := Case.model_validate_json(line)).split == "dev"
    ]
    results: list[tuple[list[str], list[str]]] = []
    details: list[dict[str, Any]] = []
    elapsed: list[float] = []
    with TemporaryDirectory(prefix="lore-fts5-") as folder:
        records, eligible = materialize(Path(folder), "loja", docs)
        start = perf_counter_ns()
        inventory = rebuild(records)
        build_ms = (perf_counter_ns() - start) / 1e6
        for case in cases:
            if case.project != records.project or not set(case.expected).issubset(
                eligible.values()
            ):
                raise ValueError("Rótulo fora do projeto ou sem evidência ativa.")
            start = perf_counter_ns()
            hits = search(records, case.query, 50, now=AS_OF)
            elapsed.append((perf_counter_ns() - start) / 1e6)
            # Fail closed if the engine returns an unknown or obsolete ID.
            ranked = [eligible[hit["id"]] for hit in hits]
            results.append((case.expected, ranked))
            details.append(
                {"query": case.query, "expected": case.expected, "ranked": ranked}
            )
    return {
        "corpus": VERSION,
        "sha256": hashlib.sha256((source + "\0" + labels).encode()).hexdigest(),
        "split": "dev",
        "engine": "FTS5",
        "sqlite": sqlite3.sqlite_version,
        "python": platform.python_version(),
        "system": platform.system(),
        "arch": platform.machine(),
        **inventory,
        "eligible": len(eligible),
        "metrics": metrics(results),
        "ms": {
            "build": build_ms,
            "p50": statistics.median(elapsed),
            "p95": sorted(elapsed)[math.ceil(0.95 * len(elapsed)) - 1],
        },
        "queries": details,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
