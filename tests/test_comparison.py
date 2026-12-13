import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from benchmarks.artifacts import MANIFEST, VARIANTS, inputs, verify, verify_variant
from benchmarks.fts5 import AS_OF, Document, materialize
from benchmarks.ranking import (
    Ranking,
    answerability_auc,
    blend,
    partial,
    rankings,
    rrf,
    summary,
)
from lore.index import database, rebuild, search


def test_model_variants_and_integrity(tmp_path: Path) -> None:
    for variant, (name, weights) in VARIANTS.items():
        files = inputs(variant)
        assert weights in files
        assert len(MANIFEST[name].revision) == 40
        assert all(len(bytes.fromhex(s)) == 32 for s in files.values())
        if weights.endswith(".safetensors"):
            assert not any(path.startswith("onnx/") for path in files)
    assert "onnx/model.onnx_data" in inputs("bge-fp32")
    path = tmp_path / "weights"
    path.write_bytes(b"synthetic")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert verify(path, digest) == 9
    path.write_bytes(b"changed")
    with pytest.raises(ValueError):
        verify(path, digest)


def test_partial_matches_only_current_project(tmp_path: Path) -> None:
    docs = [
        Document.model_validate(
            {
                "id": str(i),
                "text": "Pedido enviado.",
                "project": project,
                "status": status,
            }
        )
        for i, (project, status) in enumerate(
            [("loja", "active"), ("portal", "active"), ("loja", "expired")]
        )
    ]
    records, eligible = materialize(tmp_path, "loja", docs)
    rebuild(records)
    query = "Para onde foi o pedido?"
    assert not search(records, query, 50, now=AS_OF)
    with closing(sqlite3.connect(database(records))) as db:
        assert list(partial(db, query, eligible)) == ["0"]
        assert not partial(db, 'OR "!!!"', eligible)


def test_rank_fusion() -> None:
    assert rrf(["a", "b"], ["c", "b"])[0] == "b"
    assert rrf(["a", "b"], ["c", "b"]) == rrf(["c", "b"], ["a", "b"])
    assert blend({"a": 1}, {"b": 0.93, "a": 0.91, "c": 0.1})[0] == "a"
    assert blend({}, {"b": 0.1, "a": 0.1}) == ["a", "b"]


def test_calibration_excludes_own_negative() -> None:
    rows = [
        Ranking(["a"], ["a"], {"a": 1}, {"b": 0.6, "a": 0.4}),
        Ranking(["c"], [], {}, {"c": 0.9}),
        Ranking([], [], {}, {"d": 0.8}),
        Ranking([], [], {}, {"e": 0.7}),
    ]
    assert rankings(rows, 0)["selective"] == ["a"]
    assert rankings(rows, 1)["selective"] == ["c"]
    assert rankings(rows, 2)["selective"] == ["d"]
    assert rankings(rows, 3)["selective"] == []
    result = summary(rows)
    assert result["dense"]["wrong_first"] == 1
    assert result["selective"]["top1"] == 2
    assert result["selective"]["false_positives"] == 1
    with pytest.raises(ValueError):
        summary(rows[:3])


def test_unverified_prompt(tmp_path: Path) -> None:
    (tmp_path / "e5").mkdir()
    (tmp_path / "e5/config_sentence_transformers.json").write_text("{}")
    with pytest.raises(ValueError, match="inesperado"):
        verify_variant(tmp_path, "e5-st")


def test_auc_ties() -> None:
    rows = [
        Ranking(["a"], [], {}, {"a": 0.8}),
        Ranking([], [], {}, {"b": 0.8}),
        Ranking([], [], {}, {"c": 0.7}),
    ]
    assert answerability_auc(rows) == 0.75
