"""C15 ranking and offline validation. Only generated text enters prompts."""

import hashlib
import json
import sys
from pathlib import Path

from benchmarks.scope_tasks import generate
from benchmarks.version_search import fuse, lexical, rank_dense, shared_delivery


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def inputs() -> tuple[dict[str, str], list[str], list[str]]:
    notes, cases = generate()
    background = list(shared_delivery().values())
    texts = {key(t): t for t in background + notes}
    queries = [c.question for c in cases]
    if len(texts) != 10000 or len(set(queries)) != len(queries):
        raise ValueError("Duplicate fixture")
    return texts, sorted(map(key, notes)), queries


def rankings(path: Path) -> dict[str, dict[str, list[str]]]:
    texts, _, queries = inputs()
    dense: dict[str, list[str]] = json.loads(path.read_text())
    if set(dense) != set(queries) or any(
        len(row) != 32 or len(set(row)) != 32 or set(row) - texts.keys()
        for row in dense.values()
    ):
        raise ValueError("Invalid dense lists")
    bm = lexical(texts, queries)
    return {
        "bm25": bm,
        "gemma": dense,
        "fusion": {q: fuse(bm[q], dense[q]) for q in queries},
    }


def pools(path: Path) -> dict[str, list[str]]:
    texts, _, _ = inputs()
    return {q: [texts[k] for k in row] for q, row in rankings(path)["fusion"].items()}


if __name__ == "__main__":
    texts, notes, queries = inputs()
    original = shared_delivery()
    original.update({k: texts[k] for k in notes})
    rows = rank_dense(
        Path(sys.argv[1]).resolve(), Path(sys.argv[2]), original, notes, queries
    )
    print(json.dumps({q: [key(original[k]) for k in row] for q, row in rows.items()}))
