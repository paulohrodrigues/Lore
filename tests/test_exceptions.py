import json
from collections import Counter

import pytest

from benchmarks.exception_report import Snapshot, decode, measure
from benchmarks.exception_trial import RESULTS, Task, fixture
from benchmarks.scope_search import key
from benchmarks.version_search import shared_delivery


def test_targets():
    notes, tasks = fixture()
    assert len(notes) == 1200
    assert Counter(t.kind for t in tasks) == {
        "compare": 100,
        "specific": 100,
        "ambiguous": 100,
    }
    for t in tasks:
        assert len(set(t.targets)) == (1 if t.kind == "specific" else 2)
        assert all(
            "audit" not in notes[k] and notes[k].split()[0] in t.question
            for k in t.targets
        )
        if t.kind != "specific":
            assert [notes[k].split()[1] for k in t.targets] == ["standard", "express"]


def test_coverage():
    tasks = [
        Task("specific", "a", ("a",)),
        Task("compare", "b", ("a", "b")),
        Task("ambiguous", "c", ("a", "b")),
    ]
    rows = [["a", "b"] for _ in tasks]
    assert measure(tasks, rows, 1) == {
        "complete": 1,
        "sources": 2,
        "specific": 1,
        "one_side": 1,
        "ambiguous": 0,
        "compare": 0,
    }
    assert measure(tasks, rows, 2) == {
        "complete": 2,
        "sources": 3,
        "specific": 1,
        "compare": 1,
        "ambiguous": 1,
        "one_side": 0,
    }


def test_fixture_binding():
    texts, tasks = fixture()
    texts.update({key(t): t for t in shared_delivery().values()})
    data: Snapshot = json.loads(RESULTS.read_text())
    assert len(decode(data, texts, tasks)) == 300
    with pytest.raises(ValueError, match="Fixture mismatch"):
        decode(data, texts, tasks[::-1])
    for bad in (-1, True, len(texts), data["rows"][0][1]):
        data["rows"][0][0] = bad
        with pytest.raises(ValueError, match="Invalid dense"):
            decode(data, texts, tasks)
