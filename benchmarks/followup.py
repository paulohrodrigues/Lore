"""Offline replay of Codex rewrites against the active synthetic store."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from benchmarks.answer_prompts import prompts, render
from benchmarks.fts5 import ROOT, materialize
from benchmarks.multi import interleave
from benchmarks.natural import corpus
from benchmarks.ranking import partial
from lore.index import database, rebuild

# Retrospective selection from the reviewed three-note answers, not a live trigger.
QUESTIONS = (1, 2, 4, 5, 6, 8)


def rewrite_prompts() -> dict[int, str]:
    ranking = json.loads((ROOT / "natural-cpu.json").read_text(encoding="utf-8"))
    initial = list(prompts(3, ranking))
    answers = {
        row["question"]: row["answer"]
        for line in (ROOT / "codex-answers.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if (row := json.loads(line))["k"] == 3
    }
    instruction = """Gere somente uma consulta curta para recuperar o detalhe que faltou na resposta anterior. O índice BM25 contém notas em português e inglês. Use termos em português, incluindo sinônimos úteis. Não invente nomes de tecnologias, valores ou códigos. A premissa do pedido pode ser falsa. Não use ferramentas. Retorne apenas os termos separados por espaços, sem explicações ou operadores."""
    contexts = [prompt.partition("\nNotas:")[2] for prompt in initial]
    if not all(contexts):
        raise ValueError("Missing notes section")
    return {
        i: f"{instruction}\n\n{contexts[i - 1]}\n\nResposta anterior:\n{answers[i]}"
        for i in QUESTIONS
    }


def complement(first: list[str], results: list[str]) -> list[str]:
    return list(dict.fromkeys(first + results))[:10]


def replay(mode: str) -> list[dict[str, Any]]:
    if mode not in ("original", "rewrite_bm25", "mixed"):
        raise ValueError("Unknown policy")
    cases, pool = corpus()
    mapping = {d.id: d.text for d in pool}
    ranking = json.loads((ROOT / "natural-cpu.json").read_text(encoding="utf-8"))
    list(prompts(3, ranking))
    queries = {i: cases[i - 1].query for i in QUESTIONS}
    if mode != "original":
        entries = [
            json.loads(line)
            for line in (ROOT / "rewrites.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        if tuple(e["question"] for e in entries) != QUESTIONS:
            raise ValueError("Invalid rewrite order")
        queries = {e["question"]: e["answer"] for e in entries}
    rows: list[dict[str, Any]] = []
    with TemporaryDirectory(prefix="lore-followup-") as folder:
        records, eligible = materialize(Path(folder), "loja", pool)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            for i, query in queries.items():
                candidates = list(partial(db, query, eligible))
                if mode == "mixed":
                    original = list(partial(db, cases[i - 1].query, eligible))
                    candidates = interleave([original, candidates])
                ids = complement(ranking["hits"][i - 1][:3], candidates)
                rows.append(
                    {
                        "question": i,
                        "ids": ids,
                        "prompt": render(
                            cases[i - 1].query, [mapping[key] for key in ids]
                        ),
                    }
                )
    return rows


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=["rewrite", "original", "rewrite_bm25", "mixed"]
    )
    mode = parser.parse_args().mode
    if mode == "rewrite":
        print(json.dumps(rewrite_prompts(), ensure_ascii=False))
    else:
        print(json.dumps(replay(mode), ensure_ascii=False))
