"""Replay C18 and keep ambiguous pair visibility separate from positive coverage."""

import json
from collections import Counter
from typing import TypedDict

from benchmarks.clarification import mmr
from benchmarks.exception_trial import RESULTS, Task, fixture
from benchmarks.scope_search import key
from benchmarks.version_search import fuse, lexical, shared_delivery


class Snapshot(TypedDict):
    fixture: str
    rows: list[list[int]]


def decode(data: Snapshot, texts: dict[str, str], tasks: list[Task]) -> list[list[str]]:
    keys = sorted(texts)
    if data["fixture"] != key(json.dumps([keys, tasks])) or len(data["rows"]) != len(
        tasks
    ):
        raise ValueError("Fixture mismatch")
    result: list[list[str]] = []
    for row in data["rows"]:
        if (
            len(row) != 128
            or len(set(row)) != 128
            or any(type(i) is not int or not 0 <= i < len(keys) for i in row)
        ):
            raise ValueError("Invalid dense list")
        result.append([keys[i] for i in row])
    return result


def measure(tasks: list[Task], rows: list[list[str]], depth: int) -> Counter[str]:
    counts = Counter[str]()
    for t, row in zip(tasks, rows, strict=True):
        hits = set(t.targets).intersection(row[:depth])
        counts[t.kind] += len(hits) == len(t.targets)
        if t.kind != "ambiguous":
            counts["complete"] += len(hits) == len(t.targets)
            counts["sources"] += len(hits)
        else:
            counts["one_side"] += len(hits) == 1
    return counts


def report() -> None:
    texts, tasks = fixture()
    texts.update({key(t): t for t in shared_delivery().values()})
    rows = decode(json.loads(RESULTS.read_text()), texts, tasks)
    bm = lexical(texts, [t.question for t in tasks], depth=128)
    base = [
        fuse(bm[t.question], row, depth=128) for t, row in zip(tasks, rows, strict=True)
    ]
    for depth in (10, 32, 50, 128):
        print("fusion", depth, measure(tasks, base, depth))
    for w in (0.25, 0.5, 0.75):
        reranked = [mmr(r, texts, weight=w) for r in base]
        for depth in (10, 32):
            print(w, depth, measure(tasks, reranked, depth))


if __name__ == "__main__":
    report()
