import pytest

from benchmarks.clarification import ARMS, evidence, mmr, prompt, visibility
from benchmarks.clarification_report import Judgment, check, replay
from benchmarks.scope_search import key
from benchmarks.version_report import Reply


def test_controlled_questions():
    questions = set(evidence("empty"))
    assert len(questions) == 12
    assert all(set(evidence(arm)) == questions for arm in ARMS)
    for q in questions:
        pair = evidence("both")[q]
        assert evidence("empty")[q] == []
        assert evidence("single")[q] == pair[:1]
        assert evidence("reverse")[q] == pair[::-1]
        for arm in ("both", "single"):
            assert evidence("guided_" + arm)[q] == evidence(arm)[q]
            assert (
                prompt("guided_" + arm, q).splitlines()[-1]
                == prompt(arm, q).splitlines()[-1]
            )


def test_diversification():
    texts = {"a": "same note", "b": "same note", "c": "different"}
    assert mmr(list(texts), texts) == ["a", "c", "b"]
    assert mmr(list(texts), texts, weight=1) == list(texts)
    assert mmr([], texts) == []
    with pytest.raises(ValueError):
        mmr(["a", "a"], texts)
    scores = visibility()
    assert scores["mixed"]["covered"] == 20
    assert scores["absent"]["2"] == 9
    assert scores["mmr-0.5"] == {"2": 12, "covered": 24}


def test_judgment_binding():
    q = next(iter(evidence("both")))
    row: Reply = {
        "model": "gpt-6.3-astra",
        "prompt_hash": key(prompt("both", q)),
        "tokens": 12,
        "answer": "Mobile [1] or web [2]?",
    }
    grade: Judgment = {
        "supported": [1, 2],
        "asks": True,
        "citations": True,
        "unsupported": False,
    }
    assert check("both", q, row, grade)["complete_and_asks"] == 1
    with pytest.raises(ValueError):
        check("reverse", q, row, grade)
    row["answer"] = "Mobile [1] or web [3]?"
    with pytest.raises(ValueError):
        check("both", q, row, grade)
    grade["supported"] = [1, 1]
    with pytest.raises(ValueError):
        check("both", q, row, grade)


def test_recordings():
    assert set(replay()) == set(ARMS)
