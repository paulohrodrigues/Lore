"""Bounded Markdown I/O scoped to an existing Lore association."""

import json
import os
import re
import stat
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import UUID

from filelock import FileLock

from lore.memory import MAX_STORED_BYTES, Memory, Metadata
from lore.runtime import wait_seconds
from lore.storage import Conflict, Storage, common_dir, orphan, project_location

SECRET = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_|github_pat_|sk-(?:proj-)?|AKIA)[A-Za-z0-9_-]{12,}"
    r"|\bBearer\s+[\w.~+/=-]{8,}"
    r"|\b(?:password|senha|api[_-]?key|access[_-]?token|secret|token)\b['\"]?\s*[:=]\s*\S",
    re.IGNORECASE,
)


def check_path(path: Path) -> None:
    if ".." in path.parts or any(
        p.is_symlink() or p.is_junction() for p in (path, *path.parents)
    ):
        raise Conflict("Caminho redirecionado ou inválido.")


def read_bytes(path: Path) -> bytes:
    check_path(path.absolute())
    info = path.stat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_size > MAX_STORED_BYTES
        or info.st_nlink != 1
    ):
        raise ValueError("Arquivo inválido.")
    with path.open("rb") as stream:
        return stream.read(MAX_STORED_BYTES + 1)


def recover_publish(path: Path) -> None:
    """Under the project lock, retire only a second link left by publish."""
    if not path.exists() or path.stat().st_nlink != 2:
        return
    for temp in path.parent.glob(f".lore-{path.name}-*.tmp"):
        check_path(temp)
        if temp.is_file() and temp.samefile(path):
            temp.unlink()
            return


