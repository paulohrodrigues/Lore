import json
from pathlib import Path

import pytest

from benchmarks.scope_report import RESULTS, conflicts, score, verify
from benchmarks.scope_search import inputs, key, pools, rankings
from benchmarks.scope_tasks import generate
from benchmarks.version_search import fuse


def test_scope_cases():
    notes, cases = generate()
    assert len(set(notes)) == 80
    assert len(cases) == len({c.question for c in cases}) == 128
    pairs = conflicts()
    assert len(pairs) == 32
    assert all(len(pair) == 2 and pair <= set(notes) for pair in pairs.values())
    gold = {c.question: set(c.required) for c in cases}
    assert all(not gold[q] for q in pairs)
    metrics = score(gold)
    assert metrics["complete"] == 64
    assert metrics["partial"] == 16
    assert metrics["hits"] == metrics["returned"] == 96
    assert metrics["abstentions"] == 48
    gold[cases[0].question].add(notes[0])
    gold[cases[3].question].clear()
    gold[cases[4].question].clear()
    gold.update(pairs)
    metrics = score(gold)
    assert metrics["complete"] == 63
    assert metrics["partial"] == 15
    assert metrics["exact"] == 93
    assert metrics["abstentions"] == 16
    with pytest.raises(ValueError):
        score({})


def test_scope_eligibility(tmp_path: Path):
    texts, notes, queries = inputs()
    assert len(texts) == 10000
    assert set(notes) == {key(t) for t in generate()[0]}
    rows = {q: notes[:32] for q in queries}
    path = tmp_path / "dense.json"
    for invalid in (notes[1], key("unrelated")):
        rows[queries[0]][0] = invalid
        path.write_text(json.dumps(rows))
        with pytest.raises(ValueError, match="Invalid dense"):
            rankings(path)


def test_fusion_constant():
    a = ["a", "b", "c", "d"]
    b = ["x", "y", "z", "d"]
    assert fuse(a, b)[0] == "d"
    assert fuse(a, b, constant=1)[0] == "a"


def test_scope_replay():
    items = pools(RESULTS / "dense.json")
    for name in ("baseline", "scoped"):
        path = RESULTS / f"{name}.json"
        scoped = name == "scoped"
        counts, tokens = verify(path, items, scoped=scoped)
        assert tokens > 0 and counts["returned"] >= counts["hits"]
        with pytest.raises(ValueError, match="Invalid model"):
            verify(path, items, scoped=not scoped)
