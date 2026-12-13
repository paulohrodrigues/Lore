"""Offline cross-encoder experiment on five RRF candidates per query."""

import math
import resource
import statistics
from collections.abc import Callable
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Any

from benchmarks.artifacts import MANIFEST, verify_variant
from benchmarks.fts5 import Case, Document
from benchmarks.ranking import Ranking, rrf

Scorer = Callable[[str, list[str]], list[float]]


def load(root: Path, threads: int) -> Scorer:
    torch = import_module("torch")
    torch.set_num_threads(threads)
    folder = root / "rank"
    tokenizer = import_module("tokenizers").Tokenizer.from_file(
        str(folder / "tokenizer.json")
    )
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    tokenizer.enable_truncation(max_length=512)
    model = (
        import_module("transformers")
        .XLMRobertaForSequenceClassification.from_pretrained(
            str(folder), local_files_only=True, use_safetensors=True
        )
        .eval()
    )

    def score(query: str, texts: list[str]) -> list[float]:
        pairs = tokenizer.encode_batch([(query, text) for text in texts])
        with torch.inference_mode():
            logits = model(
                input_ids=torch.tensor([x.ids for x in pairs]),
                attention_mask=torch.tensor([x.attention_mask for x in pairs]),
            ).logits
        return [float(x) for x in logits[:, 0].tolist()]

    return score


def experiment(
    cases: list[Case],
    rows: list[Ranking],
    boundary: int,
    docs: dict[str, str],
    score: Scorer,
) -> dict[str, Any]:
    if not 0 < boundary < len(cases):
        raise ValueError("Missing calibration or evaluation")
    observations: list[dict[str, Any]] = []
    times: list[float] = []
    for case, row in zip(cases, rows, strict=True):
        if (
            case.split != "dev"
            or case.project != "loja"
            or case.expected != row.expected
        ):
            raise ValueError("Unexpected case")
        ids = rrf(row.strict, list(row.dense))[:5]
        start = perf_counter()
        logits = score(case.query, [docs[key] for key in ids])
        times.append(1000 * (perf_counter() - start))
        if len(logits) != len(ids) or not all(map(math.isfinite, logits)):
            raise ValueError("Invalid logits")
        observations.append(
            {
                "query": case.query,
                "expected": row.expected,
                "ids": ids,
                "logits": logits,
                "dense": max(row.dense.values()),
                "strict": row.strict[0] if row.strict else None,
            }
        )
    negatives = [o for o in observations[:boundary] if not o["expected"]]
    limit = max(max(o["logits"]) for o in negatives)
    cosine = max(o["dense"] for o in negatives)
    for o in observations:
        best = max(o["logits"])
        first = o["ids"][o["logits"].index(best)]
        fallback = o["strict"]
        base = o["ids"][0] if o["dense"] > cosine else fallback
        o["predictions"] = {
            "rrf": o["ids"][0],
            "cosine": base,
            "rerank": first,
            "filtered": first if best > limit else fallback,
            "cascade": base if base is not None else (first if best > limit else None),
            "both": first if best > limit and o["dense"] > cosine else fallback,
        }
    evaluation = observations[boundary:]
    counts: dict[str, dict[str, int]] = {}
    for mode in ("rrf", "cosine", "rerank", "filtered", "both", "cascade"):
        hits = [(o["expected"], o["predictions"][mode]) for o in evaluation]
        counts[mode] = {
            "correct": sum(hit in labels for labels, hit in hits),
            "wrong": sum(
                bool(labels) and hit is not None and hit not in labels
                for labels, hit in hits
            ),
            "false_positives": sum(
                not labels and hit is not None for labels, hit in hits
            ),
        }
    return {
        "evaluation_counts": counts,
        "cascade_calls": sum(o["predictions"]["cosine"] is None for o in evaluation),
        "calibration_size": boundary,
        "cosine_limit": cosine,
        "logit_limit": limit,
        "observations": observations,
        "rerank_ms": {
            "p50": statistics.median(times),
            "p95": sorted(times)[math.ceil(len(times) * 0.95) - 1],
        },
    }


def run(
    root: Path,
    threads: int,
    cases: list[Case],
    rows: list[Ranking],
    boundary: int,
    pool: list[Document],
) -> dict[str, Any]:
    size = verify_variant(root, "bge-rank")
    start = perf_counter()
    scorer = load(root, threads)
    load_ms = 1000 * (perf_counter() - start)
    result = experiment(cases, rows, boundary, {d.id: d.text for d in pool}, scorer)
    return {
        **result,
        "reranker": MANIFEST["rank"].revision,
        "reranker_bytes": size,
        "reranker_load_ms": load_ms,
        "total_peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "reranker_packages": {
            p: version(p) for p in ("torch", "transformers", "safetensors")
        },
    }
