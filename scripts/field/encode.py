"""Export C20 shared vectors from a disposable synthetic snapshot only."""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

from benchmarks.field_service import generate
from benchmarks.field_trial import DIGEST
from benchmarks.gemma import local
from lore.snapshot import digest

project = generate()
notes = {project.uid(n.key): n.text for n in project.notes if n.state == "shared"}
root, models = map(Path, sys.argv[1:])
(snapshot,) = root.glob(
    "field-candidate/data/lore/projects/*/snapshots/*/*/vectors.f32"
)
dbfile = snapshot.parent / "index.sqlite"
manifest = json.loads((snapshot.parent / "manifest.json").read_text())
if (
    project.digest() != DIGEST
    or digest(snapshot) != manifest["vectors"]
    or digest(dbfile) != manifest["sqlite"]
):
    raise ValueError("Unexpected synthetic snapshot")
matrix = np.fromfile(snapshot, dtype="<f4").reshape(-1, 768)
db = sqlite3.connect(f"{dbfile.as_uri()}?immutable=1", uri=True)
rows = db.execute(
    "SELECT c.memory,s.content FROM chunks c JOIN search s ON s.rowid=c.rowid ORDER BY c.rowid"
).fetchall()
ids = [i for i, (uid, _) in enumerate(rows) if uid in notes]
if (
    len(rows) != len(matrix)
    or {rows[i] for i in ids} != set(notes.items())
    or len(ids) != len(notes)
):
    raise ValueError("Source mismatch")
Path("mapping.json").write_text(json.dumps([rows[i] for i in ids]))
np.save("docs.npy", matrix[ids])
model = local(models)
questions = [q.prompt for q in project.questions]
np.save(
    "queries.npy",
    np.vstack(
        [model.normalized(questions[i : i + 16]) for i in range(0, len(questions), 16)]
    ),
)