def publish(path: Path, data: bytes) -> None:
    with NamedTemporaryFile(
        dir=path.parent, prefix=f".lore-{path.name}-", suffix=".tmp", delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        # Atomic create, never replace another writer's revision.
        os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


@dataclass(frozen=True)
class Records:
    project: str
    private: Path
    shared: Path

    @classmethod
    def open(cls, name: str | None) -> "Records":
        repo, common, key, home = project_location()
        base = home / "projects" / key
        config = json.loads(read_bytes(base / "project.json"))
        if (
            config["schema_version"] != 1
            or config["id"] != key
            or (name and config["project"] != name)
        ):
            raise Conflict("Projeto divergente.")
        mode = Storage(config["storage"])
        private = base / "private"
        target = base / mode.value
        shared = target / "memories"
        for folder in (private, shared):
            check_path(folder)
            if not folder.is_dir():
                raise Conflict("Associação incompleta. Confira lore init.")
        if mode == Storage.ORPHAN:
            orphan(repo, target, common)
        if mode == Storage.EXTERNAL and common_dir(target) != target / ".git":
            raise Conflict("Repositório externo incompatível.")
        return cls(config["project"], private, shared)

    def files(self, *, recovering: bool = False) -> Iterator[Path]:
        if not recovering and (self.private.parent / "pending-evolution").exists():
            raise Conflict(
                "Consolidação interrompida. Execute lore consolidate --resume."
            )
        for root in (self.private, self.shared):
            for path in sorted(root.iterdir()):
                if path.suffix.lower() == ".md":
                    check_path(path)
                    recover_publish(path)
                    yield path

    def from_file(self, path: Path, data: bytes) -> Memory:
        record = self.validate(data)
        if (record.metadata.visibility == "private") != (path.parent == self.private):
            raise Conflict("Visibilidade divergente.")
        try:
            filename_id = UUID(path.stem)
        except ValueError:
            return record
        if filename_id != record.metadata.id:
            raise Conflict("Identidade divergente.")
        return record

    def validated_files(
        self, *, recovering: bool = False
    ) -> Iterator[tuple[Path, Memory]]:
        seen: set[UUID] = set()
        for path in self.files(recovering=recovering):
            record = self.from_file(path, read_bytes(path))
            if record.metadata.id in seen:
                raise Conflict("Identidade ambígua.")
            seen.add(record.metadata.id)
            yield path, record

    def validate(self, data: bytes) -> Memory:
        record = Memory.parse(data)
        if record.metadata.project != self.project:
            raise Conflict("Projeto divergente.")
        if SECRET.search(data.decode()) or SECRET.search(record.render().decode()):
            raise ValueError("Possível segredo.")
        return record

    def capture(self, source: Path, approve: bool) -> Memory:
        record = self.validate(read_bytes(source))
        meta = record.metadata
        shared = meta.visibility == "shared"
        if shared != approve:
            raise Conflict("Para compartilhar, revise visibility e --approve-share.")
        root = self.shared if shared else self.private
        with FileLock(
            str(self.private.parent / "records.lock"), timeout=wait_seconds.get(5)
        ):
            private_ids: set[UUID] = set()
            for _, existing in self.validated_files():
                if existing.metadata.id == meta.id:
                    raise Conflict("ID já registrado.")
                if existing.metadata.visibility == "private":
                    private_ids.add(existing.metadata.id)
            if shared:
                check_private_references(record, private_ids)
            publish(root / f"{meta.id}.md", record.render())
        return record

    def show(
        self, key: UUID, *, history: bool = False, now: datetime | None = None
    ) -> Memory:
        with FileLock(
            str(self.private.parent / "records.lock"), timeout=wait_seconds.get(5)
        ):
            record = self.locate(key)[1]
            if not history and not record.metadata.current(now or datetime.now(UTC)):
                raise Conflict("Memória fora de vigência. Consulte com --history.")
            return record

    def locate(self, key: UUID) -> tuple[Path, Memory, set[UUID]]:
        found = None
        private_ids: set[UUID] = set()
        for path, record in self.validated_files():
            if record.metadata.visibility == "private":
                private_ids.add(record.metadata.id)
            if record.metadata.id == key:
                found = (path, record)
        if found is None:
            raise FileNotFoundError
        return *found, private_ids

    def forget(
        self,
        key: UUID,
        reason: str,
        approve: bool,
        *,
        now: datetime | None = None,
        origin_private: set[UUID] | None = None,
    ) -> Memory:
        with FileLock(
            str(self.private.parent / "records.lock"), timeout=wait_seconds.get(5)
        ):
            path, original, private_ids = self.locate(key)
            meta = original.metadata
            if (meta.visibility == "shared") != approve:
                raise Conflict("Invalidação compartilhada requer --approve-share.")
            if meta.status not in ("active", "disputed"):
                raise Conflict("Memória já encerrada.")
            when = now or datetime.now(UTC)
            if when < meta.updated_at:
                raise Conflict("Data da revisão posterior ao relógio local.")
            fields = meta.model_dump()
            fields.update(
                status="invalidated",
                updated_at=when,
                previous_revision=original.revision,
                invalidation_reason=reason,
            )
            updated = Memory(
                metadata=Metadata.model_validate(fields), body=original.body
            )
            data = updated.render()
            self.validate(data)
            if approve:
                check_private_references(
                    updated, private_ids | (origin_private or set())
                )
            with TemporaryDirectory(dir=path.parent) as folder:
                temp = Path(folder) / "revision.tmp"
                with temp.open("xb") as output:
                    temp.chmod(0o600)
                    output.write(data)
                    output.flush()
                    os.fsync(output.fileno())
                if self.from_file(path, read_bytes(path)).revision != original.revision:
                    raise Conflict("Revisão alterada durante a invalidação.")
                temp.replace(path)
            return updated


def check_private_references(record: Memory, private_ids: set[UUID]) -> None:
    for identifier in re.findall(
        r"[a-f0-9]{8}(?:-?[a-f0-9]{4}){3}-?[a-f0-9]{12}",
        record.render().decode(),
        re.IGNORECASE,
    ):
        if UUID(identifier) in private_ids:
            raise Conflict("Referência privada.")
