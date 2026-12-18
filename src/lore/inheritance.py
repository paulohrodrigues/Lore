"""Combine verified context without spending the project budget twice."""

import json
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from filelock import Timeout

from lore import workspaces as ws
from lore.engine import Runtime
from lore.recall import Ranking, render
from lore.records import Records, read_bytes
from lore.retrieval import CONTEXT
from lore.storage import Conflict


def verify(
    records: Records, path: Path, item: dict[str, Any], shared_only: bool
) -> set[str]:
    note = records.from_file(path, read_bytes(path))
    meta = note.metadata
    if (
        not meta.current(datetime.now(UTC))
        or note.revision != item["revision"]
        or str(meta.id) != item["id"]
        or (shared_only and meta.visibility != "shared")
    ):
        raise Conflict("Evidence changed during cross-scope retrieval.")
    keys = {f"id:{meta.id}"}
    title = " ".join(item["title"].casefold().split())
    if title and title != "—":
        keys.add("title:" + title)
    keys.update(
        tag.casefold() for tag in meta.tags if tag.casefold().startswith("subject:")
    )
    return keys


def frames(result: Ranking) -> list[tuple[Path, dict[str, Any]]]:
    return [
        (
            path,
            json.loads(line.removeprefix("<lore-data>").removesuffix("</lore-data>")),
        )
        for path, line in zip(
            result.paths, result.context.split("\n")[:-1], strict=True
        )
    ]


def retrieve(
    runtime: Runtime,
    records: Records,
    query: str,
    shared_only: bool,
    budget: int,
    token: str,
) -> Ranking:
    member = ws.require(records)
    if ws.token(records) != token:
        raise Conflict("Workspace membership changed.")
    project = runtime.single(records, query, shared_only, budget)
    context = project.context
    ids = project.delivered.copy()
    paths = list(project.paths)
    truncated = project.truncated
    workspace_error = False
    seen: set[str] = set()
    checks: list[tuple[Records, Path, dict[str, Any], bool]] = []
    for path, item in frames(project):
        seen.update(verify(records, path, item, shared_only))
        checks.append((records, path, item, shared_only))
    for level in member.levels():
        if len(ids) >= CONTEXT or len(context.encode()) >= budget:
            truncated = True
            break
        try:
            target = ws.store(records, member, level)
            result = runtime.single(target, query, True, budget)
            additional: set[str] = set()
            for path, item in frames(result):
                keys = verify(target, path, item, True)
                # A shorter default must never override a rule that did not fit.
                checks.append((target, path, item, True))
                additional.update(keys)
                if seen.intersection(keys):
                    continue
                item["scope"] = target.project
                candidate = render(context, item)
                if len(ids) >= CONTEXT or len(candidate.encode()) > budget:
                    truncated = True
                    continue
                context = candidate
                ids.append(item["id"])
                paths.append(path)
            seen.update(additional)
            truncated |= result.truncated
        except (Conflict, OSError, ValueError, sqlite3.Error, Timeout):
            # A missing nearer scope can hide an override. Discard inherited evidence.
            workspace_error = True
            context = project.context
            ids = project.delivered
            paths = list(project.paths)
            checks = checks[: len(ids)]
            truncated = True
            break
    for check in checks:
        verify(*check)
    if ws.token(records) != token:
        raise Conflict("Workspace membership changed.")
    return replace(
        project,
        context=context,
        delivered=ids,
        paths=tuple(paths),
        truncated=truncated,
        workspace_error=workspace_error,
    )
