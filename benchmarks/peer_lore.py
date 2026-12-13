"""Run Lore v1 on the same eligible development notes as the external engines."""

import json
import sys
from pathlib import Path

from benchmarks.evidence import generate
from benchmarks.prepare import memory
from lore.evaluation import AS_OF
from lore.recall import recall
from lore.records import Records
from lore.vectors import local


def run(folder: Path, models: Path) -> None:
    project = generate()
    records = Records(project.name, folder / "private", folder / "shared")
    records.private.mkdir()
    records.shared.mkdir()
    for note in project.notes:
        if note.state == "shared":
            item = memory(project, note)
            with (records.shared / f"{project.uid(note.key)}.md").open("xb") as f:
                f.write(item.render())
    provider = local(models)
    ranks: list[list[str]] = []
    for q in project.questions:
        result = recall(
            records, provider, q.prompt, shared_only=True, budget=1750, now=AS_OF
        )
        ranks.append(result.hybrid)
        if len(ranks) % 20 == 0:
            print(len(ranks), flush=True)
    (folder / "lore.json").write_text(json.dumps(ranks))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
