import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from lore.index import database, rebuild, search
from lore.memory import MAX_BYTES, MAX_HEADER, Memory
from lore.records import Records
from lore.storage import Conflict

SAMPLE = (
    (Path(__file__).parents[1] / "examples/decisao.md")
    .read_text()
    .replace("2026-", "2020-")
)
ID = UUID("550e8400-e29b-41d4-a716-446655440000")
START = datetime(2020, 12, 11, 10, tzinfo=UTC)


def run(*args: str, code: int = 0) -> str:
    result = subprocess.run(
        ["lore", *args, "--json"],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == code, result.stderr
    assert "RabbitMQ" not in result.stderr and "SENSITIVE" not in result.stderr
    return result.stdout


@pytest.fixture
def records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    root = tmp_path / "lore-cobaia"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    run("init", "--storage", "local")
    records = Records.open(None)
    (records.private / "demo.md").write_text(SAMPLE)
    return records


def test_history_with_stale_index(records: Records) -> None:
    old = search(records, "mensageria", 10)[0]
    snapshot = database(records).read_bytes()
    receipt = json.loads(run("forget", str(ID), "--reason", "Decisão corrigida"))
    assert receipt["previous_revision"] == old["revision"] != receipt["revision"]
    assert database(records).read_bytes() == snapshot
    assert not json.loads(run("search", "mensageria"))["results"]
    assert not run("show", str(ID), code=5)
    assert not run("forget", str(ID), code=5)
    assert not run("show", str(ID), "--history", "--project", "outra", code=5)
    database(records).unlink()
    rebuild(records)
    historical = json.loads(run("show", str(ID), "--history"))
    assert historical["invalidation_reason"] == "Decisão corrigida"
    assert historical["previous_revision"] == old["revision"]
    assert historical["revision"] == receipt["revision"]
    assert "RabbitMQ" in historical["body"]
    hit = json.loads(run("search", "mensageria", "--history"))["results"][0]
    assert hit["status"] == "invalidated"


def test_validity(records: Records) -> None:
    (records.private / "demo.md").write_text(
        SAMPLE.replace("valid_until: null", "valid_until: '2020-12-12T10:00:00Z'")
    )
    for instant, expected in [
        (START - timedelta(seconds=1), False),
        (START, True),
        (START + timedelta(days=1), False),
    ]:
        assert bool(search(records, "pedidos", 1, now=instant)) == expected
        if expected:
            assert records.show(ID, now=instant).metadata.id == ID
        else:
            with pytest.raises(Conflict):
                records.show(ID, now=instant)
    assert records.show(ID, history=True).metadata.id == ID


def test_shared_approval_and_secrets(records: Records) -> None:
    key = uuid4()
    path = records.shared / "shared.md"
    path.write_text(SAMPLE.replace(str(ID), str(key)).replace("private", "shared"))
    before = path.read_bytes()
    with pytest.raises(Conflict):
        records.forget(key, "motivo", False)
    with pytest.raises(Conflict):
        records.forget(key, str(ID), True)
    assert not run(
        "forget", str(key), "--approve-share", "--reason", "password: SENSITIVE", code=3
    )
    assert before == path.read_bytes()
    assert records.forget(key, "motivo", True).metadata.status == "invalidated"


def test_interrupted_forget(records: Records, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise OSError

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError):
        records.forget(ID, "motivo", False)
    assert records.show(ID).metadata.status == "active"
    assert len(list(records.private.iterdir())) == 1


def test_full_record_can_be_invalidated(records: Records) -> None:
    # Fill both the canonical YAML header and the document to their active limits.
    raw = Memory.parse(
        SAMPLE.replace("tags: [mensageria]", "tags: [" + "x, " * 3900 + "z]").encode()
    ).render()
    header = raw[4:].split(b"---\n", 1)[0]
    padding = MAX_HEADER - len(header)
    assert 0 < padding < 1024
    raw = raw.replace(b"- z\n", b"- z" + b"x" * padding + b"\n")
    raw += b"a" * (MAX_BYTES - len(raw) - 1) + b"\n"
    assert Memory.parse(raw).render() == raw
    with pytest.raises(ValueError):
        Memory.parse(raw + b"x")
    (records.private / "demo.md").write_bytes(raw)
    updated = records.forget(ID, "motivo", False)
    assert len(updated.render()) > MAX_BYTES
    assert records.show(ID, history=True) == updated
    rebuild(records)
    assert not search(records, "pedidos", 10)
