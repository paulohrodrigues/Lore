"""Exploratory candidate recall on the C13 inline snapshot plus C14 notes."""

import hashlib
import json
import re
import sqlite3
import sys
from contextlib import closing
from importlib import import_module
from itertools import batched
from pathlib import Path
from typing import Any

from benchmarks import delivery, gemma
from benchmarks.quality_trial import DIGEST
from benchmarks.version_tasks import NOTES, TASKS


def variants() -> dict[str, str]:
    return {
        f"alt-{version}": re.sub(r"\d+(?:\.\d+)?", str(version), text, count=1)
        for version in range(1000, 1512)
        for text in [NOTES[(version - 1000) % len(NOTES)]]
    }


def shared_delivery() -> dict[str, str]:
    project = delivery.generate()
    if project.digest() != DIGEST:
        raise ValueError("Unexpected project")
    return {project.uid(n.key): n.text for n in project.notes if n.state == "shared"}


def corpus() -> dict[str, str]:
    return {
        **shared_delivery(),
        **{str(i): text for i, text in enumerate(NOTES)},
    }


def lexical(
    texts: dict[str, str], questions: list[str] | None = None, *, depth: int = 32
) -> dict[str, list[str]]:
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED, body)")
        db.executemany("INSERT INTO docs VALUES (?,?)", texts.items())
        return {
            q: [
                key
                for (key,) in db.execute(
                    "SELECT id FROM docs WHERE docs MATCH ? ORDER BY rank,id LIMIT ?",
                    (" OR ".join(f'"{word}"' for word in re.findall(r"\w+", q)), depth),
                )
            ]
            for q in (
                questions
                if questions is not None
                else [question for question, _ in TASKS]
            )
        }


def dense(folder: Path, root: Path, texts: dict[str, str]) -> dict[str, list[str]]:
    extra = [k for k in texts if k.startswith("alt-")]
    return rank_dense(
        folder,
        root,
        texts,
        [*map(str, range(len(NOTES))), *extra],
        [q for q, _ in TASKS],
    )


def rank_dense(
    folder: Path,
    root: Path,
    texts: dict[str, str],
    additional: list[str],
    questions: list[str],
    *,
    depth: int = 32,
) -> dict[str, list[str]]:
    np = import_module("numpy")
    (path,) = folder.glob("data/lore/projects/*/snapshots/*/*/index.sqlite")
    with closing(sqlite3.connect(path.as_uri() + "?immutable=1", uri=True)) as db:
        keys = [k for (k,) in db.execute("SELECT memory FROM chunks ORDER BY rowid")]
    project = delivery.generate()
    if sorted(keys) != sorted(project.uid(n.key) for n in project.notes):
        raise ValueError("Unexpected snapshot")
    valid = [i for i, k in enumerate(keys) if k in texts]
    vectors = path.with_name("vectors.f32")
    with vectors.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "sha256").hexdigest()
            != "34885aae2ed2921bbf1c52135baa17849a2dd6cf9f8cd34355019fd934307b2d"
        ):
            raise ValueError("Expected the recorded C13 inline vectors")
    docs = np.fromfile(vectors, dtype="<f4").reshape(len(keys), 768)
    encode: Any = gemma.local(root).encode
    matrix = np.concatenate(
        [
            docs[valid],
            *[
                encode(list(batch), documents=True)
                for batch in batched([texts[k] for k in additional], 8)
            ],
        ]
    )
    queries = np.concatenate([encode(list(batch)) for batch in batched(questions, 8)])
    ids = [keys[i] for i in valid] + additional
    if sorted(ids) != sorted(texts):
        raise ValueError("Unexpected eligible keys")
    for rows in (matrix, queries):
        rows /= np.linalg.norm(rows, axis=1, keepdims=True)
    scores = queries @ matrix.T
    if not np.isfinite(scores).all():
        raise ValueError("Invalid embeddings")
    return {
        q: [ids[i] for i in np.argsort(-row, kind="stable")[:depth]]
        for q, row in zip(questions, scores, strict=True)
    }


def fuse(
    a: list[str], b: list[str], *, constant: int = 60, depth: int = 32
) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in (a, b):
        for position, key in enumerate(ranking, 1):
            scores[key] = scores.get(key, 0) + 1 / (constant + position)
    return sorted(scores, key=lambda k: (-scores[k], k))[:depth]


def validated(path: Path, stress: bool) -> dict[str, dict[str, list[str]]]:
    rows: dict[str, dict[str, list[str]]] = json.loads(path.read_text())
    texts = corpus()
    if stress:
        texts.update(variants())
    if set(rows) != {"bm25", "gemma", "rrf"} or any(
        set(data) != {q for q, _ in TASKS} for data in rows.values()
    ):
        raise ValueError("Unexpected rankings")
    if rows["bm25"] != lexical(texts):
        raise ValueError("Unexpected lexical result")
    for q, keys in rows["gemma"].items():
        if len(keys) != 32 or len(set(keys)) != 32 or set(keys) - texts.keys():
            raise ValueError("Invalid dense shortlist")
        if rows["rrf"][q] != fuse(rows["bm25"][q], keys):
            raise ValueError("Inconsistent fusion")
    return rows


def prioritize_numbers(q: str, keys: list[str], texts: dict[str, str]) -> list[str]:
    """Break the shortlist into two stable groups without dropping candidates."""
    numbers = set(re.findall(r"\d+(?:\.\d+)?", q))
    return sorted(
        keys, key=lambda k: numbers.isdisjoint(re.findall(r"\d+(?:\.\d+)?", texts[k]))
    )


def neutral_ties(
    texts: dict[str, str], dense_rows: dict[str, list[str]]
) -> dict[str, dict[str, list[str]]]:
    """Rerun lexical and fusion ties with content hashes, keeping dense order."""
    hashes = {k: hashlib.sha256(text.encode()).hexdigest() for k, text in texts.items()}
    original = {digest: k for k, digest in hashes.items()}
    if len(original) != len(texts):
        raise ValueError("Expected distinct passages")
    bm = lexical({digest: texts[k] for digest, k in original.items()})
    rrf = {q: fuse(bm[q], [hashes[k] for k in row]) for q, row in dense_rows.items()}
    return {
        name: {q: [original[k] for k in keys] for q, keys in rows.items()}
        for name, rows in (("bm25", bm), ("rrf", rrf))
    }


if __name__ == "__main__":
    texts = corpus()
    if sys.argv[3:] == ["stress"]:
        texts.update(variants())
    a = lexical(texts)
    b = dense(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), texts)
    print(json.dumps({"bm25": a, "gemma": b, "rrf": {q: fuse(a[q], b[q]) for q in a}}))
