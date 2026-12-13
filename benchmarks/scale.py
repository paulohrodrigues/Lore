"""Benchmark exact vector cost separately from the application and filesystem."""

import argparse
import hashlib
import json
import math
import resource
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any

from benchmarks.fts5 import AS_OF, ROOT, Case, Document, materialize, metrics
from benchmarks.natural import corpus
from lore.recall import recall
from lore.snapshot import snapshot
from lore.vectors import Provider, local


def sample(size: int) -> list[Document]:
    _, pool = corpus()
    return pool[:size] + [
        Document(
            project="loja",
            id=f"repeat-{i}",
            status="active",
            text=pool[63 + (i % 2048)].text,
        )
        for i in range(len(pool), size)
    ]


def times(delays: list[float]) -> dict[str, float]:
    return {
        str(p): round(sorted(delays)[math.ceil(len(delays) * p / 100) - 1] * 1000, 3)
        for p in (50, 95, 99)
    }


def measure(models: Path, size: int, root: Path) -> dict[str, Any]:
    docs = sample(size)
    cases = [
        c
        for line in (ROOT / "queries.jsonl").read_text().splitlines()
        if (c := Case.model_validate_json(line)).split == "dev"
    ]
    start = perf_counter()
    model = local(models)
    load = perf_counter() - start
    count = 0

    def encode(texts: list[str]) -> Any:
        nonlocal count
        count += len(texts)
        return model.encode(texts)

    provider = Provider(model.identity, model.dimension, encode)
    records, eligible = materialize(root, "loja", docs)
    start = perf_counter()
    with snapshot(records, provider) as view:
        assert view.index.ntotal == size
        raw = view.database.parent / "vectors.f32"
    build = perf_counter() - start
    distinct = count
    print("built", size, build, distinct, flush=True)
    disk = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    raw.write_bytes(b"broken")
    start = perf_counter()
    with snapshot(records, provider) as repaired:
        assert repaired.index.ntotal == size and count == distinct
    recovery = perf_counter() - start
    latencies: list[float] = []
    vector_ms: list[float] = []
    rows: dict[str, list[tuple[list[str], list[str]]]] = {"hybrid": [], "delivered": []}
    for i, c in enumerate(cases):
        start = perf_counter()
        ranking = recall(records, provider, c.query, now=AS_OF)
        latencies.append(perf_counter() - start)
        for name, values in rows.items():
            values.append(
                (c.expected, [eligible[key] for key in getattr(ranking, name)])
            )
        q = provider.normalized([c.query])
        start = perf_counter()
        repaired.index.search(q, size)
        vector_ms.append(perf_counter() - start)
        print(i, latencies[-1], flush=True)
    return {
        "size": size,
        "unique": distinct,
        "hash": hashlib.sha256(
            "".join(d.model_dump_json() for d in docs).encode()
        ).hexdigest(),
        "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "bytes": disk,
        "load_s": load,
        "index_s": build,
        "repair_s": recovery,
        "latency_ms": times(latencies),
        "search_only_ms": times(vector_ms),
        "quality": {name: metrics(values) for name, values in rows.items()},
    }


def micro(size: int) -> dict[str, Any]:
    np = import_module("numpy")
    faiss = import_module("faiss")
    rng = np.random.default_rng(42)
    index = faiss.IndexFlatIP(1024)
    start = perf_counter()
    for _ in range(size // 1000):
        matrix = rng.standard_normal((1000, 1024), dtype=np.float32)
        faiss.normalize_L2(matrix)
        index.add(matrix)
    build = perf_counter() - start
    delays: list[float] = []
    for pos in range(24):
        i = pos * size // 24
        q = index.reconstruct(i).reshape(1, -1)
        start = perf_counter()
        _, ids = index.search(q, size)
        delays.append(perf_counter() - start)
        assert ids[0][0] == i
    return {
        "size": size,
        "generation_index_s": build,
        "raw_bytes": size * 4096,
        "self_hits": 24,
        "peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "search_only_ms": times(delays),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("size", type=int, choices=(1000, 10000, 100000, 1000000))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        result = (
            micro(args.size)
            if args.size >= 100000
            else measure(args.models, args.size, Path(temp))
        )
        args.output.write_text(json.dumps(result, indent=2) + "\n")
