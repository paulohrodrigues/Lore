import json

import pytest

from benchmarks.codes import CodeSearch, codes, evaluate, masked
from benchmarks.diversity import Diversifier
from benchmarks.fts5 import ROOT, Document


def test_preserve_code_boundaries() -> None:
    assert codes("PAY-024, pay-024. (JOB_042) job042 ref0007") == [
        "pay-024",
        "job_042",
        "job042",
        "ref0007",
    ]
    assert codes("2026-01-01 código CPF 100 %") == []
    assert masked("A ref0412 e o PAY-042").split() == ["A", "e", "o"]


def test_exact_keys_do_not_confuse_separators_or_prefixes() -> None:
    engine = CodeSearch(
        {"a": "JOB_042", "b": "JOB-042", "c": "JOB-0420", "d": "JOB-042 outra"}
    )
    assert engine.select("job-042", ["c", "a", "d"]) == ["d", "b"]
    assert engine.select("JOB-0042", ["d"]) == []
    assert engine.select("JOB-042, JOB_042", ["b", "d", "a"]) == ["b", "a", "d"]
    assert engine.select("procure JOB_042", ["c"]) == ["a", "c"]
    assert engine.select("Qual é a fila?", ["c", "d"]) == ["c", "d"]


def test_masking_only_changes_rarity() -> None:
    engine = CodeSearch(
        {
            "a": "fila pedidos run001",
            "b": "fila pedidos run001",
            "c": "fila pedidos run002",
        }
    )
    assert engine.engine.rarity["a"] < engine.engine.rarity["c"]
    assert engine.filtered.rarity["a"] == engine.filtered.rarity["c"]
    assert engine.engine.bigrams == engine.filtered.bigrams
    with pytest.raises(ValueError):
        Diversifier({"a": "x"}, rarity_texts={"b": "x"})


def test_index_only_uses_active_store() -> None:
    docs = [
        Document.model_validate(
            {"id": str(i), "text": "JOB-042", "project": p, "status": s}
        )
        for i, (p, s) in enumerate(
            [("loja", "active"), ("loja", "invalidated"), ("portal", "active")]
        )
    ]
    result = evaluate(docs, [["JOB-042"]], [["0"]])
    assert result["hits"][0]["exact"] == ["0"]
    with pytest.raises(ValueError):
        evaluate(docs, [["JOB-042"]], [["1"]])


def test_previous_rankings_preserved() -> None:
    old = json.loads((ROOT / "stress-results.json").read_text(encoding="utf-8"))["runs"]
    new = json.loads((ROOT / "code-results.json").read_text(encoding="utf-8"))["runs"]
    for key, trial in new.items():
        if key == "codes":
            continue
        for prev, row in zip(old[key]["hits"], trial["hits"], strict=True):
            assert row["specific"] == prev["specific"]
            assert row["masked"] == row["exact"]
