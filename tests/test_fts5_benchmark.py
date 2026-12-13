import math
from pathlib import Path

import pytest

from benchmarks.fts5 import evaluate, metrics


def test_binary_ranking_with_multiple_labels_and_misses() -> None:
    result = metrics(
        [
            (["a", "b"], ["x", "b", "a"]),
            (["c"], []),
            ([], ["x"]),
            ([], []),
        ]
    )
    assert result["recall@50"] == 0.5
    assert result["mrr@50"] == 0.25
    expected = (1 / math.log2(3) + 0.5) / (1 + 1 / math.log2(3)) / 2
    assert result["ndcg@10"] == pytest.approx(expected)
    assert result["false_positive_rate"] == 0.5


def test_cutoffs_and_duplicates() -> None:
    ranked = [str(i) for i in range(1, 52)]
    result = metrics([(["11", "50", "51"], ranked), ([], [])])
    assert result["recall@50"] == pytest.approx(2 / 3)
    assert result["mrr@50"] == pytest.approx(1 / 11)
    assert result["ndcg@10"] == 0
    with pytest.raises(ValueError):
        metrics([(["one"], ["one", "one"]), ([], [])])


def test_dev_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = tmp_path / "data"
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    result = evaluate()
    assert result["split"] == "dev"
    assert result["eligible"] == 63
    assert result["memories"] == 66
    assert len(result["queries"]) == 24
    assert result["metrics"]["answerable"] == 18
    assert result["metrics"]["unanswerable"] == 6
    assert result["queries"][0]["ranked"] == ["a3"]
    assert all(r["query"] != "AUTH-404" for r in result["queries"])
    assert not data.exists()
