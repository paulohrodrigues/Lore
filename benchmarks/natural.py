"""Retrieve only synthetic dev notes, offline. Never invoke a generation service."""

import hashlib
import json
import os
from importlib import import_module
from pathlib import Path
from typing import Any

from benchmarks.artifacts import MANIFEST, verify_variant
from benchmarks.compare import encoder
from benchmarks.distractors import distractors
from benchmarks.fts5 import ROOT, Case, Document


def corpus(*, decision: bool = False) -> tuple[list[Case], list[Document]]:
    docs = [
        Document.model_validate_json(line)
        for line in (ROOT / "memories.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    pool = [d for d in docs if d.project == "loja" and d.status == "active"]
    cases = [
        Case.model_validate_json(line)
        for line in (ROOT / ("decision.jsonl" if decision else "natural.jsonl"))
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    allowed = {d.id for d in pool}
    if any(
        c.split != "dev" or c.project != "loja" or not set(c.expected) <= allowed
        for c in cases
    ):
        raise ValueError("Invalid natural challenge")
    return cases, pool + distractors()


def digest(cases: list[Case], pool: list[Document]) -> str:
    return hashlib.sha256(
        "\n".join(x.model_dump_json() for x in [*cases, *pool]).encode()
    ).hexdigest()


def retrieve(root: Path, *, decision: bool = False) -> dict[str, Any]:
    cases, pool = corpus(decision=decision)
    verify_variant(root, "bge-fp32")
    np = import_module("numpy")
    faiss = import_module("faiss")
    faiss.omp_set_num_threads(4)
    embed = encoder(root, "bge-fp32", np)

    def vectors(texts: list[str]) -> Any:
        matrix = np.ascontiguousarray(embed(texts), dtype=np.float32)
        if not np.isfinite(matrix).all() or (np.linalg.norm(matrix, axis=1) == 0).any():
            raise ValueError("Invalid embedding")
        faiss.normalize_L2(matrix)
        return matrix

    index = faiss.IndexFlatIP(1024)
    for start in range(0, len(pool), 8):
        index.add(vectors([d.text for d in pool[start : start + 8]]))
    hits: list[list[str]] = []
    for case in cases:
        _, indices = index.search(vectors([case.query]), 10)
        hits.append([pool[int(i)].id for i in indices[0]])
    return {
        "revision": MANIFEST["bge-full"].revision,
        "sha256": digest(cases, pool),
        "hits": hits,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--decision", action="store_true")
    args = parser.parse_args()

    os.environ.update(TOKENIZERS_PARALLELISM="false", OPENBLAS_NUM_THREADS="1")
    print(json.dumps(retrieve(args.root, decision=args.decision), indent=2))
