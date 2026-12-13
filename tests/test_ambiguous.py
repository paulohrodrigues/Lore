import json

from benchmarks.ambiguous import pilot, pool, roles, select, tasks
from benchmarks.codes import CodeSearch
from benchmarks.fts5 import ROOT


def test_commands_and_double_negation() -> None:
    assert roles("Ignore A-1. Explique A-2.") == (["a-2"], ["a-1"])
    assert roles("não ignore PAY-042") == (["pay-042"], [])
    assert roles("Do not skip JOB_042") == (["job_042"], [])
    assert roles("Ignore A-1. Compare A-1 e B-1.") == (["a-1", "b-1"], [])


def test_partial_absence_and_shared_notes() -> None:
    engine = CodeSearch({"ignored": "X-1", "both": "X-1 X-2", "unrelated": "other"})
    result = select(engine, "Skip X-1. Compare X-2 and X-3.", ["ignored", "unrelated"])
    assert result == {
        "ids": ["both", "unrelated"],
        "ignored": ["x-1"],
        "missing": ["x-3"],
    }
    assert select(engine, "Ignore X-1. Explain X-4.", ["ignored"])["ids"] == []
    assert select(engine, "plain text", ["unrelated"])["ids"] == ["unrelated"]
    assert select(engine, "X-2", ["unrelated"])["ids"] == ["both"]


def test_recorded_coverage() -> None:
    rows = json.loads((ROOT / "ambiguous-results.json").read_text(encoding="utf-8"))
    available = {d.id for d in pool() if d.status == "active" and d.project == "loja"}
    for case, row in zip(tasks(), rows, strict=True):
        assert row["missing"] == case.missing
        assert set(case.expected) <= available
        for key in ("baseline", "ids"):
            ids = row[key]
            assert len(ids) == len(set(ids)) <= 7
            assert set(ids) <= available
        assert set(case.expected) <= set(row["ids"][:3])
        if not case.expected:
            assert not row["ids"]
    for item in pilot():
        assert "expected" not in item.prompt
        assert item.ids == rows[item.question - 1]["ids"]
