from pathlib import Path

import pytest

from benchmarks.fts5 import Case
from benchmarks.scale import sample
from benchmarks.windows import collapse, evaluate, rrf, scoped
from lore.retrieval import fuse
from lore.vectors import Provider


def test_variants() -> None:
    texts = {
        "a": "Blue Hill: use TLS",
        "b": "Blue Hill: use TLS",
        "c": "Blue Hilltop",
        "d": "COM-1202 change",
    }
    assert collapse(["b", "a", "c"], texts) == ["b", "c"]
    assert scoped("Blue Hill: what protocol?", texts, list(texts)) == ["a", "b"]
    assert scoped("COM-120", texts, list(texts)) == []
    assert scoped("COM-1202", texts, list(texts)) == ["d"]
    assert scoped("standard query", texts, list(texts)) == list(texts)
    first = list(map(str, range(100)))
    second = first[50:] + first[:50]
    assert rrf([first, second], 50) == fuse(first, second, 0.88)
    assert len(rrf([first, second], 100)) == 50


def test_window_protocol(tmp_path: Path) -> None:
    pytest.importorskip("faiss")
    model = Provider("constant", 2, lambda texts: [[1, 0] for _ in texts])
    first = Case(query="PAY-042", project="loja", split="dev", expected=["a3"])
    missing = Case(query="PAY-99999", project="loja", split="dev", expected=[])
    data = evaluate(model, tmp_path, sample(63), [first, missing])
    assert data["rrf-50"]["complete"] == 1
    assert data["rrf-50"]["false_positive_cases"] == [2]
    assert data["scope"]["false_positive_cases"] == []
    with pytest.raises(ValueError):
        evaluate(
            model, tmp_path, sample(63), [first.model_copy(update={"split": "test"})]
        )


def test_keep_similar_but_distinct_evidence() -> None:
    notes = {"a": "PAY-140 enabled", "b": "PAY-140 disabled", "c": "PAY-141 enabled"}
    assert collapse(list(notes), notes) == list(notes)
    assert scoped("PAY-140", notes, list(notes)) == ["a", "b"]
