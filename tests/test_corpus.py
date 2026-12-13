import json
from pathlib import Path
from typing import Any

CORPUS = Path(__file__).resolve().parents[1] / "benchmarks"


def read_rows(name: str) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (CORPUS / name).read_text(encoding="utf-8").splitlines()
    ]


def test_relevance_labels() -> None:
    rows = read_rows("memories.jsonl")
    memories = {row["id"]: row for row in rows}
    assert len(memories) == len(rows)
    projects: dict[str, set[str]] = {"dev": set(), "test": set()}
    seen: set[str] = set()
    for case in read_rows("queries.jsonl"):
        projects[case["split"]].add(case["project"])
        assert case["query"] not in seen
        seen.add(case["query"])
        expected: list[str] = case["expected"]
        assert type(expected) is list
        for key in expected:
            assert memories[key]["project"] == case["project"]
            assert memories[key]["status"] == "active"
    assert projects["dev"] and projects["test"]
    assert projects["dev"].isdisjoint(projects["test"])


def test_candidate_pools() -> None:
    memories = read_rows("memories.jsonl")
    queries = read_rows("queries.jsonl")
    assert len({row["text"] for row in memories}) == len(memories)
    for split, project in (("dev", "loja"), ("test", "portal")):
        pool = [r for r in memories if r["project"] == project]
        cases = [r for r in queries if r["split"] == split]
        assert len([m for m in pool if m["status"] == "active"]) > 50
        assert any(m["status"] == "invalidated" for m in pool)
        assert len(cases) == 24
        assert any(not q["expected"] for q in cases)
        assert all(q["project"] == project for q in cases)
