import json
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from lore.diagnostics import stats
from lore.index import database, rebuild, search
from lore.records import Records


def report(name: str, code: int = 0) -> dict[str, Any]:
    proc = subprocess.run(
        ["lore", name, "--json"],
        check=False,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert proc.returncode == code, proc.stderr
    for text in (
        "RabbitMQ",
        "equipe-exemplo",
        "SENSITIVE",
        "550e8400",
        "lore-cobaia",
        "demo.md",
    ):
        assert text not in proc.stdout + proc.stderr
    return json.loads(proc.stdout)


@pytest.fixture
def records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "lore-cobaia"
    root.mkdir()
    monkeypatch.chdir(root)
    subprocess.run(["lore", "init", "--storage", "local"], check=True)
    records = Records.open(None)
    sample = (
        (Path(__file__).parents[1] / "examples/decisao.md")
        .read_text()
        .replace("2026-", "2020-")
    )
    (records.private / "demo.md").write_text(sample + "SENSITIVE")
    return records


def test_doctor_stats(records: Records) -> None:
    path = database(records)
    assert report("doctor", 4)["index"] == "missing"
    first = report("stats")
    assert first["index"] == "missing" and first["indexed_chunks"] is None
    assert first["current"] == first["memories"] == 1
    assert first["by_visibility"] == {"private": 1}
    assert not path.exists()
    rebuild(records)
    assert report("doctor")["ok"]
    assert report("stats")["indexed_chunks"] == 3
    before = path.read_bytes()
    (records.private / "demo.md").unlink()
    assert report("doctor", 4)["index"] == "stale"
    assert report("stats")["current"] == 0
    assert path.read_bytes() == before
    path.write_bytes(b"corrupted")
    assert report("doctor", 4)["index"] == "corrupt"
    assert report("stats")["index"] == "corrupt"
    assert path.read_bytes() == b"corrupted"


def test_stats_reflect_invalidation(records: Records) -> None:
    rebuild(records)
    key = next(records.validated_files())[1].metadata.id
    records.forget(key, "SENSITIVE", False)
    result = stats(records)
    assert result["by_status"] == {"invalidated": 1}
    assert result["current"] == 0 and result["index"] == "stale"
    assert "SENSITIVE" not in json.dumps(result)


def test_doctor_checks_fts_links(records: Records) -> None:
    rebuild(records)
    with closing(sqlite3.connect(database(records))) as db, db:
        db.execute("UPDATE chunks SET rowid=rowid+100")
    assert report("doctor", 4)["index"] == "corrupt"


def test_damaged_status_cannot_restore_memory(records: Records) -> None:
    key = next(records.validated_files())[1].metadata.id
    records.forget(key, "correção", False)
    rebuild(records)
    with closing(sqlite3.connect(database(records))) as db, db:
        db.execute("UPDATE files SET status='active'")
    assert report("doctor", 4)["index"] == "corrupt"
    with pytest.raises(sqlite3.DatabaseError):
        search(records, "pedidos", 10)
    rebuild(records)
    assert not search(records, "pedidos", 10)
