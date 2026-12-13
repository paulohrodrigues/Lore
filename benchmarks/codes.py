"""Offline paired lexical experiment. Recognize explicit identifiers before tokenization."""

import json
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from benchmarks.answer_prompts import render
from benchmarks.decision import Prompt
from benchmarks.diversity import Diversifier
from benchmarks.fts5 import ROOT, Document, materialize
from benchmarks.multi import interleave
from benchmarks.ranking import partial
from benchmarks.stress import build, examples
from lore.index import database, rebuild

TOKEN = re.compile(r"(?<!\w)[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*(?!\w)")


def is_code(token: str) -> bool:
    return any(c.isalpha() for c in token) and any(c.isdigit() for c in token)


def codes(text: str) -> list[str]:
    return list(
        dict.fromkeys(token.lower() for token in TOKEN.findall(text) if is_code(token))
    )


def masked(text: str) -> str:
    return TOKEN.sub(lambda m: " " if is_code(m[0]) else m[0], text)


class CodeSearch:
    def __init__(self, texts: dict[str, str]):
        self.engine = Diversifier(texts)
        self.filtered = Diversifier(
            texts, rarity_texts={key: masked(text) for key, text in texts.items()}
        )
        self.index: dict[str, list[str]] = defaultdict(list)
        for key, text in texts.items():
            for code in codes(text):
                self.index[code].append(key)

    def select(self, query: str, ranked: list[str]) -> list[str]:
        keys = codes(query)
        if not keys:
            return ranked[:7]
        order = {key: i for i, key in enumerate(ranked)}
        exact = interleave(
            [
                sorted(self.index.get(code, []), key=lambda k: order.get(k, len(order)))
                for code in keys
            ]
        )
        if not re.search(r"\w", masked(query)):
            return exact[:7]
        return list(dict.fromkeys(exact + ranked))[:7]

    def compare(
        self, db: sqlite3.Connection, eligible: dict[str, str], queries: list[str]
    ) -> dict[str, list[str]]:
        lists = [partial(db, q, eligible, limit=250) for q in queries]
        ranked = interleave([list(scores) for scores in lists])
        before = interleave([self.engine.topics(queries, ranked, True), ranked])
        after = interleave([self.filtered.topics(queries, ranked, True), ranked])
        return {
            "specific": before[:7],
            "masked": after[:7],
            "exact": self.select(queries[0], after),
        }


def evaluate(
    pool: list[Document], queries: list[list[str]], expected: list[list[str]]
) -> dict[str, Any]:
    eligible_pool = [d for d in pool if d.project == "loja" and d.status == "active"]
    texts = {d.id: d.text for d in eligible_pool}
    if len(texts) != len(eligible_pool) or any(
        not set(row) <= texts.keys() for row in expected
    ):
        raise ValueError("Invalid corpus or labels")
    engine = CodeSearch(texts)
    with TemporaryDirectory(prefix="lore-codes-") as folder:
        records, eligible = materialize(Path(folder), "loja", eligible_pool)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            hits = [engine.compare(db, eligible, q) for q in queries]
    metrics: dict[str, dict[str, int]] = {}
    for mode in hits[0]:
        rows = [
            (set(labels), h[mode]) for labels, h in zip(expected, hits, strict=True)
        ]
        metrics[mode] = {
            **{
                f"complete@{k}": sum(bool(e) and e <= set(ids[:k]) for e, ids in rows)
                for k in (1, 2, 3, 7)
            },
            "negative_hits": sum(not e and bool(ids) for e, ids in rows),
        }
    return {"size": len(eligible_pool), "metrics": metrics, "hits": hits}


def run() -> dict[str, Any]:
    data = examples()
    terms = [
        json.loads(line)
        for line in (ROOT / "stress-terms.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    if [t["question"] for t in terms] != list(range(1, len(data) + 1)):
        raise ValueError("Invalid query order")
    queries = [[ex.query, t["terms"]] for ex, t in zip(data, terms, strict=True)]
    expected = [[f"fact-{i}-1", f"fact-{i}-2"] for i in range(1, len(data) + 1)]
    results: dict[str, Any] = {}
    for long in (False, True):
        for unique in (False, True):
            key = ("8-long-" if long else "8-") + ("unique" if unique else "shared")
            results[key] = evaluate(
                build(data, 8, unique, long=long), queries, expected
            )
    pool = build(data, 8, True, long=True)
    for key, text in JOBS.items():
        pool.append(Document(id=key, text=text, project="loja", status="active"))
    tasks = [
        json.loads(line)
        for line in (ROOT / "codes.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    results["codes"] = evaluate(
        pool, [[t["query"]] for t in tasks], [t["expected"] for t in tasks]
    )
    return {"sqlite": sqlite3.sqlite_version, "runs": results}


JOBS = {
    "job-under": "JOB_042 indica fechamento de caixa pendente de conferência pelo gerente.",
    "job-dash": "JOB-042 blocks the nightly export until the storage check succeeds.",
}
if __name__ == "__main__":
    print(json.dumps(run()))


def pilot() -> list[Prompt]:
    pool = build(examples(), 8, True, long=True)
    texts = {d.id: d.text for d in pool}
    texts.update(JOBS)
    tasks = [
        json.loads(line)
        for line in (ROOT / "codes.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    hits = json.loads((ROOT / "code-results.json").read_text(encoding="utf-8"))["runs"][
        "codes"
    ]["hits"]
    selected: list[Prompt] = []
    for i in (8, 9, 15, 16):
        ids = hits[i - 1]["exact"]
        selected.append(
            Prompt(
                question=i,
                ids=ids,
                prompt=render(tasks[i - 1]["query"], [texts[k] for k in ids]),
            )
        )
    return selected
