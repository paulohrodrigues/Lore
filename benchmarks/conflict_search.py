"""Measure whether both conflicting rules survive a bounded shortlist."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from benchmarks.conflict_tasks import fixture
from benchmarks.scope_search import key
from benchmarks.version_search import fuse, lexical, rank_dense, shared_delivery

RESULTS = Path(__file__).with_name("conflict-results")


def inputs() -> tuple[dict[str, str], dict[str, str], list[str]]:
    folders, cases = fixture()
    texts = {key(t): t for t in [*shared_delivery().values(), *folders]}
    questions = [c.question for c in cases]
    if len(texts) != 10436 or len(set(questions)) != 36:
        raise ValueError("Unexpected fixture")
    return texts, {key(t): path for t, path in folders.items()}, questions


def expand(seeds: list[str], folders: dict[str, str]) -> list[str]:
    """Insert at most four same-folder neighbors per original hit, in hash order."""
    groups: dict[str, list[str]] = defaultdict(list)
    for k in sorted(folders):
        groups[folders[k]].append(k)
    result: dict[str, None] = {}
    for seed in seeds:
        result[seed] = None
        if seed in folders:
            siblings = [k for k in groups[folders[seed]] if k != seed]
            result.update(dict.fromkeys(siblings[:4]))
        if len(result) >= 32:
            break
    return list(result)[:32]


def diversify(seeds: list[str], folders: dict[str, str]) -> list[str]:
    """Defer the fifth and later hits from each folder, then fill unused slots."""
    counts: dict[str, int] = defaultdict(int)
    first: list[str] = []
    rest: list[str] = []
    for k in seeds:
        group = folders.get(k, k)
        counts[group] += 1
        (first if counts[group] <= 4 else rest).append(k)
    return (first + rest)[:32]


def controlled(rows: dict[str, list[str]], both: bool) -> dict[str, list[str]]:
    """Diagnostic intervention only. Uses labels to vary visible evidence."""
    result: dict[str, list[str]] = {}
    for c in fixture()[1]:
        if c.conflict:
            first, second = c.conflict
            other = [t for t in rows[c.question] if t not in c.conflict]
            items = [first, *other]
            if both:
                items[1] = second
            result[c.question] = items[:31]
    return result


def pools(path: Path) -> dict[str, dict[str, list[str]]]:
    texts, folders, questions = inputs()
    dense: dict[str, list[str]] = json.loads(path.read_text())
    if set(dense) != set(questions) or any(
        len(row) != 128 or len(set(row)) != 128 or set(row) - texts.keys()
        for row in dense.values()
    ):
        raise ValueError("Invalid dense lists")
    bm = lexical(texts, questions, depth=128)
    rows = {q: fuse(bm[q][:32], dense[q][:32]) for q in questions}
    wide = {q: fuse(bm[q], dense[q], depth=128) for q in questions}
    return {
        "wide": {q: [texts[k] for k in seeds[:32]] for q, seeds in wide.items()},
        "diverse": {
            q: [texts[k] for k in diversify(seeds, folders)]
            for q, seeds in wide.items()
        },
        "baseline": {q: [texts[k] for k in seeds] for q, seeds in rows.items()},
        "expanded": {
            q: [texts[k] for k in expand(seeds, folders)] for q, seeds in rows.items()
        },
    }


if __name__ == "__main__":
    texts, folders, questions = inputs()
    original = shared_delivery()
    original.update({k: texts[k] for k in folders})
    rows = rank_dense(
        Path(sys.argv[1]).resolve(),
        Path(sys.argv[2]),
        original,
        sorted(folders),
        questions,
        depth=128,
    )
    print(json.dumps({q: [key(original[k]) for k in row] for q, row in rows.items()}))
