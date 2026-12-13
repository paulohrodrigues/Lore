"""Compare whole and explicit subqueries on a fixed development challenge."""

import argparse
import hashlib
import json
import os
from importlib import import_module
from importlib.metadata import version
from itertools import zip_longest
from pathlib import Path
from typing import Any

from benchmarks.artifacts import MANIFEST, verify_variant
from benchmarks.compare import encoder
from benchmarks.distractors import distractors
from benchmarks.fts5 import ROOT, Case, Document


def parts(query: str) -> list[str]:
    return [piece.strip() + "?" for piece in query.split("?") if piece.strip()]


def interleave(lists: list[list[str]]) -> list[str]:
    return list(
        dict.fromkeys(
            key for group in zip_longest(*lists) for key in group if key is not None
        )
    )


def coverage(
    cases: list[Case], hits: list[list[str]], k: int
) -> dict[str, int | float]:
    recalls: list[float] = []
    extra = 0
    for case, ids in zip(cases, hits, strict=True):
        expected = set(case.expected)
        found = len(expected.intersection(ids[:k]))
        recalls.append(found / len(expected))
        extra += len(ids[:k]) - found
    return {
        "complete": recalls.count(1.0),
        "macro_recall": sum(recalls) / len(recalls),
        "extra": extra,
    }


def run(root: Path, variant: str) -> dict[str, Any]:
    verify_variant(root, variant)
    source = (ROOT / "memories.jsonl").read_text(encoding="utf-8")
    labels = (ROOT / "multi.jsonl").read_text(encoding="utf-8")
    docs = [Document.model_validate_json(line) for line in source.splitlines()]
    pool = [d for d in docs if d.project == "loja" and d.status == "active"]
    ids = [d.id for d in pool]
    cases = [Case.model_validate_json(line) for line in labels.splitlines()]
    for c in cases:
        if (
            c.split != "dev"
            or c.project != "loja"
            or not set(c.expected) <= set(ids)
            or not c.expected
        ):
            raise ValueError("Invalid challenge")
    np = import_module("numpy")
    faiss = import_module("faiss")
    faiss.omp_set_num_threads(4)
    embed = encoder(root, variant, np)

    def vectors(texts: list[str]) -> Any:
        matrix = np.ascontiguousarray(embed(texts), dtype=np.float32)
        if not np.isfinite(matrix).all() or (np.linalg.norm(matrix, axis=1) == 0).any():
            raise ValueError("Invalid embedding")
        faiss.normalize_L2(matrix)
        return matrix

    index = faiss.IndexFlatIP(384 if variant == "mini-uint8" else 1024)
    noise = distractors()
    ids.extend(d.id for d in noise)
    cache: dict[str, Any] = {}

    def search(query: str) -> list[str]:
        if query not in cache:
            cache[query] = vectors([query])
        _, indices = index.search(cache[query], 10)
        return [ids[int(i)] for i in indices[0]]

    scales: dict[str, Any] = {}
    for batch in (pool, noise[:256], noise[256:1024], noise[1024:]):
        for start in range(0, len(batch), 8):
            index.add(vectors([d.text for d in batch[start : start + 8]]))
        whole = [search(c.query) for c in cases]
        split = [interleave([search(q) for q in parts(c.query)])[:10] for c in cases]
        combined = [interleave([a, b])[:10] for a, b in zip(whole, split, strict=True)]
        runs = {"whole": whole, "split": split, "combined": combined}
        scales[str(index.ntotal)] = {
            "metrics": {
                name: {str(k): coverage(cases, hits, k) for k in (3, 5, 10)}
                for name, hits in runs.items()
            },
            "hits": runs,
        }
    return {
        "variant": variant,
        "revision": MANIFEST[
            "mini" if variant == "mini-uint8" else "bge-full"
        ].revision,
        "sha256": hashlib.sha256((source + "\0" + labels).encode()).hexdigest(),
        "packages": {
            p: version(p) for p in ("onnxruntime", "numpy", "tokenizers", "faiss-cpu")
        },
        "noise_sha256": hashlib.sha256(
            "\n".join(d.text for d in noise).encode()
        ).hexdigest(),
        "scales": scales,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("variant", choices=["mini-uint8", "bge-fp32"])
    args = parser.parse_args()
    os.environ.update(TOKENIZERS_PARALLELISM="false", OPENBLAS_NUM_THREADS="1")
    print(json.dumps(run(args.cache, args.variant)))
