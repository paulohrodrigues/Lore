"""Query-only ablation on the synthetic commerce document snapshot."""

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from benchmarks.attribute import parts
from benchmarks.evidence import generate
from benchmarks.gemma import DIGEST
from benchmarks.gemma_trial import COMMERCE


def encode(model: Path, queries: list[str]) -> Any:
    with model.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Unexpected weights")
    with TemporaryDirectory() as tmp:
        output = Path(tmp) / "vectors.json"
        subprocess.run(
            [
                os.environ["LORE_BUN"],
                Path(__file__).with_name("gemma_queries.mjs"),
                model,
                output,
            ],
            text=True,
            input=json.dumps(queries),
            check=True,
            timeout=300,
        )
        return json.loads(output.read_text())


def run(folder: Path, model: Path) -> None:
    project = generate()
    if project.digest() != COMMERCE or folder.name != "candidate-commerce":
        raise ValueError("Development only")
    np = import_module("numpy")
    (path,) = folder.glob("data/lore/projects/*/snapshots/*/*/index.sqlite")
    with closing(sqlite3.connect(path.as_uri() + "?immutable=1", uri=True)) as db:
        keys = [k for (k,) in db.execute("SELECT memory FROM chunks ORDER BY rowid")]
    if sorted(keys) != sorted(project.uid(n.key) for n in project.notes):
        raise ValueError("Unexpected snapshot")
    texts = {project.uid(n.key): n.text for n in project.notes if n.state == "shared"}
    valid = [i for i, k in enumerate(keys) if k in texts]
    docs = np.fromfile(path.with_name("vectors.f32"), dtype="<f4").reshape(
        len(keys), 768
    )
    cases: list[tuple[str, list[str]]] = []
    for question in project.questions:
        case = parts(question.prompt)
        if not case:
            raise ValueError("Unexpected grammar")
        cases.append(case)
    queries = sorted({q for _, clauses in cases for q in clauses})
    matrix = np.array(encode(model, queries), dtype="float32").reshape(
        len(queries) * 2, 768
    )
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.isfinite(matrix).all():
        raise ValueError("Invalid embedding")
    scores = matrix @ docs[valid].T
    for offset, style in enumerate(("raw", "formatted")):
        positive = negative = 0
        for question, (subject, clauses) in zip(project.questions, cases, strict=True):
            hits: set[str] = set()
            pattern = re.compile(r"\b" + re.escape(subject) + r"\b", re.IGNORECASE)
            for q in clauses:
                order = np.argsort(
                    -scores[queries.index(q) * 2 + offset], kind="stable"
                )
                for i in order[:30]:
                    key = keys[valid[i]]
                    if pattern.search(texts[key]):
                        hits.add(key)
                        break
            if question.keys:
                positive += all(project.uid(k) in hits for k in question.keys)
            else:
                negative += bool(hits)
        print(style, positive, negative)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
