"""Rank selectors shared by offline replays and the C20 isolated hook."""

import re


def fuse(
    a: list[str], b: list[str], *, constant: int = 60, depth: int = 32
) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in (a, b):
        for position, key in enumerate(ranking, 1):
            scores[key] = scores.get(key, 0) + 1 / (constant + position)
    return sorted(scores, key=lambda k: (-scores[k], k))[:depth]


def mmr(seeds: list[str], texts: dict[str, str], *, weight: float = 0.5) -> list[str]:
    """Blend linear rank relevance with maximum word-set Jaccard redundancy."""
    if not 0 <= weight <= 1 or len(set(seeds)) != len(seeds):
        raise ValueError("Invalid MMR parameters")
    words = {k: set(re.findall(r"\w+", texts[k].casefold())) for k in seeds}
    relevance = {k: 1 - i / len(seeds) for i, k in enumerate(seeds)}
    overlap = dict.fromkeys(seeds, 0.0)
    result: list[str] = []
    while overlap and len(result) < 32:
        chosen = max(
            overlap, key=lambda k: weight * relevance[k] - (1 - weight) * overlap[k]
        )
        result.append(chosen)
        del overlap[chosen]
        a = words[chosen]
        for k in overlap:
            b = words[k]
            overlap[k] = max(overlap[k], len(a & b) / max(1, len(a | b)))
    return result
