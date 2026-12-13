from pathlib import Path

import pytest

from benchmarks.diagnose import diagnose, rank
from lore.vectors import Provider


def test_ranks() -> None:
    assert rank(["first", "second"], "second") == 2
    assert rank(["first", "second"], "missing") is None


def test_trace_dev_only(tmp_path: Path) -> None:
    pytest.importorskip("faiss")
    provider = Provider("constant", 2, lambda texts: [[1, 0] for _ in texts])
    rows = diagnose(tmp_path, 63, provider)
    assert len(rows) == 24
    assert sum(row["expected"] is None for row in rows) == 6
    assert all(row["peak"] == 1 and row["accepted"] for row in rows)
    assert all(row["dense_duplicates"] == 0 for row in rows)
    assert rows[0]["lexical"] == 1
    assert rows[0]["stage"] == "delivered"
    assert {r["stage"] for r in rows} >= {"false positive", "delivered"}
    assert all("query" not in row and "text" not in row for row in rows)
