"""Crash recovery for exact vector snapshots. Use within the records lock."""

import hashlib
import json
import os
import re
import sqlite3
import stat
import sys
from collections.abc import Generator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any
from uuid import uuid4

from filelock import FileLock

from lore.index import build
from lore.memory import MAX_STORED_BYTES
from lore.records import Records, check_path, read_bytes, recover_publish
from lore.runtime import wait_seconds
from lore.storage import Conflict, directory
from lore.vectors import Provider, build_vectors, cache_path


def linux_entries(records: Records) -> list[tuple[str, str]]:
    """Read through directory descriptors without rewalking ancestors for every file."""
    if (records.private.parent / "pending-evolution").exists():
        raise Conflict("Consolidação interrompida. Execute lore consolidate --resume.")
    entries: list[tuple[str, str]] = []
    for root in (records.private, records.shared):
        check_path(root.absolute())
        relative = root.relative_to(records.private.parent).as_posix()
        descriptor = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            for name in os.listdir(descriptor):
                if not name.lower().endswith(".md"):
                    continue
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                fd = os.open(name, flags, dir_fd=descriptor)
                try:
                    info = os.fstat(fd)
                    if info.st_nlink == 2:
                        recover_publish(root / name)
                        info = os.fstat(fd)
                    if (
                        info.st_nlink != 1
                        or not stat.S_ISREG(info.st_mode)
                        or info.st_size > MAX_STORED_BYTES
                    ):
                        raise ValueError("Arquivo inválido.")
                    raw = os.read(fd, info.st_size + 1)
                    if len(raw) != info.st_size:
                        raise Conflict("Edição durante leitura.")
                finally:
                    os.close(fd)
                entries.append((relative + "/" + name, hashlib.sha256(raw).hexdigest()))
        finally:
            os.close(descriptor)
    return entries


def fingerprint(records: Records) -> str:
    entries = (
        linux_entries(records)
        if sys.platform == "linux"
        else [
            (
                p.relative_to(records.private.parent).as_posix(),
                hashlib.sha256(read_bytes(p)).hexdigest(),
            )
            for p in records.files()
        ]
    )
    return hashlib.sha256(json.dumps(sorted(entries)).encode()).hexdigest()


@dataclass(frozen=True)
class Snapshot:
    database: Path
    index: Any
    generation: str
    source: str

    def connect(self) -> sqlite3.Connection:
        return sqlite3.connect(
            self.database.absolute().as_uri() + "?immutable=1", uri=True
        )


def digest(path: Path) -> str:
    check_path(path)
    if not path.is_file() or path.stat().st_nlink != 1:
        raise Conflict("Snapshot redirecionado.")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(folder: Path, source: str, provider: Provider) -> Snapshot | None:
    pointer = folder / "current"
    if not pointer.exists():
        return None
    check_path(pointer)
    if not pointer.is_file() or pointer.stat().st_size > 128:
        return None
    parts = pointer.read_text("ascii").split()
    if len(parts) != 2 or not re.fullmatch("[0-9a-f]{32}", parts[0]):
        return None
    generation, expected = parts
    base = folder / generation
    meta = base / "manifest.json"
    if not meta.exists() or digest(meta) != expected:
        return None
    if {p.name for p in base.iterdir()} != {
        "index.sqlite",
        "vectors.f32",
        "manifest.json",
    }:
        return None
    manifest = json.loads(meta.read_bytes())
    if (
        manifest["source"] != source
        or manifest["version"] != 1
        or manifest["config"] != folder.name
        or manifest["generation"] != generation
    ):
        return None
    db = base / "index.sqlite"
    raw = base / "vectors.f32"
    if (
        not db.exists()
        or not raw.exists()
        or digest(db) != manifest["sqlite"]
        or digest(raw) != manifest["vectors"]
    ):
        return None
    np = import_module("numpy")
    matrix = np.fromfile(raw, dtype="<f4").reshape(
        manifest["count"], provider.dimension
    )
    index = import_module("faiss").IndexFlatIP(provider.dimension)
    if len(matrix):
        index.add(matrix)
    return Snapshot(db, index, generation, source)


def publish(
    folder: Path, records: Records, provider: Provider, source: str
) -> Snapshot:
    generation = uuid4().hex
    base = folder / generation
    base.mkdir(mode=0o700)
    db = base / "index.sqlite"
    build(db, records)
    with closing(sqlite3.connect(db)) as connection:
        texts = [
            body if title == "—" else f"{title}\n{body}"
            for title, body in connection.execute(
                "SELECT title,content FROM search ORDER BY rowid"
            )
        ]
    try:
        vectors = build_vectors(records, provider, texts)
    except sqlite3.DatabaseError as error:
        if getattr(error, "sqlite_errorcode", None) not in (
            sqlite3.SQLITE_CORRUPT,
            sqlite3.SQLITE_NOTADB,
        ):
            raise
        path = cache_path(records, provider)
        with FileLock(str(path) + ".lock", timeout=wait_seconds.get(5)):
            for suffix in ("", "-journal", "-wal", "-shm"):
                path.with_name(path.name + suffix).unlink(missing_ok=True)
        vectors = build_vectors(records, provider, texts)
    raw = base / "vectors.f32"
    with raw.open("xb") as stream:
        for start in range(0, len(texts), 512):
            batch = vectors.index.reconstruct_n(start, min(512, len(texts) - start))
            stream.write(batch.astype("<f4").tobytes())
    meta = base / "manifest.json"
    meta.write_text(
        json.dumps(
            {
                "version": 1,
                "config": folder.name,
                "generation": generation,
                "source": source,
                "count": len(texts),
                "sqlite": digest(db),
                "vectors": digest(raw),
            }
        ),
        encoding="ascii",
    )
    if fingerprint(records) != source:
        raise Conflict("Memórias alteradas durante indexação.")
    pointer = base / "pending"
    pointer.write_text(f"{generation} {digest(meta)}", encoding="ascii")
    os.replace(pointer, folder / "current")
    return Snapshot(db, vectors.index, generation, source)


def cleanup(folder: Path, current: str) -> None:
    for old in folder.iterdir():
        if old.name == current or not re.fullmatch("[0-9a-f]{32}", old.name):
            continue
        check_path(old)
        for name in (
            "index.sqlite-wal",
            "index.sqlite-shm",
            "index.sqlite-journal",
            "index.sqlite",
            "vectors.f32",
            "manifest.json",
            "pending",
        ):
            (old / name).unlink(missing_ok=True)
        if not any(old.iterdir()):
            old.rmdir()


@contextmanager
def snapshot(
    records: Records, provider: Provider, *, read_only_hit: bool = False
) -> Generator[Snapshot]:
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        folder = directory(
            directory(records.private.parent / "snapshots")
            / cache_path(records, provider).stem
        )
        source = fingerprint(records)
        try:
            result = load(folder, source, provider)
        except (UnicodeError, ValueError, KeyError, TypeError):
            result = None
        if result is not None and read_only_hit:
            # A verified generation needs no cleanup during a bounded hook read.
            # Hold the records lock and verify all sources again before returning.
            yield result
            if fingerprint(records) != source:
                raise Conflict("Source changed during retrieval.")
            return
        if result is None:
            result = publish(folder, records, provider, source)
        cleanup(folder, result.generation)
        if fingerprint(records) != source:
            raise Conflict("Memórias alteradas durante recuperação.")
        yield result
        if fingerprint(records) != source:
            raise Conflict("Memórias alteradas durante leitura.")
