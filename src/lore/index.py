"""Rebuildable per-project FTS5 index. Markdown remains authoritative."""

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from filelock import FileLock
from markdown_it import MarkdownIt

from lore.memory import Memory
from lore.records import Records, check_path, read_bytes
from lore.runtime import wait_seconds
from lore.storage import Conflict, directory

SCHEMA = """
CREATE TABLE files (
    id TEXT PRIMARY KEY, path TEXT UNIQUE, digest TEXT, revision TEXT,
    visibility TEXT, status TEXT, start REAL, end REAL, sources TEXT
);
CREATE TABLE chunks (
    rowid INTEGER PRIMARY KEY, memory TEXT, ordinal INTEGER, digest TEXT,
    UNIQUE(memory, ordinal)
);
CREATE VIRTUAL TABLE search USING fts5(title, content, tokenize='unicode61 remove_diacritics 2');
PRAGMA user_version=1;
"""


def sections(body: str) -> Iterator[str]:
    lines = body.splitlines(keepends=True)
    start = 1
    for token in MarkdownIt().parse(body):
        if token.type == "heading_open" and token.level == 0 and token.map:
            offset = token.map[0]
            if offset > start:
                section = "".join(lines[start:offset]).strip()
                if section:
                    yield section
            start = max(1, offset)
    if text := "".join(lines[start:]).strip():
        yield text


def chunk_hash(title: str, section: str) -> str:
    return hashlib.sha256(f"{title}\0{section}".encode()).hexdigest()


def drop_chunk(db: sqlite3.Connection, rowid: int) -> None:
    db.execute("DELETE FROM search WHERE rowid=?", (rowid,))
    db.execute("DELETE FROM chunks WHERE rowid=?", (rowid,))


def update_chunks(db: sqlite3.Connection, record: Memory) -> None:
    key = str(record.metadata.id)
    previous = {
        pos: (rowid, digest)
        for pos, rowid, digest in db.execute(
            "SELECT ordinal,rowid,digest FROM chunks WHERE memory=?", (key,)
        )
    }
    title = record.body.partition("\n")[0][2:]
    for pos, section in enumerate(sections(record.body)):
        digest = chunk_hash(title, section)
        old = previous.pop(pos, None)
        if old:
            if old[1] == digest:
                continue
            drop_chunk(db, old[0])
        cursor = db.execute(
            "INSERT INTO chunks(memory,ordinal,digest) VALUES(?,?,?)",
            (key, pos, digest),
        )
        db.execute(
            "INSERT INTO search(rowid,title,content) VALUES(?,?,?)",
            (cursor.lastrowid, title, section),
        )
    for rowid, _ in previous.values():
        drop_chunk(db, rowid)


def manifest(
    record: Memory, relative: str, digest: str
) -> tuple[str, str, str, str, str, str, float, float | None, str]:
    meta = record.metadata
    return (
        str(meta.id),
        relative,
        digest,
        record.revision,
        meta.visibility,
        meta.status,
        meta.valid_from.timestamp(),
        meta.valid_until.timestamp() if meta.valid_until else None,
        json.dumps(meta.sources),
    )


def refresh(db: sqlite3.Connection, records: Records) -> dict[str, Path]:
    previous = {
        path: (key, digest)
        for path, key, digest in db.execute("SELECT path,id,digest FROM files")
    }
    seen: dict[str, Path] = {}
    changed: list[tuple[str, str, Memory]] = []
    for path in records.files():
        relative = path.relative_to(records.private.parent).as_posix()
        raw = read_bytes(path)
        digest = hashlib.sha256(raw).hexdigest()
        old = previous.get(relative)
        if old and old[1] == digest:
            key = old[0]
            del previous[relative]
        else:
            memory = records.from_file(path, raw)
            key = str(memory.metadata.id)
            changed.append((relative, digest, memory))
        if key in seen:
            raise Conflict("Identidade ambígua.")
        seen[key] = path
    for path, (key, _) in previous.items():
        db.execute("DELETE FROM files WHERE path=?", (path,))
        if key not in seen:
            for (rowid,) in db.execute(
                "SELECT rowid FROM chunks WHERE memory=?", (key,)
            ).fetchall():
                drop_chunk(db, rowid)
    for relative, digest, memory in changed:
        db.execute(
            "INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?)",
            manifest(memory, relative, digest),
        )
        update_chunks(db, memory)
    return seen


