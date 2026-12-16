"""Local aggregate diagnostics. Never include user text or file names in reports."""

import hashlib
import platform
import shutil
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from filelock import FileLock

from lore import engine
from lore.index import chunk_hash, database, manifest, sections
from lore.records import Records, read_bytes
from lore.runtime import wait_seconds
from lore.storage import Conflict


def inspect_index(
    path: Path,
    expected: dict[str, tuple[Any, ...]],
    expected_chunks: dict[tuple[str, int], str],
) -> tuple[str, int | None]:
    if not path.exists():
        return "missing", None
    try:
        with closing(
            sqlite3.connect(
                path.as_uri() + "?mode=ro", uri=True, timeout=wait_seconds.get(1)
            )
        ) as db:
            if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                return "incompatible", None
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                return "corrupt", None
            actual = {
                row[1]: row
                for row in db.execute(
                    "SELECT id,path,digest,revision,visibility,status,start,end,sources FROM files"
                )
            }
            count = db.execute("SELECT count(*) FROM chunks").fetchone()[0]
            if db.execute("SELECT count(*) FROM search").fetchone()[0] != count:
                return "corrupt", None
            if {p: r[2] for p, r in actual.items()} != {
                p: r[2] for p, r in expected.items()
            }:
                return "stale", count
            if actual != expected or count != len(expected_chunks):
                return "corrupt", None
            for key, pos, digest, title, content in db.execute(
                "SELECT memory,ordinal,digest,title,content FROM chunks JOIN search ON search.rowid=chunks.rowid"
            ):
                if (
                    expected_chunks.pop((key, pos), None) != digest
                    or chunk_hash(title, content) != digest
                ):
                    return "corrupt", None
            if expected_chunks:
                return "corrupt", None
            return "ready", count
    except sqlite3.Error as exc:
        if getattr(exc, "sqlite_errorcode", None) in (
            sqlite3.SQLITE_BUSY,
            sqlite3.SQLITE_LOCKED,
            sqlite3.SQLITE_CANTOPEN,
        ):
            return "unavailable", None
        return "corrupt", None


def stats(records: Records, *, now: datetime | None = None) -> dict[str, Any]:
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        statuses: Counter[str] = Counter()
        visibility: Counter[str] = Counter()
        ids: set[str] = set()
        expected: dict[str, tuple[Any, ...]] = {}
        expected_chunks: dict[tuple[str, int], str] = {}
        current = 0
        instant = now or datetime.now(UTC)
        for path in records.files():
            raw = read_bytes(path)
            memory = records.from_file(path, raw)
            meta = memory.metadata
            key = str(meta.id)
            if key in ids:
                raise Conflict("Identidade ambígua.")
            ids.add(key)
            statuses[meta.status] += 1
            visibility[meta.visibility] += 1
            current += int(meta.current(instant))
            relative = path.relative_to(records.private.parent).as_posix()
            expected[relative] = manifest(
                memory, relative, hashlib.sha256(raw).hexdigest()
            )
            title = memory.body.partition("\n")[0][2:]
            for pos, text in enumerate(sections(memory.body)):
                expected_chunks[key, pos] = chunk_hash(title, text)
        state, chunks = inspect_index(database(records), expected, expected_chunks)
        return {
            "schema_version": 1,
            "memories": len(ids),
            "current": current,
            "by_status": dict(statuses),
            "by_visibility": dict(visibility),
            "index": state,
            "indexed_chunks": chunks,
        }


def doctor(records: Records) -> dict[str, Any]:
    with closing(sqlite3.connect(":memory:")) as db:
        try:
            db.execute("CREATE VIRTUAL TABLE probe USING fts5(content)")
            fts = True
        except sqlite3.Error:
            fts = False
    state = stats(records)["index"]
    selected = engine.selected(records)
    return {
        "schema_version": 1,
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "fts5": fts,
        "git_available": shutil.which("git") is not None,
        "engine": selected.value,
        "model": "embeddinggemma" if selected == engine.Engine.V2 else "bge-m3",
        "index": state,
        "ok": fts and state == "ready",
        "action": "install_fts5"
        if not fts
        else "lore rebuild"
        if state != "ready"
        else None,
    }
