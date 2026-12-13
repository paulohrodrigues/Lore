"""Frozen v1 policy for authorized, current candidates, ordered best first."""

from collections.abc import Sequence
from math import isfinite

MODEL = "bge-fp32"
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
MIN_COSINE = 0.52
WINDOW = 50
K = 60
CONTEXT = 10
TOKEN_BUDGET = 2000


def accepts(peak: float) -> bool:
    return isfinite(peak) and peak >= MIN_COSINE


def fuse(strict: Sequence[str], dense: Sequence[str], peak: float) -> list[str]:
    """Below the semantic threshold retain only strict lexical matches."""
    scores: dict[str, float] = {}
    semantic = dense if accepts(peak) else ()
    for ranking in (strict, semantic):
        for rank, key in enumerate(dict.fromkeys(ranking), 1):
            if rank > WINDOW:
                break
            scores[key] = scores.get(key, 0.0) + 1 / (K + rank)
    return sorted(scores, key=lambda key: (-scores[key], key))[:WINDOW]
