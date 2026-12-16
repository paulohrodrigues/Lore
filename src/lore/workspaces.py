"""Local consent and isolated stores for explicitly joined projects."""

import hashlib
from enum import StrEnum
from pathlib import Path
from uuid import UUID, uuid4

from filelock import FileLock
from pydantic import BaseModel, ConfigDict, Field

from lore import codex
from lore.memory import Memory
from lore.records import Records, check_path, check_private_references, read_bytes
from lore.runtime import wait_seconds
from lore.storage import Conflict, Storage, common_dir, directory, git


class Level(StrEnum):
    WORKSPACE = "workspace"
    GLOBAL = "global"


class Membership(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{0,62}$")
    include_global: bool
    owner: str
    generation: str = Field(pattern=r"^[0-9a-f]{32}$")

    def levels(self) -> tuple[Level, ...]:
        return (
            (Level.WORKSPACE, Level.GLOBAL)
            if self.include_global
            else (Level.WORKSPACE,)
        )


def lock(records: Records) -> FileLock:
    return FileLock(
        str(records.private.parent / "workspace.lock"), timeout=wait_seconds.get(5)
    )


def membership(records: Records) -> Membership | None:
    path = records.private.parent / "workspace.json"
    check_path(path)
    if not path.exists():
        return None
    member = Membership.model_validate_json(read_bytes(path))
    if member.owner != records.private.parent.name:
        raise Conflict("Workspace membership belongs to another project.")
    return member


def require(records: Records) -> Membership:
    member = membership(records)
    if member is None:
        raise Conflict("Join a workspace first.")
    return member


def store(
    records: Records, member: Membership, level: Level, *, create: bool = False
) -> Records:
    if level not in member.levels():
        raise Conflict("Global memory is disabled for this project.")
    label = f"workspace.{member.name}" if level == Level.WORKSPACE else "global"
    root = records.private.parents[2] / "workspaces"
    base = root / label
    external = base / Storage.EXTERNAL.value
    folders = (
        root,
        base,
        external,
        external / "memories",
        base / "private",
        base / "indexes",
    )
    for path in folders:
        check_path(path)
        if create:
            directory(path)
        elif not path.is_dir():
            raise Conflict("Workspace storage unavailable.")
    dotgit = external / ".git"
    check_path(dotgit)
    if create:
        with FileLock(str(base / "init.lock"), timeout=wait_seconds.get(5)):
            if not dotgit.exists():
                git(external, "init", "-b", "main")
    if not dotgit.is_dir() or common_dir(external) != dotgit:
        raise Conflict("Invalid workspace repository.")
    return Records(label, base / "private", external / "memories")


def join(records: Records, name: str, include_global: bool) -> Membership:
    with lock(records):
        existing = membership(records)
        if existing:
            if (existing.name, existing.include_global) != (name, include_global):
                raise Conflict(
                    "Leave the current workspace before changing membership."
                )
            return existing
        member = Membership(
            name=name,
            include_global=include_global,
            owner=records.private.parent.name,
            generation=uuid4().hex,
        )
        for level in member.levels():
            store(records, member, level, create=True)
        codex.atomic(
            records.private.parent / "workspace.json", member.model_dump_json().encode()
        )
        return member


def leave(records: Records) -> None:
    with lock(records):
        require(records)
        (records.private.parent / "workspace.json").unlink()


def add(
    records: Records, level: Level, note: codex.Note, subject: str | None, approve: bool
) -> Memory:
    from tempfile import TemporaryDirectory

    if not approve:
        raise Conflict("Broader memory requires --approve-share.")
    with lock(records):
        target = store(records, require(records), level)
        draft = codex.draft(target, note)
        meta = draft.metadata.model_copy(
            update={
                "visibility": "shared",
                "author": "local",
                "tags": (f"subject:{subject}",) if subject else (),
            }
        )
        item = Memory(metadata=meta, body=draft.body)
        check_private_references(item, private_ids(records))
        with TemporaryDirectory(dir=target.private.parent) as tmp:
            path = Path(tmp) / "note.md"
            path.write_bytes(item.render())
            return target.capture(path, True)


def private_ids(records: Records) -> set[UUID]:
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        return {
            m.metadata.id
            for _, m in records.validated_files()
            if m.metadata.visibility == "private"
        }


def token(records: Records) -> str | None:
    member = membership(records)
    return (
        hashlib.sha256(member.model_dump_json().encode()).hexdigest()
        if member
        else None
    )
