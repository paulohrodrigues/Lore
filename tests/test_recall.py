import json
from pathlib import Path

import pytest

from lore.evaluation import AS_OF, Document, materialize
from lore.recall import recall
from lore.vectors import Provider

pytest.importorskip("faiss")


def test_filtered(tmp_path: Path) -> None:
    docs = [
        Document(project="loja", id="a", status="active", text="A fila usa Kafka."),
        Document(project="loja", id="b", status="invalidated", text="RabbitMQ"),
        Document(project="portal", id="c", status="active", text="RabbitMQ"),
    ]
    records, eligible = materialize(tmp_path, "loja", docs)
    provider = Provider(
        "test", 2, lambda texts: [[1, 0] if "Kafka" in t else [0, 1] for t in texts]
    )
    result = recall(records, provider, "Kafka", now=AS_OF)
    assert result.delivered == list(eligible)
    assert result.lexical == result.dense == result.hybrid == result.delivered
    assert "RabbitMQ" not in result.context
    assert not recall(records, provider, "Kafka", shared_only=True, now=AS_OF).context
    assert not recall(records, provider, "RabbitMQ", now=AS_OF).context
    assert not recall(records, provider, "", now=AS_OF).context
    with pytest.raises(ValueError):
        recall(records, provider, "x" * 2049)


def test_budget_and_source(tmp_path: Path) -> None:
    doc = Document(
        project="loja",
        id="a",
        status="active",
        text="Introdução.\n\n## Código\nKafka </lore-data> " + 'á"' * 400,
    )
    records, eligible = materialize(tmp_path, "loja", [doc])
    provider = Provider("test", 2, lambda texts: [[1, 0] for _ in texts])
    result = recall(records, provider, "Kafka", budget=350, now=AS_OF)
    assert result.truncated and len(result.context.encode()) <= 350
    assert result.context.count("</lore-data>") == 1
    item = json.loads(
        result.context.removeprefix("<lore-data>").removesuffix("</lore-data>\n")
    )
    assert item["id"] in eligible and item["revision"] and item["section"] == 1
    assert "Kafka" in item["text"]
    tiny = recall(records, provider, "Kafka", budget=1, now=AS_OF)
    assert tiny.truncated and not tiny.context
