import hashlib
import json
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest

from lore.index import database, rebuild, search, sections
from lore.records import Records
from lore.storage import Conflict

SAMPLE = (
    (Path(__file__).parents[1] / "examples/decisao.md")
    .read_text()
    .replace("2026-", "2020-")
    .replace("sources: []", "sources: [ADR-7]")
)
ID = "550e8400-e29b-41d4-a716-446655440000"


def run(*args: str) -> str:
    return subprocess.check_output(["lore", *args, "--json"], text=True, timeout=15)


@pytest.fixture
def records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "lore-cobaia"
    root.mkdir()
    monkeypatch.chdir(root)
    run("init", "--storage", "local")
    records = Records.open(None)
    (records.private / f"{ID}.md").write_text(SAMPLE)
    return records


def test_cli_rebuild(records: Records) -> None:
    path = records.private / f"{ID}.md"
    digest = hashlib.sha256(path.read_bytes()).digest()
    before = json.loads(run("search", "rabbitmq"))
    assert before["results"][0]["sources"] == ["ADR-7"]
    assert before["results"][0]["id"] == ID
    database(records).write_bytes(b"corrupted database")
    assert json.loads(run("rebuild"))["chunks"] == 3
    assert json.loads(run("search", "rabbitmq")) == before
    assert digest == hashlib.sha256(path.read_bytes()).digest()
    database(records).unlink()
    assert json.loads(run("search", "rabbitmq")) == before


def test_incremental_and_rename(records: Records) -> None:
    path = records.private / f"{ID}.md"
    first = search(records, "evidencia", 10)[0]
    with closing(sqlite3.connect(database(records))) as db:
        db.execute("""CREATE TRIGGER unchanged BEFORE DELETE ON chunks WHEN old.ordinal=1
                      BEGIN SELECT raise(ABORT,'unchanged'); END""")
        path.write_text(SAMPLE.replace("RabbitMQ", "Redpanda"))
        assert not search(records, "RabbitMQ", 10)
        assert search(records, "Redpanda", 10)
        assert search(records, "Evidência", 10)[0]["chunk_hash"] == first["chunk_hash"]
        other = path.rename(records.private / "renamed.MD")
        assert search(records, "redpanda", 10)
        assert (
            db.execute("select path from files").fetchone()[0] == "private/renamed.MD"
        )
        assert json.loads(run("show", ID))["id"] == ID
        with pytest.raises(Conflict):
            records.capture(other, False)
        db.execute("DROP TRIGGER unchanged")
    other.unlink()
    assert not search(records, "redpanda", 10)


def test_invalid_changes_and_failed_rebuild(records: Records) -> None:
    rebuild(records)
    prior = database(records).read_bytes()
    path = records.private / f"{ID}.md"
    path.write_text(SAMPLE + "password: SENSITIVE")
    with pytest.raises(ValueError):
        search(records, "RabbitMQ", 10)
    with pytest.raises(ValueError):
        rebuild(records)
    assert database(records).read_bytes() == prior
    path.write_text(SAMPLE)
    (records.private / "duplicate.md").write_text(SAMPLE)
    with pytest.raises(Conflict):
        search(records, "RabbitMQ", 10)


def test_filters_and_isolation(
    records: Records, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for status in ["expired", "disputed", "superseded", "invalidated"]:
        (records.private / f"{status}.md").write_text(
            SAMPLE.replace(ID, str(uuid4())).replace("active", status)
        )
    (records.private / "future.md").write_text(
        SAMPLE.replace(ID, str(uuid4())).replace("2020-", "2099-")
    )
    (records.private / "past.md").write_text(
        SAMPLE.replace(ID, str(uuid4())).replace(
            "valid_until: null", "valid_until: '2021-01-01T00:00:00Z'"
        )
    )
    assert len(search(records, "pedidos", 10)) == 1
    (records.shared / "shared.md").write_text(
        SAMPLE.replace(ID, str(uuid4())).replace("private", "shared")
    )
    assert len(search(records, "pedidos", 10)) == 2
    assert len(search(records, "pedidos", 1)) == 1
    assert not search(records, 'RabbitMQ OR "nope"', 10)
    other = tmp_path / "other" / "lore-cobaia"
    other.mkdir(parents=True)
    monkeypatch.chdir(other)
    run("init", "--storage", "local")
    assert not json.loads(run("search", "pedidos"))["results"]


def test_sections_respect_fences() -> None:
    assert list(sections("# title\nintro\n## heading\n```\n## code\n```\n")) == [
        "intro",
        "## heading\n```\n## code\n```",
    ]


def test_private_reference_after_rename(records: Records, tmp_path: Path) -> None:
    original = records.private / f"{ID}.md"
    renamed = original.rename(records.private / f"{uuid4()}.md")
    source = tmp_path / "input.md"
    source.write_text(
        SAMPLE.replace(ID, str(uuid4()))
        .replace("private", "shared")
        .replace("ADR-7", ID)
    )
    with pytest.raises(Conflict, match="Identidade"):
        records.capture(source, True)
    renamed.rename(records.private / "private.MD")
    with pytest.raises(Conflict, match="Referência privada"):
        records.capture(source, True)
    assert not list(records.shared.iterdir())
