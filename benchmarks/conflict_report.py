"""Replay C16 source selection and the single-passage conflict intervention."""

import json
from collections import Counter
from pathlib import Path

from benchmarks.conflict_search import RESULTS, controlled, pools
from benchmarks.conflict_tasks import baseline, fixture, scoped
from benchmarks.quality_judge import selected
from benchmarks.scope_search import key
from benchmarks.version_report import Reply


def coverage(items: dict[str, list[str]]) -> Counter[str]:
    result = Counter[str]()
    for case in fixture()[1]:
        seen = set(items[case.question])
        if case.required:
            result["covered"] += set(case.required) <= seen
        else:
            result[str(len(seen.intersection(case.conflict)))] += 1
    return result


def decisions(
    path: Path, items: dict[str, list[str]], *, guard: bool
) -> tuple[dict[str, set[str]], int]:
    rows: dict[str, Reply] = json.loads(path.read_text())
    if rows.keys() != items.keys():
        raise ValueError("Unexpected questions")
    output: dict[str, set[str]] = {}
    for q, r in rows.items():
        msg = (scoped if guard else baseline)(q, items[q])
        if (
            r["model"] != "gpt-6.3-astra"
            or type(r["tokens"]) is not int
            or r["tokens"] <= 0
            or key(msg) != r["prompt_hash"]
        ):
            raise ValueError("Invalid model record")
        output[q] = set(selected(items[q], r["answer"]))
    return output, sum(r["tokens"] for r in rows.values())


def measure(chosen: dict[str, set[str]]) -> Counter[str]:
    result = Counter[str]()
    for c in fixture()[1]:
        if c.question not in chosen:
            continue
        got = chosen[c.question]
        result["selected"] += len(got)
        if c.required:
            result["complete"] += set(c.required) <= got
            result["exact_positive"] += set(c.required) == got
        else:
            result["abstained"] += not got
            result["one_side"] += len(got.intersection(c.conflict)) == 1
            result["both_sides"] += set(c.conflict) <= got
    return result


def report() -> None:
    lists = pools(RESULTS / "dense.json")
    for name, items in lists.items():
        print(name, coverage(items))
    lists["scoped"] = lists["expanded"]
    lists["combined"] = lists["diverse"]
    lists["single"] = controlled(lists["baseline"], False)
    lists["both"] = controlled(lists["baseline"], True)
    lists["guarded"] = lists["single"]
    for name, items in lists.items():
        if name == "wide":
            continue
        chosen, tokens = decisions(
            RESULTS / f"{name}.json",
            items,
            guard=name in ("scoped", "guarded", "combined"),
        )
        print(name, measure(chosen), tokens)


if __name__ == "__main__":
    report()
