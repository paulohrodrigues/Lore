"""Measure the production lexical search on the synthetic development split."""

import hashlib
import json
import math
import platform
import sqlite3
import statistics
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel

from lore.index import rebuild, search
from lore.memory import Memory, Metadata
from lore.records import Records

ROOT = Path(__file__).parent
AS_OF = datetime(2026, 12, 1, tzinfo=UTC)
VERSION = "synthetic-v2"


class Case(BaseModel):
    split: Literal["dev", "test"]
    project: str
    query: str
    expected: list[str]


class Document(BaseModel):
    id: str
    project: str
    text: str
    status: Literal["active", "expired", "disputed", "superseded", "invalidated"]


def materialize(
    root: Path, project: str, documents: list[Document]
) -> tuple[Records, dict[str, str]]:
    records = Records(project, root / "private", root / "shared")
    records.private.mkdir()
    records.shared.mkdir()
    eligible: dict[str, str] = {}
    for doc in documents:
        if doc.project != project:
            continue
        identifier = uuid5(NAMESPACE_URL, f"lore/{project}/{doc.id}")
        meta = Metadata(
            schema_version=1,
            id=identifier,
            project=project,
            type="semantic",
            status=doc.status,
            claim_kind="fact",
            author="synthetic",
            created_at=AS_OF,
            updated_at=AS_OF,
            valid_from=AS_OF,
        )
        record = Memory(metadata=meta, body=f"# —\n\n{doc.text}\n")
        with (records.private / f"{identifier}.md").open("xb") as out:
            out.write(record.render())
        if doc.status == "active":
            eligible[str(identifier)] = doc.id
    return records, eligible


def metrics(results: list[tuple[list[str], list[str]]]) -> dict[str, float | int]:
    """Binary relevance, macro average. Empty labels are evaluated separately."""
    recall: list[float] = []
    reciprocal: list[float] = []
    ndcg: list[float] = []
    negatives = false_positives = 0
    for expected, ranked in results:
        if len(set(ranked)) != len(ranked) or len(set(expected)) != len(expected):
            raise ValueError("IDs duplicados")
        if not expected:
            negatives += 1
            false_positives += int(bool(ranked))
            continue
        ranks = [i for i, key in enumerate(ranked[:50], 1) if key in expected]
        recall.append(len(ranks) / len(expected))
        reciprocal.append(1 / ranks[0] if ranks else 0)
        ideal = sum(1 / math.log2(i + 1) for i in range(1, min(10, len(expected)) + 1))
        ndcg.append(sum(1 / math.log2(i + 1) for i in ranks if i <= 10) / ideal)
    if not negatives or not recall:
        raise ValueError("São necessárias consultas com e sem resposta.")
    return {
        "answerable": len(recall),
        "unanswerable": negatives,
        "recall@50": statistics.mean(recall),
        "mrr@50": statistics.mean(reciprocal),
        "ndcg@10": statistics.mean(ndcg),
        "false_positives": false_positives,
        "false_positive_rate": false_positives / negatives,
    }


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
