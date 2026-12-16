"""Run a fresh installed hook trial on a disposable synthetic project."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.deployment import DIGEST
from benchmarks.hook_trial import trial
from benchmarks.prepare import memory
from benchmarks.release_cases import generate
from lore.codex import authorize
from lore.engine import Engine, configure, load
from lore.records import Records
from lore.snapshot import snapshot
from lore.storage import Storage, initialize


def run(engine: Engine, models: Path, output: Path) -> None:
    project = generate()
    if project.digest() != DIGEST:
        raise ValueError("Unexpected project")
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        repo = root / "repo"
        repo.mkdir()
        os.environ["XDG_DATA_HOME"] = str(root / "data")
        os.chdir(repo)
        initialize(Storage.LOCAL, project.name)
        records = Records.open(project.name)
        for note in project.notes:
            item = memory(project, note)
            folder = records.private if note.state == "private" else records.shared
            with (folder / f"{item.metadata.id}.md").open("xb") as stream:
                stream.write(item.render())
        with snapshot(records, load(engine, models).documents) as view:
            if view.index.ntotal != len(project.notes):
                raise ValueError("Unexpected passage count")
        authorize(records, "shared", models)
        configure(records, engine)
        trial(project, output, details=True)


if __name__ == "__main__":
    run(Engine(sys.argv[1]), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
