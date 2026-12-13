"""Ranking and abstention experiments on development queries only."""

import re
import sqlite3
from dataclasses import dataclass

from benchmarks.fts5 import AS_OF, metrics

STOP = {
    "a",
    "ao",
    "aos",
    "as",
    "o",
    "os",
    "e",
    "um",
    "uma",
    "de",
    "da",
    "das",
    "do",
    "dos",
    "em",
    "na",
    "no",
    "nas",
    "nos",
    "para",
    "por",
    "com",
    "que",
    "qual",
    "quando",
    "como",
    "quanto",
    "quem",
    "é",
    "já",
    "se",
    "the",
    "of",
    "is",
    "an",
    "to",
    "in",
    "on",
    "for",
    "can",
    "how",
    "which",
    "when",
    "what",
    "does",
    "are",
}


def partial(
    db: sqlite3.Connection, query: str, eligible: dict[str, str], *, limit: int = 50
) -> dict[str, float]:
    """OR + BM25 on the synthetic index, which has one chunk per record."""
    tokens = re.findall(r"[^\W_]+", query.lower())
    terms = [token for token in tokens if token not in STOP] or tokens
    if not terms:
        return {}
    expression = " OR ".join(f'"{term}"' for term in dict.fromkeys(terms))
    now = AS_OF.timestamp()
    rows = db.execute(
        """
        SELECT f.id, -bm25(search,3.0,1.0) AS score
        FROM search JOIN chunks c ON c.rowid=search.rowid JOIN files f ON f.id=c.memory
        WHERE search MATCH ? AND f.status='active' AND f.start<=? AND (f.end IS NULL OR f.end>?)
        ORDER BY score DESC,f.id LIMIT ?
    """,
        (expression, now, now, limit),
    )
    return {eligible[key]: score for key, score in rows}


@dataclass(frozen=True)
class Ranking:
    expected: list[str]
    strict: list[str]
    lexical: dict[str, float]
    dense: dict[str, float]


def rrf(lexical: list[str], dense: list[str]) -> list[str]:
    scores: dict[str, float] = {}
    for ranking in (lexical, dense):
        for rank, key in enumerate(ranking[:50], 1):
            scores[key] = scores.get(key, 0.0) + 1 / (60 + rank)
    return sorted(scores, key=lambda key: (-scores[key], key))[:50]


def blend(lexical: dict[str, float], dense: dict[str, float]) -> list[str]:
    """Equal weights after per-query scaling. Dense contains the entire active pool."""
    peak = max(lexical.values(), default=0.0) or 1.0
    low = min(dense.values())
    span = max(dense.values()) - low or 1.0
    scores = {
        key: 0.5 * ((value - low) / span + lexical.get(key, 0.0) / peak)
        for key, value in dense.items()
    }
    return sorted(scores, key=lambda key: (-scores[key], key))[:50]


def rankings(rows: list[Ranking], i: int) -> dict[str, list[str]]:
    row = rows[i]
    # Leave this query out when estimating the rejection threshold.
    negatives = [
        max(r.dense.values()) for j, r in enumerate(rows) if not r.expected and i != j
    ]
    if not negatives:
        raise ValueError("A calibração precisa de pelo menos duas consultas negativas.")
    confident = max(row.dense.values()) > max(negatives)
    dense = list(row.dense)[:50]
    lexical = list(row.lexical)
    strict_rrf = rrf(row.strict, dense)
    return {
        "fts5": row.strict,
        "or": lexical,
        "dense": dense,
        "rrf": strict_rrf,
        "or_rrf": rrf(lexical, dense),
        "blend": blend(row.lexical, row.dense),
        "selective": strict_rrf if confident else row.strict,
    }


def summary(rows: list[Ranking]) -> dict[str, dict[str, int | float]]:
    modes: dict[str, list[tuple[list[str], list[str]]]] = {}
    for i, row in enumerate(rows):
        for mode, hits in rankings(rows, i).items():
            modes.setdefault(mode, []).append((row.expected, hits))
    return {
        mode: {
            **metrics(pairs),
            "top1": sum(bool(hits) and hits[0] in expected for expected, hits in pairs),
            "top3": sum(
                bool(set(hits[:3]).intersection(expected)) for expected, hits in pairs
            ),
            "wrong_first": sum(
                bool(expected and hits) and hits[0] not in expected
                for expected, hits in pairs
            ),
        }
        for mode, pairs in modes.items()
    }


def answerability_auc(rows: list[Ranking]) -> float:
    positives = [max(r.dense.values()) for r in rows if r.expected]
    negatives = [max(r.dense.values()) for r in rows if not r.expected]
    if not positives or not negatives:
        raise ValueError("AUC requer ambas as classes")
    return sum((p > n) + 0.5 * (p == n) for p in positives for n in negatives) / (
        len(positives) * len(negatives)
    )
