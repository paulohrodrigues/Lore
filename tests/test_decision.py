import pytest
from pydantic import ValidationError

from benchmarks.decision import Decision, Trial, generate
from benchmarks.decision_metrics import compare, report
from benchmarks.fts5 import Case
from benchmarks.natural import corpus


def test_strict_request() -> None:
    for invalid in ("yes", "false", 1, None):
        with pytest.raises(ValidationError):
            Decision.model_validate(
                {"search": invalid, "terms": "terms", "answer": "answer"}
            )


def test_count_missed_search_and_negatives() -> None:
    cases = [
        Case(split="dev", project="loja", query="?", expected=ids)
        for ids in [["d"], ["a", "d"], [], ["b"]]
    ]
    trials = [
        Trial(
            question=i,
            model="example",
            decision=Decision(search=search, answer="answer", terms="query"),
        )
        for i, search in enumerate([False, True, True, False], 1)
    ]
    first = [list("abc")] * 4
    second = [list("abcd")] * 4
    result = compare(cases, trials, first, second)
    assert result["never"]["complete"] == 1
    assert result["selective"] == {
        "complete": 2,
        "found": 3,
        "calls": 6,
        "negative_searches": 1,
        "searches": 2,
        "lost_complete": 1,
        "gained_complete": 1,
    }
    assert result["always"]["complete"] == 3
    with pytest.raises(ValueError):
        compare(cases, trials, first, [list("abca")] * 4)


def test_fresh_questions_and_replay() -> None:
    cases, pool = corpus(decision=True)
    old, _ = corpus()
    assert len(cases) == 10
    assert not {c.query for c in cases}.intersection(c.query for c in old)
    assert len(pool) == 2111
    assert sum(not c.expected for c in cases) == 4
    for item in generate("first"):
        assert "expected" not in item.prompt and "noise-" not in item.prompt
        assert len(item.ids) == 3
    scores = report()
    assert scores["never"]["calls"] == 10
    assert scores["always"]["calls"] == 20
    assert (
        scores["never"]["complete"]
        <= scores["selective"]["complete"]
        <= scores["always"]["complete"]
    )
