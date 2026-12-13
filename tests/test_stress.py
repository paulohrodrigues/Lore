import json

import pytest

from benchmarks.diversity import Diversifier, words
from benchmarks.fts5 import ROOT
from benchmarks.stress import build, examples, rewrite


def test_stress_pairs() -> None:
    data = examples()
    assert len({e.query for e in data}) == len(data) == 12
    assert all(len(e.facts) == 2 for e in data)
    assert len({topic for e in data for topic, _ in e.facts}) == 24
    for ex in data:
        for _, text in ex.facts:
            assert text not in rewrite(ex.query)
    with pytest.raises(ValueError):
        build(data, 3, False)
    for count, long in ((0, False), (2, False), (8, False), (8, True)):
        fields = 12 if long else 3
        common = build(data, count, False, long=long)
        rare = build(data, count, True, long=long)
        assert len(common) == len({d.id for d in common}) == 2135 + 24 * count
        for a, b in zip(common, rare, strict=True):
            assert a.id == b.id and a.project == b.project == "loja"
            assert a.status == b.status == "active"
            if a.id.startswith("extra-"):
                assert a.text != b.text
                assert words(a.text)[:-fields] == words(b.text)[:-fields]
                assert len(a.text.encode()) == len(b.text.encode())
            else:
                assert a == b


def test_mmr_without_initial_notes() -> None:
    engine = Diversifier({"a": "um teste", "b": "outro exemplo"})
    assert engine.mmr([], ["b", "a"], {"a": 1.0, "b": 0.1}) == ["a", "b"]


def test_saved_stress_rankings() -> None:
    data = examples()
    results = json.loads((ROOT / "stress-results.json").read_text(encoding="utf-8"))[
        "runs"
    ]
    for key, trial in results.items():
        pool = build(
            data, int(key.split("-")[0]), key.endswith("unique"), long="long" in key
        )
        allowed = {d.id for d in pool}
        assert trial["size"] == len(allowed)
        assert len(trial["hits"]) == len(data)
        for mode, scores in trial["metrics"].items():
            hits = [r[mode] for r in trial["hits"]]
            assert all(
                len(ids) == len(set(ids)) <= 7 and set(ids) <= allowed for ids in hits
            )
            counts = [
                sum(f"fact-{i}-{j}" in ids for j in (1, 2))
                for i, ids in enumerate(hits, 1)
            ]
            assert scores == {
                "found": sum(counts),
                "complete": counts.count(2),
                "slots": sum(map(len, hits)),
            }
    for n in ("2", "8", "8-long"):
        for a, b in zip(
            results[f"{n}-shared"]["hits"], results[f"{n}-unique"]["hits"], strict=True
        ):
            for mode in ("baseline", "wide", "topics"):
                assert a[mode] == b[mode]
