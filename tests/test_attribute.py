from datetime import timedelta
from pathlib import Path

import pytest

from benchmarks.attribute import parts, recall
from lore.evaluation import AS_OF, Document, materialize
from lore.recall import recall as v1
from lore.vectors import Provider


def test_scope_forms() -> None:
    assert parts("AB-123: How long? How often?") == (
        "AB-123",
        ["How long?", "How often?"],
    )
    assert parts("Blue Hill — Quando?") == ("Blue Hill", ["Quando?"])
    assert parts("Who maintains Blue Hill?") is None
    assert parts("Blue Hill: a? b? c? d?") is None


def test_evidence(tmp_path: Path) -> None:
    pytest.importorskip("faiss")
    docs = [
        Document(
            id="one", project="demo", text="Blue Hill uses Kafka.", status="active"
        ),
        Document(
            id="two", project="demo", text="Blue Hill uses SQLite.", status="active"
        ),
        Document(
            id="old", project="demo", text="Blue Hill used Redis.", status="superseded"
        ),
        Document(
            id="other", project="demo", text="Blue Hills uses Redis.", status="active"
        ),
    ]
    records, ids = materialize(tmp_path, "demo", docs)

    def vector(text: str) -> list[float]:
        return [float(t in text) for t in ("Kafka", "SQLite", "Redis")]

    provider = Provider("test", 3, lambda texts: [vector(t) for t in texts])
    query = "Blue Hill: Kafka? SQLite?"
    rank = recall(records, provider, query, now=AS_OF)
    assert [ids[key] for key in rank.delivered] == ["one", "two"]
    assert "Redis" not in rank.context
    assert not recall(records, provider, query, now=AS_OF, shared_only=True).context
    assert not recall(records, provider, query, now=AS_OF - timedelta(days=1)).context
    assert not recall(records, provider, "Blue Hill: Redis?", now=AS_OF).context
    assert not recall(records, provider, query, now=AS_OF, budget=1).context
    assert recall(records, provider, "Kafka", now=AS_OF) == v1(
        records, provider, "Kafka", now=AS_OF
    )
    entry = records.private / f"{rank.delivered[0]}.md"
    entry.unlink()
    assert not recall(records, provider, "Blue Hill: Kafka?", now=AS_OF).context
