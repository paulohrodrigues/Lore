"""Frozen synthetic retrieval benchmark."""

import hashlib
import math
import statistics
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel

from lore.memory import Memory, Metadata
from lore.recall import recall
from lore.records import Records
from lore.vectors import Provider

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


CORPUS = "7f8c337860629eeca7d0cc72214b2d0ec88499a706a0cab4a3c2aeff829b6600"


def benchmark(root: Path, provider: Provider, split: str = "dev") -> dict[str, Any]:
    source = (root / "memories.jsonl").read_text(encoding="utf-8")
    labels = (root / "queries.jsonl").read_text(encoding="utf-8")
    if (
        split not in ("dev", "test")
        or hashlib.sha256((source + "\0" + labels).encode()).hexdigest() != CORPUS
    ):
        raise ValueError("Corpus divergente")
    cases = [
        case
        for line in labels.splitlines()
        if (case := Case.model_validate_json(line)).split == split
    ]
    (project,) = {c.project for c in cases}
    docs = [Document.model_validate_json(line) for line in source.splitlines()]
    data: dict[str, list[tuple[list[str], list[str]]]] = {
        key: [] for key in ("lexical", "dense", "hybrid", "delivered")
    }
    elapsed: list[float] = []
    with TemporaryDirectory() as temp:
        records, eligible = materialize(Path(temp), project, docs)
        for case in cases:
            start = perf_counter_ns()
            result = recall(records, provider, case.query, now=AS_OF)
            elapsed.append((perf_counter_ns() - start) / 1e6)
            for mode, rows in data.items():
                rows.append(
                    (case.expected, [eligible[key] for key in getattr(result, mode)])
                )
    warm = sorted(elapsed[1:])
    return {
        "sha256": CORPUS,
        "split": split,
        "provider": provider.identity,
        "metrics": {mode: metrics(samples) for mode, samples in data.items()},
        "cold_ms": elapsed[0],
        "warm_ms": {
            str(p): warm[math.ceil(len(warm) * p / 100) - 1] for p in (50, 95, 99)
        },
    }
