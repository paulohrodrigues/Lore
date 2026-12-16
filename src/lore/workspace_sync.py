"""One explicit binding per store, each with independent Git history."""

from enum import StrEnum
from typing import Any

from filelock import FileLock

from lore import codex, sync
from lore import workspaces as ws
from lore.records import Records, check_path, read_bytes
from lore.runtime import wait_seconds
from lore.storage import Conflict, directory


class Target(StrEnum):
    PROJECT = "project"
    WORKSPACE = "workspace"
    GLOBAL = "global"


def synchronize(
    records: Records,
    target: Target,
    *,
    remote: str | None = None,
    approve: str | None = None,
    resume: bool = False,
    pull: bool = False,
) -> dict[str, Any]:
    with ws.lock(records):
        member = ws.require(records)
        prefix = f"refs/heads/lore/workspaces/{member.name}"
        if target == Target.PROJECT:
            store = records
            ref = f"{prefix}/projects/{records.project}"
        else:
            store = ws.store(records, member, ws.Level(target.value))
            ref = (
                "refs/heads/lore/global"
                if target == Target.GLOBAL
                else prefix + "/shared"
            )
        route = sync.Route(ref, member.generation)
        if remote is not None and (approve is not None or resume or pull):
            raise ValueError("Bind separately from approval or pull.")
        if target == Target.PROJECT:
            shared = ws.store(records, member, ws.Level.WORKSPACE)
            registry = directory(shared.private.parent / "project-owners")
            owner = registry / records.project
            check_path(owner)
            with FileLock(str(registry / ".lock"), timeout=wait_seconds.get(5)):
                if owner.exists() and read_bytes(owner).decode() != member.owner:
                    raise Conflict(
                        "This workspace project label already belongs to a different repository."
                    )
                if remote is not None:
                    sync.bind(store, remote, route=route)
                    if not owner.exists():
                        codex.atomic(owner, member.owner.encode())
                elif not owner.exists():
                    raise Conflict(
                        "Bind this project label with --remote before syncing."
                    )
        elif remote is not None:
            sync.bind(store, remote, route=route)
        return sync.sync(
            store,
            approve=approve,
            resume=resume,
            pull=pull,
            route=route,
            origin_private=ws.private_ids(records) if records != store else None,
        )
