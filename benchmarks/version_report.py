"""Replay C14 without loading model weights or contacting a service."""

import hashlib
import json
from pathlib import Path
from typing import TypedDict

from benchmarks.quality_judge import selected
from benchmarks.version_search import (
    corpus,
    neutral_ties,
    prioritize_numbers,
    validated,
    variants,
)
from benchmarks.version_tasks import NOTES, TASKS, pool, prompt


class Reply(TypedDict):
    model: str
    tokens: int
    prompt_hash: str
    answer: str


def verify_reply(
    question: str, reply: Reply, candidates: dict[int, str] | None = None
) -> set[int]:
    if candidates is None:
        candidates = {NOTES.index(text): text for text in pool(question)}
    passages = list(candidates.values())
    if (
        reply["model"] != "gpt-6.3-astra"
        or type(reply["tokens"]) is not int
        or reply["tokens"] <= 0
        or reply["prompt_hash"]
        != hashlib.sha256(prompt(question, passages).encode()).hexdigest()
    ):
        raise ValueError("Unexpected Codex record")
    indices = {text: i for i, text in candidates.items()}
    if len(indices) != len(candidates):
        raise ValueError("Duplicate passages")
    return {indices[text] for text in selected(passages, reply["answer"])}


def local(ranking: list[tuple[str, float]]) -> set[int]:
    if sorted(text for text, _ in ranking) != sorted(NOTES):
        raise ValueError("Unexpected candidate pool")
    if any(
        type(score) not in (int, float) or not 0 <= score <= 1 for _, score in ranking
    ):
        raise ValueError("Invalid relevance score")
    return {NOTES.index(text) for text, score in ranking if score >= 0.5}


def measure(choices: dict[str, set[int]]) -> dict[str, int]:
    if choices.keys() != {question for question, _ in TASKS}:
        raise ValueError("Unexpected questions")
    counts = {
        "complete": 0,
        "exact_full": 0,
        "exact_partial": 0,
        "abstained": 0,
        "hits": 0,
        "returned": 0,
        "exact_total": 0,
    }
    for index, (q, required) in enumerate(TASKS):
        got = choices[q]
        gold = set(required)
        counts["hits"] += len(got & gold)
        counts["returned"] += len(got)
        if index < 20:
            counts["complete"] += gold <= got
        if got == gold:
            counts["exact_total"] += 1
            counts[
                "exact_full" if index < 20 else "exact_partial" if gold else "abstained"
            ] += 1
    return counts


def report_search(folder: Path) -> None:
    texts = corpus() | variants()
    ids = {
        key: i
        for i, key in enumerate(
            [*map(str, range(len(NOTES))), *(k for k in texts if not k.isdecimal())]
        )
    }
    stress = validated(folder / "stress.json", True)
    for mode, rankings in (
        ("easy", validated(folder / "easy.json", False)),
        ("stress", stress),
        ("neutral", neutral_ties(texts, stress["gemma"])),
    ):
        rankings["numeric"] = {
            q: prioritize_numbers(q, keys, texts) for q, keys in rankings["rrf"].items()
        }
        for name, rows in rankings.items():
            for depth in (5, 10, 32):
                choices = {
                    q: {ids[k] for k in keys[:depth]} for q, keys in rows.items()
                }
                stats = measure(choices)
                partial = sum(set(gold) <= choices[q] for q, gold in TASKS[20:24])
                print(mode, name, depth, stats["complete"], partial, stats["hits"])
    answers: dict[str, Reply] = json.loads((folder / "fused.json").read_text())
    chosen = {
        q: verify_reply(q, reply, {ids[k]: texts[k] for k in stress["rrf"][q]})
        for q, reply in answers.items()
    }
    print(
        "Fused Codex",
        measure(chosen),
        sum(reply["tokens"] for reply in answers.values()),
        "tokens",
    )


if __name__ == "__main__":
    folder = Path(__file__).with_name("version-results")
    report_search(folder)
    replies: dict[str, Reply] = json.loads((folder / "codex.json").read_text())
    scores: dict[str, list[tuple[str, float]]] = json.loads(
        (folder / "local.json").read_text()
    )
    print(
        "Codex",
        measure({q: verify_reply(q, r) for q, r in replies.items()}),
        sum(r["tokens"] for r in replies.values()),
        "tokens",
    )
    print("Qwen3", measure({q: local(r) for q, r in scores.items()}))
