import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from lore.records import Records
from lore.vectors import Provider, build_vectors, cache_path

pytest.importorskip("faiss")


def test_cache(tmp_path: Path) -> None:
    def encode(texts: list[str]) -> list[list[int]]:
        return [[3, 4] if text == "a" else [0, 1] for text in texts]

    records = Records("loja", tmp_path / "private", tmp_path / "shared")
    provider = Provider("A", 2, encode)
    first = build_vectors(records, provider, ["a", "b", "a"])
    assert first.computed == 2
    assert first.index.ntotal == 3
    assert first.index.reconstruct(0).tolist() == pytest.approx([0.6, 0.8])
    assert build_vectors(records, provider, ["a", "b", "a"]).computed == 0
    assert build_vectors(records, provider, ["a", "c", "a"]).computed == 1
    assert build_vectors(records, Provider("B", 2, encode), ["a", "c"]).computed == 2
    assert build_vectors(records, provider, ["c", "a"]).computed == 0
    other = Records("portal", records.private, records.shared)
    assert build_vectors(other, provider, ["a"]).computed == 1
    with closing(sqlite3.connect(cache_path(records, provider))) as db, db:
        db.execute("UPDATE jobs SET vector=x'00'")
    assert build_vectors(records, provider, ["a", "c"]).computed == 2
    assert build_vectors(records, provider, []).index.ntotal == 0


def test_resume(tmp_path: Path) -> None:
    records = Records("loja", tmp_path / "private", tmp_path / "shared")
    calls: list[int] = []

    def encode(texts: list[str]) -> list[list[int]]:
        calls.append(len(texts))
        return [[0 if len(calls) == 2 else 1] for _ in texts]

    provider = Provider("A", 1, encode)
    texts = [str(i) for i in range(10)]
    with pytest.raises(ValueError):
        build_vectors(records, provider, texts)
    assert build_vectors(records, provider, texts).computed == 2
    assert calls == [8, 2, 2]


def test_swapped_models(tmp_path: Path) -> None:
    records = Records("loja", tmp_path / "private", tmp_path / "shared")
    a = Provider("A", 2, lambda texts: [[1, 0] for _ in texts])
    b = Provider("B", 2, lambda texts: [[0, 1] for _ in texts])
    for provider in (a, b):
        build_vectors(records, provider, ["first"])
    shutil.copyfile(cache_path(records, a), cache_path(records, b))
    result = build_vectors(records, b, ["first"])
    assert result.computed == 1
    assert result.index.reconstruct(0).tolist() == [0, 1]