def database(records: Records) -> Path:
    folder = directory(records.private.parent / "indexes")
    path = folder / "metadata.sqlite"
    for suffix in ("", "-journal", "-wal", "-shm"):
        candidate = folder / (path.name + suffix)
        check_path(candidate)
        if candidate.exists() and (
            not candidate.is_file() or candidate.stat().st_nlink != 1
        ):
            raise Conflict("Índice redirecionado.")
    return path


def build(path: Path, records: Records) -> dict[str, int]:
    with TemporaryDirectory(dir=path.parent) as temp:
        fresh = Path(temp) / path.name
        fresh.touch(mode=0o600)
        with closing(sqlite3.connect(fresh)) as db, db:
            db.executescript(SCHEMA)
            refresh(db, records)
            files = db.execute("SELECT count(*) FROM files").fetchone()[0]
            chunks = db.execute("SELECT count(*) FROM chunks").fetchone()[0]
        fresh.replace(path)
    return {"memories": files, "chunks": chunks}


def rebuild(records: Records) -> dict[str, int]:
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        return build(database(records), records)


def search(
    records: Records,
    query: str,
    limit: int,
    *,
    history: bool = False,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    terms = re.findall(r"[^\W_]+", query)
    if not terms:
        return []
    if len(terms) > 64 or len(query) > 2048:
        raise ValueError("Consulta longa.")
    expression = " AND ".join(f'"{term}"' for term in terms)
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        path = database(records)
        if not path.exists():
            build(path, records)
        with closing(sqlite3.connect(path, timeout=wait_seconds.get(5))) as db, db:
            if db.execute("PRAGMA user_version").fetchone()[0] != 1:
                raise sqlite3.DatabaseError("Versão inválida.")
            db.execute("BEGIN IMMEDIATE")
            paths = refresh(db, records)
            current_time = now or datetime.now(UTC)
            instant = current_time.timestamp()
            rows = db.execute(
                """
                SELECT f.id,f.revision,f.visibility,f.sources,s.title,
                       snippet(search,1,'','',' … ',32),c.ordinal,c.digest,f.status,s.content
                FROM search AS s JOIN chunks c ON c.rowid=s.rowid
                JOIN files f ON f.id=c.memory
                WHERE search MATCH ? AND (? OR (f.status='active' AND f.start<=?
                  AND (f.end IS NULL OR f.end>?)))
                ORDER BY bm25(search,3.0,1.0),f.id,c.ordinal
            """,
                (expression, history, instant, instant),
            )
            hits: dict[str, dict[str, Any]] = {}
            for (
                key,
                revision,
                visibility,
                sources,
                title,
                excerpt,
                pos,
                digest,
                status,
                content,
            ) in rows:
                if key not in hits:
                    # Never let stale or damaged index metadata grant visibility.
                    path = paths[key]
                    canonical = records.from_file(path, read_bytes(path))
                    meta = canonical.metadata
                    if (
                        str(meta.id) != key
                        or meta.status != status
                        or meta.visibility != visibility
                        or canonical.revision != revision
                        or json.dumps(meta.sources) != sources
                        or (not history and not meta.current(current_time))
                        or title != canonical.body.partition("\n")[0][2:]
                        or not isinstance(pos, int)
                        or pos < 0
                        or pos > len(canonical.body)
                        or next(islice(sections(canonical.body), pos, None), None)
                        != content
                        or digest != chunk_hash(title, content)
                    ):
                        raise sqlite3.DatabaseError("Índice divergente.")
                    hits[key] = {
                        "id": key,
                        "revision": revision,
                        "visibility": visibility,
                        "title": title,
                        "excerpt": excerpt,
                        "sources": json.loads(sources),
                        "status": status,
                        "chunk_id": f"{key}:{revision}:{pos}",
                        "chunk_hash": digest,
                    }
                if len(hits) == limit:
                    break
            return list(hits.values())
