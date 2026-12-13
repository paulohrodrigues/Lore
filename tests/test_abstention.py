import pytest

from benchmarks.abstention import evaluate
from benchmarks.fts5 import ROOT, Case, Document
from benchmarks.ranking import Ranking


def test_thresholds_do_not_use_challenge_labels() -> None:
    negative = Ranking([], [], {}, {"a": 0.75, "b": 0.5})
    positive = Ranking(["b"], ["b"], {}, {"b": 1.0, "a": 0.0})
    tied = Ranking(["a"], [], {}, negative.dense)
    wrong = Ranking(["b"], [], {}, {"a": 1.0, "b": 0.875})
    fallback = Ranking([], ["a"], {}, negative.dense)
    result = evaluate([positive, negative], [tied, wrong, fallback])
    assert result["thresholds"] == {"score": 0.75, "margin": 0.25}
    assert result["counts"] == {
        "fts5": {"correct": 0, "wrong": 0, "false_positives": 1},
        "rrf": {"correct": 1, "wrong": 1, "false_positives": 1},
        "score": {"correct": 0, "wrong": 1, "false_positives": 1},
        "margin": {"correct": 0, "wrong": 0, "false_positives": 1},
    }
    with pytest.raises(ValueError):
        evaluate([positive], [negative])


def test_pairs_are_new_balanced_dev_cases() -> None:
    docs = [
        Document.model_validate_json(line)
        for line in (ROOT / "memories.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    eligible = {d.id for d in docs if d.project == "loja" and d.status == "active"}

    def cases(file: str) -> list[Case]:
        return [
            Case.model_validate_json(line)
            for line in (ROOT / file).read_text(encoding="utf-8").splitlines()
        ]

    pairs = cases("pairs.jsonl")
    assert len(pairs) == len({q.query for q in pairs}) == 24
    assert not {q.query for q in pairs}.intersection(
        q.query for q in cases("queries.jsonl")
    )
    assert all(q.split == "dev" and q.project == "loja" for q in pairs)
    for p, n in zip(pairs[::2], pairs[1::2], strict=True):
        assert len(p.expected) == 1 and p.expected[0] in eligible
        assert not n.expected
