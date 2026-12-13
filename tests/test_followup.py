import json

import pytest

from benchmarks.followup import QUESTIONS, complement, replay, rewrite_prompts
from benchmarks.fts5 import ROOT


def test_complement_keeps_order_and_budget() -> None:
    assert complement(["a", "b", "c"], list("bcdeafghijk")) == list("abcdefghij")
    assert complement(["a"], []) == ["a"]


def test_rewrites_only_receive_initial_context() -> None:
    requests = rewrite_prompts()
    assert tuple(requests) == QUESTIONS
    for prompt in requests.values():
        assert "[3]" in prompt and "[4]" not in prompt
        assert "expected" not in prompt and "noise-" not in prompt
    assert "PostgreSQL" not in requests[1]
    assert "RabbitMQ" not in requests[2]
    with pytest.raises(ValueError):
        replay("test")


def test_saved_retrieval_matches_active_pool() -> None:
    from benchmarks.natural import corpus

    cases, docs = corpus()
    allowed = {d.id for d in docs}
    initial = json.loads((ROOT / "natural-cpu.json").read_text(encoding="utf-8"))[
        "hits"
    ]
    rows = [
        json.loads(line)
        for line in (ROOT / "followup-results.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    for mode in ("original", "rewrite_bm25", "mixed"):
        subset = [r for r in rows if r["mode"] == mode]
        assert tuple(r["question"] for r in subset) == QUESTIONS
        for row in subset:
            i = int(row["question"]) - 1
            ids = row["ids"]
            assert ids[:3] == initial[i][:3]
            assert len(ids) == len(set(ids)) == 10
            assert set(ids) <= allowed
            assert cases[i].split == "dev"
            assert row["answer"] and row["model"]
