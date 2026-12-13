"""Offline contrastive benchmark for explicit code exclusions and missing identifiers."""

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from pydantic import BaseModel

from benchmarks.answer_prompts import render
from benchmarks.codes import JOBS, TOKEN, CodeSearch, codes, is_code, masked
from benchmarks.decision import Prompt
from benchmarks.fts5 import ROOT, Document, materialize
from benchmarks.multi import interleave
from benchmarks.natural import corpus
from benchmarks.ranking import partial
from lore.index import database, rebuild

SYNC = {
    "sync-limit": "SYNC-641. Cada lote aceita até 90 itens.",
    "sync-resume": "SYNC-641. Para retomar uma execução interrompida, informe o último cursor confirmado.",
    "sync-owner": "The Atlas team owns SYNC-641.",
    "sync-logs": "We retain logs for SYNC-641 for eleven days.",
    "sync-window": "A janela de manutenção de SYNC-641 vai das 01h às 02h UTC no domingo.",
    "sync-old": "SYNC-640 uses a retry delay of 45 seconds.",
    "sync-link": "SYNC-640 and SYNC-641 share the support dashboard.",
    "sync-color": "SYNC-641 usa o tema azul.",
    "sync-help": "SYNC-641 tem ajuda contextual.",
    "sync-icon": "O ícone de SYNC-641 mudou.",
    "sync-metric": "SYNC-641 publica métricas de latência.",
    "sync-api": "SYNC-641 supports JSON.",
}


class Case(BaseModel):
    query: str
    expected: list[str]
    ignored: list[str]
    missing: list[str]


def tasks() -> list[Case]:
    return [
        Case.model_validate_json(line)
        for line in (ROOT / "ambiguous.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def pool() -> list[Document]:
    _, docs = corpus()
    return docs + [
        Document(id=key, text=text, status="active", project="loja")
        for key, text in {**JOBS, **SYNC}.items()
    ]


def roles(query: str) -> tuple[list[str], list[str]]:
    positive: list[str] = []
    negative: list[str] = []
    for m in TOKEN.finditer(query):
        if not is_code(m[0]):
            continue
        before = query[: m.start()].casefold().strip()
        exclude = re.search(r"\b(ignore|desconsidere|skip|instead of)\s*$", before)
        cancel = re.search(r"\b(não|not|never)\s+(ignore|desconsidere|skip)$", before)
        target = negative if exclude and not cancel else positive
        target.append(m[0].lower())
    return list(dict.fromkeys(positive)), [
        k for k in dict.fromkeys(negative) if k not in positive
    ]


def select(engine: CodeSearch, query: str, ranked: list[str]) -> dict[str, list[str]]:
    wanted, ignored = roles(query)
    missing = [key for key in wanted if not engine.index.get(key)]
    order = {k: i for i, k in enumerate(ranked)}
    exact = interleave(
        [
            sorted(engine.index.get(code, []), key=lambda k: order.get(k, len(order)))
            for code in wanted
        ]
    )
    excluded = {k for code in ignored for k in engine.index.get(code, [])}
    # Keep a shared note if it also mentions a requested code.
    fallback = [k for k in ranked if k not in excluded]
    ids = list(dict.fromkeys(exact + fallback))[:7] if exact or not codes(query) else []
    if not re.search(r"\w", masked(query)):
        ids = exact[:7]
    return {"ids": ids, "ignored": ignored, "missing": missing}


def run() -> list[dict[str, Any]]:
    docs = pool()
    engine = CodeSearch({d.id: d.text for d in docs})
    rows: list[dict[str, Any]] = []
    with TemporaryDirectory(prefix="lore-ambiguity-") as folder:
        records, eligible = materialize(Path(folder), "loja", docs)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            for case in tasks():
                scores = partial(db, case.query, eligible, limit=250)
                ranked = list(scores)
                ranked = interleave(
                    [engine.filtered.topics([case.query], ranked, True), ranked]
                )
                rows.append(
                    {
                        "baseline": engine.select(case.query, ranked),
                        **select(engine, case.query, ranked),
                    }
                )
    return rows


def pilot() -> list[Prompt]:
    texts = {d.id: d.text for d in pool()}
    current = tasks()
    rows = json.loads((ROOT / "ambiguous-results.json").read_text(encoding="utf-8"))
    result: list[Prompt] = []
    for i in (1, 5, 7, 8, 9, 11, 12, 14, 15):
        row = rows[i - 1]
        query = current[i - 1].query
        if row["missing"]:
            query += (
                "\n\nO índice não encontrou correspondência literal para "
                + ", ".join(row["missing"])
                + "."
            )
        ids = row["ids"]
        result.append(
            Prompt(question=i, ids=ids, prompt=render(query, [texts[k] for k in ids]))
        )
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
