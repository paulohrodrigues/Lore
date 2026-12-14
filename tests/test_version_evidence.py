import hashlib

import pytest

from benchmarks.version_report import Reply, local, measure, verify_reply
from benchmarks.version_tasks import NOTES, TASKS, pool, prompt


def test_fixture_and_metrics():
    expected = {q: set(ids) for q, ids in TASKS}
    assert len(set(NOTES)) == len(expected) == 32
    assert all(set(pool(q)) == set(NOTES) for q in expected)
    assert measure(expected) == {
        "complete": 20,
        "exact_full": 20,
        "exact_partial": 4,
        "abstained": 8,
        "hits": 32,
        "returned": 32,
        "exact_total": 32,
    }
    expected[TASKS[0][0]].add(0)
    expected[TASKS[8][0]].remove(1)
    expected[TASKS[20][0]].clear()
    expected[TASKS[24][0]].add(2)
    assert measure(expected) == {
        "complete": 19,
        "exact_full": 18,
        "exact_partial": 3,
        "abstained": 7,
        "hits": 30,
        "returned": 32,
        "exact_total": 28,
    }
    expected.pop(TASKS[-1][0])
    with pytest.raises(ValueError):
        measure(expected)


def test_local_pool():
    ranked = [(note, 0.5 if i == 0 else 0.49) for i, note in enumerate(NOTES)]
    assert local(ranked) == {0}
    with pytest.raises(ValueError):
        local(ranked[:-1] + ranked[:1])
    with pytest.raises(ValueError):
        local([(NOTES[0], float("nan"))] + ranked[1:])


def test_bound_prompt():
    q = TASKS[0][0]
    reply: Reply = {
        "model": "gpt-6.3-astra",
        "tokens": 123,
        "answer": "[0]",
        "prompt_hash": hashlib.sha256(prompt(q).encode()).hexdigest(),
    }
    assert verify_reply(q, reply) == {NOTES.index(pool(q)[0])}
    with pytest.raises(ValueError):
        verify_reply(TASKS[1][0], reply)
    for answer in ("[true]", "[-1]", "[32]", "[1,1]"):
        reply["answer"] = answer
        with pytest.raises(ValueError):
            verify_reply(q, reply)


def test_stress_ranking():
    from benchmarks.version_search import fuse, prioritize_numbers, variants

    assert len(set(variants().values()) - set(NOTES)) == 512
    assert fuse(["a", "b"], ["c", "b"]) == ["b", "a", "c"]
    texts = {"a": "SDK 2.14", "b": "SDK 2.4", "c": "SDK 2.40"}
    assert prioritize_numbers("SDK 2.4", list(texts), texts) == ["b", "a", "c"]
    assert prioritize_numbers("SDK", list(texts), texts) == list(texts)


def test_prompt_order_and_foreign_source():
    q = TASKS[0][0]
    candidates = {3: NOTES[3], 99: "Parcel API v20"}
    reply: Reply = {
        "answer": "[1]",
        "tokens": 1,
        "model": "gpt-6.3-astra",
        "prompt_hash": hashlib.sha256(
            prompt(q, list(candidates.values())).encode()
        ).hexdigest(),
    }
    assert verify_reply(q, reply, candidates) == {99}
    with pytest.raises(ValueError):
        verify_reply(q, reply, dict(reversed(candidates.items())))


def test_recorded_selections():
    import json
    from pathlib import Path

    from benchmarks.version_report import report_search

    folder = Path(__file__).resolve().parents[1] / "benchmarks" / "version-results"
    report_search(folder)
    replies: dict[str, Reply] = json.loads((folder / "codex.json").read_text())
    assert (
        measure({q: verify_reply(q, r) for q, r in replies.items()})["exact_total"]
        == 32
    )
    scores: dict[str, list[tuple[str, float]]] = json.loads(
        (folder / "local.json").read_text()
    )
    measure({q: local(ranking) for q, ranking in scores.items()})
