"""One variant per fresh Linux process. Only local, verified artifacts and dev queries."""

import argparse
import hashlib
import json
import math
import os
import platform
import resource
import sqlite3
import statistics
from collections.abc import Callable
from contextlib import closing
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Any

from benchmarks.abstention import evaluate
from benchmarks.artifacts import MANIFEST, VARIANTS, verify_variant
from benchmarks.fts5 import AS_OF, ROOT, VERSION, Case, Document, materialize
from benchmarks.ranking import Ranking, answerability_auc, partial, rankings, summary
from lore.index import database, rebuild, search

THREADS = 4
BATCH = 8
REPEATS = 3
Encoder = Callable[[list[str]], Any]


def encoder(root: Path, variant: str, np: Any) -> Encoder:
    name, weights = VARIANTS[variant]
    directory = root / name
    if variant.endswith("-st"):
        torch = import_module("torch")
        torch.set_num_threads(THREADS)
        st = import_module("sentence_transformers")
        model = st.SentenceTransformer(
            str(directory),
            device="cpu",
            local_files_only=True,
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
        return lambda texts: model.encode(
            texts, convert_to_numpy=True, show_progress_bar=False, batch_size=BATCH
        )

    ort = import_module("onnxruntime")
    options = ort.SessionOptions()
    options.intra_op_num_threads = THREADS
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(directory / weights),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    tokenizer_file = "onnx/tokenizer.json" if name == "bge-full" else "tokenizer.json"
    tokenizer = import_module("tokenizers").Tokenizer.from_file(
        str(directory / tokenizer_file)
    )
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>"), pad_token="<pad>")
    tokenizer.enable_truncation(max_length=128 if name == "mini" else 512)
    names = {item.name for item in session.get_inputs()}
    output_names = [item.name for item in session.get_outputs()]
    output = (
        "sentence_embedding"
        if "sentence_embedding" in output_names
        else "last_hidden_state"
    )

    def embed(texts: list[str]) -> Any:
        encoded = tokenizer.encode_batch(texts)
        ids = np.asarray([item.ids for item in encoded], dtype=np.int64)
        mask = np.asarray([item.attention_mask for item in encoded], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in names:
            feed["token_type_ids"] = np.zeros_like(ids)
        hidden = session.run([output], feed)[0]
        if output == "sentence_embedding":
            return hidden
        if name.startswith("bge"):
            return hidden[:, 0, :]
        return (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)

    return embed


def measure(
    root: Path, variant: str, pairs: bool = False, rerank: bool = False
) -> dict[str, Any]:
    if rerank:
        if variant != "mini-uint8":
            raise ValueError("Expected mini-uint8")
        pairs = True
    name, _ = VARIANTS[variant]
    size = verify_variant(root, variant)
    start = perf_counter_ns()
    np = import_module("numpy")
    faiss = import_module("faiss")
    faiss.omp_set_num_threads(THREADS)
    embed = encoder(root, variant, np)
    load_ms = (perf_counter_ns() - start) / 1e6
    source = (ROOT / "memories.jsonl").read_text(encoding="utf-8")
    labels = (ROOT / "queries.jsonl").read_text(encoding="utf-8")
    documents = [Document.model_validate_json(line) for line in source.splitlines()]
    pool = [
        doc for doc in documents if doc.project == "loja" and doc.status == "active"
    ]
    cases = [
        q
        for line in labels.splitlines()
        if (q := Case.model_validate_json(line)).split == "dev"
    ]

    boundary = len(cases)
    if pairs:
        extra = (ROOT / "pairs.jsonl").read_text(encoding="utf-8")
        challenge = [Case.model_validate_json(line) for line in extra.splitlines()]
        if any(q.split != "dev" or q.project != "loja" for q in challenge) or len(
            {q.query for q in cases + challenge}
        ) != boundary + len(challenge):
            raise ValueError("Invalid or duplicate challenge")
        cases.extend(challenge)
        labels += "\0" + extra

    def vectors(texts: list[str], kind: str) -> Any:
        if name == "e5":
            texts = [f"{kind}: {text}" for text in texts]
        matrix = np.ascontiguousarray(embed(texts), dtype=np.float32)
        if (
            matrix.shape != (len(texts), dim)
            or not np.isfinite(matrix).all()
            or (np.linalg.norm(matrix, axis=1) == 0).any()
        ):
            raise ValueError("Invalid embedding")
        faiss.normalize_L2(matrix)
        return matrix

    dim = 1024 if name.startswith("bge") else 384
    start = perf_counter_ns()
    index = faiss.IndexFlatIP(dim)
    for offset in range(0, len(pool), BATCH):
        index.add(
            vectors([doc.text for doc in pool[offset : offset + BATCH]], "passage")
        )
    index_ms = (perf_counter_ns() - start) / 1e6

    def retrieve(query: str) -> tuple[dict[str, float], float]:
        t = perf_counter_ns()
        scores, ids = index.search(vectors([query], "query"), len(pool))
        elapsed = (perf_counter_ns() - t) / 1e6
        return {
            pool[int(i)].id: float(score)
            for i, score in zip(ids[0], scores[0], strict=True)
        }, elapsed

    _, cold = retrieve("consulta de aquecimento")
    timings: list[float] = []
    dense: list[dict[str, float]] = []
    for iteration in range(REPEATS):
        for case in cases:
            result, ms = retrieve(case.query)
            timings.append(ms)
            if iteration == 0:
                dense.append(result)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    rows: list[Ranking] = []
    with TemporaryDirectory(prefix="lore-compare-") as tmp:
        records, eligible = materialize(Path(tmp), "loja", documents)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            for case, scores in zip(cases, dense, strict=True):
                if case.project != "loja" or not set(case.expected) <= set(
                    eligible.values()
                ):
                    raise ValueError("Invalid dev label")
                strict = [
                    eligible[h["id"]]
                    for h in search(records, case.query, 50, now=AS_OF)
                ]
                rows.append(
                    Ranking(
                        case.expected, strict, partial(db, case.query, eligible), scores
                    )
                )

    packages = ["numpy", "faiss-cpu", "tokenizers"] + (
        ["torch", "sentence-transformers", "transformers"]
        if variant.endswith("-st")
        else ["onnxruntime"]
    )
    metadata = {
        "variant": variant,
        "revision": MANIFEST[name].revision,
        "corpus": VERSION,
        "sha256": hashlib.sha256((source + "\0" + labels).encode()).hexdigest(),
        "split": "dev",
        "eligible": len(pool),
        "dimension": dim,
        "threads": THREADS,
        "batch": BATCH,
        "python": platform.python_version(),
        "platform": platform.machine(),
        "sqlite": sqlite3.sqlite_version,
        "packages": {p: version(p) for p in packages},
        "artifact_bytes": size,
        "peak_mib": peak,
        "ms": {
            "load": load_ms,
            "index": index_ms,
            "first_query": cold,
            "queries": len(timings),
            "p50": statistics.median(timings),
            "p95": sorted(timings)[math.ceil(0.95 * len(timings)) - 1],
        },
    }
    if rerank:
        from benchmarks.rerank import run

        return {
            **metadata,
            "challenge": "pairs-v1",
            **run(root, THREADS, cases, rows, boundary, pool),
        }
    if pairs:
        return {
            **metadata,
            "challenge": "pairs-v1",
            **evaluate(rows[:boundary], rows[boundary:]),
        }
    return {
        **metadata,
        "answerability_auc": answerability_auc(rows),
        "metrics": summary(rows),
        "queries": [
            {
                "query": case.query,
                "expected": case.expected,
                "score": max(rows[i].dense.values()),
                "first": {
                    mode: hits[0] if hits else None
                    for mode, hits in rankings(rows, i).items()
                },
            }
            for i, case in enumerate(cases)
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("variant", choices=sorted(set(VARIANTS) - {"bge-rank"}))
    parser.add_argument("--pairs", action="store_true")
    parser.add_argument("--rerank", action="store_true")
    args = parser.parse_args()
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        OMP_NUM_THREADS=str(THREADS),
        MKL_NUM_THREADS=str(THREADS),
        OPENBLAS_NUM_THREADS="1",
    )
    print(
        json.dumps(
            measure(args.cache.resolve(), args.variant, args.pairs, args.rerank),
            ensure_ascii=False,
            indent=2,
        )
    )
