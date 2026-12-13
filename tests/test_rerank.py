import pytest

from benchmarks.fts5 import Case
from benchmarks.ranking import Ranking
from benchmarks.rerank import Scorer, experiment

DOCS = {k: k.upper() for k in "abcdef"}


def example(query: str, expected: list[str]) -> Case:
    return Case(split="dev", project="loja", query=query, expected=expected)


def test_rerank_top_five_calibration_and_abstention() -> None:
    cases = [
        example("cal", []),
        example("answer", ["b"]),
        example("tie", []),
        example("hard", []),
    ]
    rows = [
        Ranking(
            c.expected,
            [],
            {},
            {
                "a": 0.5 if i == 0 else 0.75,
                "b": 0.4,
                "c": 0.3,
                "d": 0.2,
                "e": 0.1,
                "f": 0.0,
            },
        )
        for i, c in enumerate(cases)
    ]

    def score(query: str, texts: list[str]) -> list[float]:
        assert texts == list("ABCDE")
        return [1, {"cal": 0, "answer": 2, "tie": 1, "hard": 3}[query], 0, 0, 0]

    report = experiment(cases, rows, 1, DOCS, score)
    assert report["logit_limit"] == 1
    assert report["cosine_limit"] == 0.5
    assert report["evaluation_counts"]["rrf"] == {
        "correct": 0,
        "wrong": 1,
        "false_positives": 2,
    }
    assert report["evaluation_counts"]["both"] == {
        "correct": 1,
        "wrong": 0,
        "false_positives": 1,
    }
    assert report["observations"][2]["predictions"]["rerank"] == "a"
    assert report["observations"][2]["predictions"]["filtered"] is None


def test_fallback_and_invalid_scores() -> None:
    cases = [example("cal", []), example("answer", ["a"])]
    rows = [Ranking(c.expected, ["a"], {}, {"a": 0.5}) for c in cases]
    assert (
        experiment(cases, rows, 1, DOCS, lambda q, docs: [1.0])["evaluation_counts"][
            "filtered"
        ]["correct"]
        == 1
    )

    def fixed(invalid: list[float]) -> Scorer:
        return lambda q, docs: invalid

    for invalid in ([], [float("nan")]):
        with pytest.raises(ValueError, match="logits"):
            experiment(cases, rows, 1, DOCS, fixed(invalid))
    cases[0].split = "test"
    with pytest.raises(ValueError, match="case"):
        experiment(cases, rows, 1, DOCS, lambda q, docs: [1.0])


def test_cascade_only_rescues_abstentions() -> None:
    cases = [
        example("cal", []),
        example("skip", ["a"]),
        example("rescue", ["b"]),
        example("reject", []),
    ]
    rows = [
        Ranking(c.expected, [], {}, {"a": 0.9 if c.query == "skip" else 0.5, "b": 0.3})
        for c in cases
    ]
    report = experiment(
        cases,
        rows,
        1,
        DOCS,
        lambda q, docs: [0.0, 2.0 if q in {"skip", "rescue"} else 1.0],
    )
    assert report["cascade_calls"] == 2
    assert report["evaluation_counts"]["cascade"] == {
        "correct": 2,
        "wrong": 0,
        "false_positives": 0,
    }
