"""Provision a temporary synthetic project and build v1 without issuing queries."""

import os
from pathlib import Path
from uuid import UUID

from benchmarks.evidence import Note, Project
from lore.codex import authorize
from lore.evaluation import AS_OF
from lore.memory import Memory, Metadata
from lore.records import Records
from lore.snapshot import snapshot
from lore.storage import Storage, initialize
from lore.vectors import local


def memory(project: Project, note: Note) -> Memory:
    meta = Metadata(
        schema_version=1,
        id=UUID(project.uid(note.key)),
        project=project.name,
        type="semantic",
        status="superseded"
        if note.state == "superseded"
        else "expired"
        if note.state == "expired"
        else "active",
        claim_kind="fact",
        author="synthetic",
        created_at=AS_OF,
        updated_at=AS_OF,
        valid_from=AS_OF,
        visibility="private" if note.state == "private" else "shared",
    )
    return Memory(metadata=meta, body=f"# —\n\n{note.text}\n")


def provision(project: Project, models: Path, base: Path) -> None:
    repo = base / "repo"
    repo.mkdir()
    os.environ["XDG_DATA_HOME"] = str(base / "data")
    os.chdir(repo)
    initialize(Storage.LOCAL, project.name)
    records = Records.open(project.name)
    for note in project.notes:
        item = memory(project, note)
        folder = records.private if note.state == "private" else records.shared
        with (folder / f"{item.metadata.id}.md").open("xb") as f:
            f.write(item.render())
    with snapshot(records, local(models)) as view:
        if view.index.ntotal != len(project.notes):
            raise ValueError("Unexpected passage count")
    authorize(records, "shared", models)
