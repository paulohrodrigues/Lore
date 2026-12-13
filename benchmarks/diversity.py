"""Offline diversification of the two previously recorded Codex challenges."""

import hashlib
import json
import math
import re
import sqlite3
import unicodedata
from collections import Counter
from contextlib import closing
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from benchmarks.answer_prompts import prompts, render
from benchmarks.decision import Prompt, decisions, generate
from benchmarks.followup import QUESTIONS, complement
from benchmarks.fts5 import ROOT, materialize
from benchmarks.multi import interleave
from benchmarks.natural import corpus
from benchmarks.ranking import STOP, partial
from lore.index import database, rebuild


def words(text: str) -> list[str]:
    tokens = re.findall(r"[^\W_]+", text.casefold())
    return [
        "".join(
            ch
            for ch in unicodedata.normalize("NFD", t)
            if not unicodedata.combining(ch)
        )
        for t in tokens
        if t not in STOP
    ]


def pairs(text: list[str]) -> list[tuple[str, str]]:
    return list(pairwise(text))


class Diversifier:
    def __init__(
        self, texts: dict[str, str], *, rarity_texts: dict[str, str] | None = None
    ):
        self.tokens = {key: words(text) for key, text in texts.items()}
        self.features = {key: set(tokens) for key, tokens in self.tokens.items()}
        if rarity_texts is not None and rarity_texts.keys() != texts.keys():
            raise ValueError("Mismatched rarity corpus")
        features = (
            self.features
            if rarity_texts is None
            else {k: set(words(t)) for k, t in rarity_texts.items()}
        )
        freq = Counter(token for group in features.values() for token in group)
        self.rarity = {
            key: math.fsum(math.log((1 + len(texts)) / (1 + freq[t])) for t in group)
            / max(1, len(group))
            for key, group in features.items()
        }
        self.bigrams = {key: set(pairs(tokens)) for key, tokens in self.tokens.items()}

    def similarity(self, a: str, b: str) -> float:
        left, right = self.features[a], self.features[b]
        return len(left & right) / max(1, len(left | right))

    def mmr(
        self, first: list[str], ranked: list[str], scores: dict[str, float]
    ) -> list[str]:
        chosen = first.copy()
        remaining = [key for key in ranked if key not in first]
        while remaining and len(chosen) < 10:
            best = max(
                remaining,
                key=lambda key: (
                    scores[key]
                    - max((self.similarity(key, prev) for prev in chosen), default=0.0)
                ),
            )
            remaining.remove(best)
            chosen.append(best)
        return chosen

    def topics(self, queries: list[str], ranked: list[str], rare: bool) -> list[str]:
        aspects = dict.fromkeys(
            pair for query in queries for pair in pairs(words(query))
        )
        groups: list[list[str]] = []
        for pair in aspects:
            matches = [key for key in ranked if pair in self.bigrams[key]]
            if matches:
                if rare:
                    matches.sort(key=lambda key: -self.rarity[key])
                groups.append(matches[:10])
        return interleave(groups)

    def compare(
        self, first: list[str], queries: list[str], lists: list[dict[str, float]]
    ) -> dict[str, list[str]]:
        ranked = interleave([list(row) for row in lists])
        scores: dict[str, float] = {}
        for row in lists:
            peak = max(row.values(), default=0.0) or 1.0
            for key, score in row.items():
                scores[key] = max(scores.get(key, 0.0), score / peak)
        plain = self.topics(queries, ranked, False)
        rare = self.topics(queries, ranked, True)
        return {
            "baseline": complement(
                first, interleave([list(row)[:50] for row in lists])
            ),
            "wide": complement(first, ranked),
            "mmr": self.mmr(first, ranked, scores),
            "topics": complement(first, interleave([plain, ranked])),
            "specific": complement(first, interleave([rare, ranked])),
        }


def run() -> dict[str, Any]:
    cases, pool = corpus(decision=True)
    prior, _ = corpus()
    trials = decisions()
    if [t.question for t in trials] != list(range(1, len(cases) + 1)):
        raise ValueError("Invalid decisions")
    requests = [
        ("decision", t.question, cases[t.question - 1], p.ids, t.decision.terms)
        for t, p in zip(trials, generate("first"), strict=True)
    ]
    ranking = json.loads((ROOT / "natural-cpu.json").read_text(encoding="utf-8"))
    list(prompts(3, ranking))
    prev = ranking["hits"]
    for line in (ROOT / "rewrites.jsonl").read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        i = int(item["question"])
        if i not in QUESTIONS:
            raise ValueError("Invalid followup question")
        requests.append(
            ("followup", i, prior[i - 1], prev[i - 1][:3], str(item["answer"]))
        )
    if tuple(x[1] for x in requests[len(cases) :]) != QUESTIONS:
        raise ValueError("Invalid followup order")
    mapping = {d.id: d.text for d in pool}
    engine = Diversifier(mapping)
    rows: list[dict[str, Any]] = []
    with TemporaryDirectory(prefix="lore-diversity-") as folder:
        records, eligible = materialize(Path(folder), "loja", pool)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            for group, i, case, first, terms in requests:
                queries = [case.query, terms]
                lists = [partial(db, q, eligible, limit=250) for q in queries]
                hits = engine.compare(first, queries, lists)
                ranks = {
                    key: [
                        list(row).index(key) + 1 if key in row else None
                        for row in lists
                    ]
                    for key in case.expected
                }
                rows.append(
                    {"group": group, "question": i, "ranks": ranks, "hits": hits}
                )
    return {
        "sqlite": sqlite3.sqlite_version,
        "sha256": hashlib.sha256(
            json.dumps(mapping, sort_keys=True).encode()
        ).hexdigest(),
        "rows": rows,
    }


def pilot() -> list[Prompt]:
    # Diagnostic case plus every negative, with stable numbering in the saved replay.
    current, pool = corpus(decision=True)
    prior, _ = corpus()
    texts = {d.id: d.text for d in pool}
    results = json.loads((ROOT / "diversity-results.json").read_text(encoding="utf-8"))
    entries: list[Prompt] = []
    for idx, row in enumerate(results["rows"], 1):
        group = row["group"]
        case = (current if group == "decision" else prior)[int(row["question"]) - 1]
        if case.expected and (group, row["question"]) != ("decision", 3):
            continue
        ids = row["hits"]["specific"]
        entries.append(
            Prompt(
                question=idx,
                ids=ids,
                prompt=render(case.query, [texts[key] for key in ids]),
            )
        )
    return entries


if __name__ == "__main__":
    print(json.dumps(run()))
