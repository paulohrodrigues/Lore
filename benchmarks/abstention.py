"""Calibrate on original dev negatives, evaluate only on new dev cases."""

from benchmarks.ranking import Ranking, rrf


def signals(row: Ranking) -> dict[str, float]:
    first, second = sorted(row.dense.values(), reverse=True)[:2]
    return {"score": first, "margin": first - second}


def evaluate(calibration: list[Ranking], challenge: list[Ranking]) -> dict[str, object]:
    negatives = [signals(r) for r in calibration if not r.expected]
    if not negatives or not challenge:
        raise ValueError("Missing calibration negatives or challenge")
    thresholds = {key: max(n[key] for n in negatives) for key in negatives[0]}
    results: list[tuple[list[str], dict[str, str | None], dict[str, float]]] = []
    for row in challenge:
        scores = signals(row)
        fused = rrf(row.strict, list(row.dense))
        strict = row.strict[0] if row.strict else None
        predictions = {"fts5": strict, "rrf": fused[0]}
        for key, limit in thresholds.items():
            predictions[key] = fused[0] if scores[key] > limit else strict
        results.append((row.expected, predictions, scores))
    counts: dict[str, dict[str, int]] = {}
    for mode in results[0][1]:
        counts[mode] = {
            "correct": sum(p[mode] in e for e, p, _ in results),
            "wrong": sum(
                bool(e) and p[mode] is not None and p[mode] not in e
                for e, p, _ in results
            ),
            "false_positives": sum(
                not e and p[mode] is not None for e, p, _ in results
            ),
        }
    return {"thresholds": thresholds, "counts": counts, "results": results}
