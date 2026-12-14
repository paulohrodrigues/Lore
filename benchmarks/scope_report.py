"""Replay C15 rankings and Codex decisions without querying a model."""

import json
from collections import Counter
from pathlib import Path

from benchmarks.quality_judge import selected
from benchmarks.scope_search import inputs, key, rankings
from benchmarks.scope_tasks import baseline, generate, prompt
from benchmarks.version_report import Reply
from benchmarks.version_search import fuse, prioritize_numbers, validated
from benchmarks.version_tasks import TASKS

RESULTS = Path(__file__).with_name("scope-results")


def conflicts() -> dict[str, set[str]]:
    return {c.question: set(c.competing) for c in generate()[1] if c.competing}


def score(choices: dict[str, set[str]]) -> Counter[str]:
    _, cases = generate()
    if set(choices) != {c.question for c in cases}:
        raise ValueError("Unexpected requests")
    counts = Counter[str]()
    for c in cases:
        expected = set(c.required)
        actual = choices[c.question]
        counts["hits"] += len(expected & actual)
        counts["returned"] += len(actual)
        if expected and expected <= actual:
            counts["partial" if c.group == "partial" else "complete"] += 1
        if expected == actual:
            counts["exact_" + c.group] += 1
            counts["exact"] += 1
            if not expected:
                counts["abstentions"] += 1
    return counts


def verify(
    path: Path, items: dict[str, list[str]], *, scoped: bool
) -> tuple[Counter[str], int]:
    replies: dict[str, Reply] = json.loads(path.read_text())
    if replies.keys() != items.keys():
        raise ValueError("Incomplete responses")
    choices: dict[str, set[str]] = {}
    for q, r in replies.items():
        message = (prompt if scoped else baseline)(q, items[q])
        if (
            r["model"] != "gpt-6.3-astra"
            or type(r["tokens"]) is not int
            or r["tokens"] <= 0
            or key(message) != r["prompt_hash"]
        ):
            raise ValueError("Invalid model record")
        choices[q] = set(selected(items[q], r["answer"]))
    return score(choices), sum(r["tokens"] for r in replies.values())


def report() -> None:
    texts, _, _ = inputs()
    rows = rankings(RESULTS / "dense.json")
    rows["numeric"] = {
        q: prioritize_numbers(q, keys, texts) for q, keys in rows["fusion"].items()
    }
    # Post-hoc sensitivity analysis on both spent projects.
    previous = validated(RESULTS.parent / "version-results" / "stress.json", True)
    for k in (1, 5, 10, 60):
        rows[f"k={k}"] = {
            q: fuse(rows["bm25"][q], dense, constant=k)
            for q, dense in rows["gemma"].items()
        }
        prior = {
            q: fuse(previous["bm25"][q], dense, constant=k)
            for q, dense in previous["gemma"].items()
        }
        print(
            "C14",
            k,
            [
                sum(set(map(str, gold)) <= set(prior[q][:n]) for q, gold in TASKS[:20])
                for n in (5, 10, 32)
            ],
        )
    for name, lists in rows.items():
        for n in (5, 10, 32):
            choices = {q: {texts[k] for k in keys[:n]} for q, keys in lists.items()}
            counts = score(choices)
            both = sum(pair <= choices[q] for q, pair in conflicts().items())
            print(name, n, counts["complete"], counts["partial"], counts["hits"], both)
    items = {q: [texts[k] for k in keys] for q, keys in rows["fusion"].items()}
    for policy in ("baseline", "scoped"):
        print(
            policy, verify(RESULTS / f"{policy}.json", items, scoped=policy == "scoped")
        )


if __name__ == "__main__":
    report()
