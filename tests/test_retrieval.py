from benchmarks.freeze import replay
from lore.retrieval import CONTEXT, TOKEN_BUDGET, fuse


def test_policy() -> None:
    assert fuse([], ["x"], 0.51999) == []
    assert fuse(["y"], ["x"], float("nan")) == ["y"]
    assert fuse(["y"], ["x"], 0.51) == ["y"]
    assert fuse(["y", "z"], ["x", "x", "z"], 0.52) == ["z", "x", "y"]
    assert fuse([], [str(i) for i in range(51)], 1) == [str(i) for i in range(50)]
    assert (CONTEXT, TOKEN_BUDGET) == (10, 2000)


def test_frozen_corpus() -> None:
    assert replay() == {
        "dev": {"correct": 15, "missed": 0, "false_positive": 2, "abstained": 4},
        "pairs": {"correct": 12, "missed": 0, "false_positive": 11, "abstained": 1},
    }
