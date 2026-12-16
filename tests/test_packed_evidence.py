import pytest

from benchmarks.packed_evidence import BUDGET, Packer, policies, rerank
from lore.storage import Conflict


def test_delivery_counts_only_whole_passages():
    texts = {"first": "é" * 300, "second": "another rule"}
    packer = Packer("sample", texts)
    complete, delivered, size = packer.deliver(list(texts), budget=400)
    assert complete == [] and delivered == 1 and size <= 400
    complete, delivered, size = packer.deliver(list(texts))
    assert complete == list(texts) and delivered == 2 and size <= BUDGET
    with pytest.raises(ValueError, match="Repeated"):
        packer.deliver(["first", "first"])
    with pytest.raises(KeyError):
        packer.deliver(["other"])
    texts["first"] = "changed"
    with pytest.raises(Conflict):
        packer.deliver(["first"])


def test_limits_and_stability():
    texts = {str(i): f"Profile {i} rule" for i in range(128)}
    packer = Packer("sample", texts)
    for _, ids in policies("Which profile?", list(texts), texts):
        assert len(set(ids)) == len(ids) == 32
        complete, n, size = packer.deliver(ids)
        assert complete == ids[: len(complete)]
        assert 0 < len(complete) <= n <= 10
        assert size <= 1750
    assert rerank("P-1", ["c", "b", "a"], {"a": "P-1", "b": "P-10", "c": "P-2"}) == [
        "a",
        "c",
        "b",
    ]
