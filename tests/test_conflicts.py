import json
from pathlib import Path

import pytest

from benchmarks.conflict_report import coverage, decisions, measure
from benchmarks.conflict_search import RESULTS, controlled, diversify, expand, pools
from benchmarks.conflict_tasks import fixture


def test_visibility_and_intervention():
    lists = pools(RESULTS / "dense.json")
    baseline = lists["baseline"]
    assert coverage(baseline) == {"covered": 24, "0": 2, "1": 1, "2": 9}
    assert coverage(lists["diverse"]) == {"covered": 24, "2": 12}
    assert all(
        len(row) == len(set(row)) == 32
        for arm in lists.values()
        for row in arm.values()
    )
    one = controlled(baseline, False)
    both = controlled(baseline, True)
    for c in fixture()[1]:
        if c.conflict:
            a, b = one[c.question], both[c.question]
            assert len(a) == len(b) == 31
            assert [i for i in range(31) if a[i] != b[i]] == [1]
            assert a[0] == c.conflict[0] and c.conflict[1] not in a
            assert b[:2] == list(c.conflict)


def test_grouping_and_budget():
    seeds = [str(i) for i in range(40)]
    folders = {k: "a" for k in seeds[:36]}
    assert diversify(seeds, folders)[:8] == seeds[:4] + seeds[-4:]
    assert diversify(seeds, {}) == seeds[:32]
    assert expand(seeds, {"0": "a", "b": "a", "x": "other"}) == ["0", "b", *seeds[1:31]]
    assert len(set(expand(seeds, folders))) == 32


def test_abstention_is_separate_from_coverage():
    _, cases = fixture()
    answers = {c.question: set(c.required) for c in cases}
    answers[cases[0].question].update(cases[0].conflict)
    answers[cases[1].question].add("extra")
    assert measure(answers) == {
        "selected": 27,
        "complete": 24,
        "exact_positive": 23,
        "abstained": 11,
        "one_side": 0,
        "both_sides": 1,
    }


def test_reject_incomplete(tmp_path: Path):
    path = tmp_path / "results.json"
    path.write_text(json.dumps({}))
    with pytest.raises(ValueError):
        pools(path)
    with pytest.raises(ValueError):
        decisions(path, {"q": []}, guard=True)


def test_recorded_decisions():
    from benchmarks.conflict_report import report

    report()
    with pytest.raises(ValueError, match="Invalid model record"):
        decisions(
            RESULTS / "baseline.json",
            pools(RESULTS / "dense.json")["baseline"],
            guard=True,
        )
