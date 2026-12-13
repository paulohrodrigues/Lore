"""Paired stress test of the lexical complement, independent of initial retrieval."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from pydantic import BaseModel

from benchmarks.diversity import Diversifier
from benchmarks.fts5 import ROOT, Document, materialize
from benchmarks.natural import corpus
from benchmarks.ranking import partial
from lore.index import database, rebuild


class Example(BaseModel):
    query: str
    facts: list[tuple[str, str]]


def examples() -> list[Example]:
    return [
        Example.model_validate_json(line)
        for line in (ROOT / "stress.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def rewrite(query: str) -> str:
    return (
        "Gere apenas uma consulta curta para BM25 com os termos mais importantes do pedido e sinônimos úteis no idioma original. Não responda ao pedido. Não use ferramentas, operadores ou nomes e valores inventados.\n\nPedido:\n"
        + query
    )


NOTES = (
    "O painel interno foi revisado pela equipe de design.",
    "O manual recebeu uma nova captura de tela.",
    "Os testes de acessibilidade cobrem a página de detalhes.",
    "O suporte atualizou o roteiro de demonstração.",
    "The internal dashboard is available in dark mode.",
    "The help page now includes a screenshot.",
    "The support team reviewed the onboarding guide.",
    "The settings dialog passes keyboard navigation tests.",
)


def build(
    data: list[Example], count: int, unique: bool, *, long: bool = False
) -> list[Document]:
    if count not in (0, 2, 8):
        raise ValueError("Unknown density")
    _, pool = corpus()
    for i, example in enumerate(data, 1):
        for j, (topic, text) in enumerate(example.facts, 1):
            key = f"fact-{i}-{j}"
            pool.append(Document(id=key, text=text, status="active", project="loja"))
            for n in range(count):
                code = f"{i:02}{j}{n}" if unique else "0000"
                note = NOTES[(n + (4 if i > 6 else 0)) % len(NOTES)]
                fields = ["ref", "run", "tag"]
                if long:
                    fields.extend(
                        [
                            "span",
                            "job",
                            "trace",
                            "task",
                            "node",
                            "batch",
                            "flow",
                            "log",
                            "event",
                        ]
                    )
                identifiers = " ".join(f"{field}{code}" for field in fields)
                body = f"{topic}. {note} [{identifiers}]"
                pool.append(
                    Document(
                        id=f"extra-{i}-{j}-{n}",
                        project="loja",
                        status="active",
                        text=body,
                    )
                )
    return pool


def measure(pool: list[Document], queries: list[tuple[str, str]]) -> dict[str, Any]:
    texts = {d.id: d.text for d in pool}
    engine = Diversifier(texts)
    rows: list[dict[str, list[str]]] = []
    with TemporaryDirectory(prefix="lore-stress-") as folder:
        records, eligible = materialize(Path(folder), "loja", pool)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            for qs in queries:
                lists = [partial(db, q, eligible, limit=250) for q in qs]
                hits = engine.compare([], list(qs), lists)
                rows.append({mode: ids[:7] for mode, ids in hits.items()})
    metrics: dict[str, dict[str, int]] = {}
    for mode in rows[0]:
        found = [
            len({f"fact-{i}-1", f"fact-{i}-2"}.intersection(row[mode]))
            for i, row in enumerate(rows, 1)
        ]
        metrics[mode] = {
            "complete": found.count(2),
            "found": sum(found),
            "slots": sum(len(row[mode]) for row in rows),
        }
    return {
        "size": len(pool),
        "digest": hashlib.sha256(
            json.dumps(texts, sort_keys=True).encode()
        ).hexdigest(),
        "metrics": metrics,
        "hits": rows,
    }


def run() -> dict[str, Any]:
    data = examples()
    terms = [
        json.loads(line)
        for line in (ROOT / "stress-terms.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    if [r["question"] for r in terms] != list(range(1, len(data) + 1)):
        raise ValueError("Mismatched rewrites")
    queries = [(ex.query, str(r["terms"])) for ex, r in zip(data, terms, strict=True)]
    result: dict[str, Any] = {}
    for count in (0, 2, 8):
        for unique in [False, True] if count else [False]:
            name = f"{count}-{'unique' if unique else 'shared'}"
            result[name] = measure(build(data, count, unique), queries)
    for unique in (False, True):
        name = f"8-long-{'unique' if unique else 'shared'}"
        result[name] = measure(build(data, 8, unique, long=True), queries)
    return {"sqlite": sqlite3.sqlite_version, "runs": result}


if __name__ == "__main__":
    print(json.dumps(run()))
