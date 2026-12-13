import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from benchmarks.fts5 import Document, materialize
from lore.records import Records
from lore.snapshot import snapshot
from lore.storage import Conflict
from lore.vectors import Provider, cache_path

pytest.importorskip("faiss")
MODEL = Provider("test", 2, lambda texts: [[len(text), 1] for text in texts])


def fixture(root: Path) -> Records:
    return materialize(
        root,
        "loja",
        [Document(project="loja", id="a", status="active", text="Texto inicial")],
    )[0]


@pytest.mark.parametrize("after", [False, True])
def test_interrupt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, after: bool
) -> None:
    records = fixture(tmp_path)
    with snapshot(records, MODEL) as initial:
        first = initial.generation
    source = next(records.files())
    source.write_bytes(source.read_bytes().replace(b"inicial", b"novo"))
    replace = os.replace

    def interrupt(src: Path, dst: Path) -> None:
        if Path(dst).name != "current":
            replace(src, dst)
            return
        if after:
            replace(src, dst)
        raise InterruptedError

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", interrupt)
        with pytest.raises(InterruptedError), snapshot(records, MODEL):
            pytest.fail()
    pointer = initial.database.parent.parent / "current"
    observed = pointer.read_text().split()[0]
    assert (observed != first) == after
    with snapshot(records, MODEL) as restored:
        assert restored.generation != first
        assert (restored.generation == observed) == after
        assert restored.index.ntotal == 1
        assert not initial.database.exists()


@pytest.mark.parametrize(
    "damage", ["index.sqlite", "vectors.f32", "manifest.json", "current"]
)
def test_repair(tmp_path: Path, damage: str) -> None:
    records = fixture(tmp_path)
    with snapshot(records, MODEL) as initial:
        folder = initial.database.parent
    with snapshot(records, MODEL) as second:
        assert second.generation == initial.generation
    ((folder.parent if damage == "current" else folder) / damage).write_bytes(
        b"corrupt"
    )
    cache_path(records, MODEL).write_bytes(b"broken")
    with snapshot(records, MODEL) as repaired:
        assert repaired.generation != initial.generation
        assert repaired.index.ntotal == 1
    with pytest.raises(Conflict), snapshot(records, MODEL):
        next(records.files()).unlink()
    with snapshot(records, MODEL) as empty:
        assert empty.index.ntotal == 0


def test_delete_while_rebuilding(tmp_path: Path) -> None:
    records = fixture(tmp_path)

    def remove(texts: list[str]) -> list[list[int]]:
        next(records.files()).unlink()
        return [[1, 0] for _ in texts]

    with pytest.raises(Conflict), snapshot(records, Provider("test", 2, remove)):
        pytest.fail()
    with snapshot(records, MODEL) as current:
        assert current.index.ntotal == 0


def test_moved_snapshot(tmp_path: Path) -> None:
    records = fixture(tmp_path)
    with snapshot(records, MODEL) as initial:
        root = initial.database.parent.parent
    other = Provider("other", 2, lambda texts: [[0, 1] for _ in texts])
    root.rename(root.parent / cache_path(records, other).stem)
    with snapshot(records, other) as current:
        assert current.generation != initial.generation
        assert current.index.reconstruct(0).tolist() == [0, 1]


def test_sqlite_wal(tmp_path: Path) -> None:
    records = fixture(tmp_path)
    with snapshot(records, MODEL) as initial:
        copy = tmp_path / "copy.sqlite"
        shutil.copyfile(initial.database, copy)
        with closing(sqlite3.connect(copy)) as db:
            assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
            db.execute("UPDATE files SET status='invalidated'")
            db.commit()
            shutil.copyfile(str(copy) + "-wal", str(initial.database) + "-wal")
        with closing(initial.connect()) as reader:
            assert reader.execute("SELECT status FROM files").fetchone() == ("active",)
    with snapshot(records, MODEL) as restored:
        assert restored.generation != initial.generation
        assert not initial.database.parent.exists()
        with closing(restored.connect()) as reader:
            assert reader.execute("SELECT status FROM files").fetchone() == ("active",)
