"""Offline prompt generation and replay. No agent calls or live project data."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from benchmarks.answer_prompts import render
from benchmarks.artifacts import MANIFEST
from benchmarks.followup import complement
from benchmarks.fts5 import ROOT, materialize
from benchmarks.multi import interleave
from benchmarks.natural import corpus, digest
from benchmarks.ranking import partial
from lore.index import database, rebuild

REQUEST = """Responda em JSON puro, sem bloco Markdown. Use três campos. Em "answer" escreva a resposta com as notas atuais. Em "search" use true se ainda faltar evidência para algum detalhe solicitado ou para resolver uma contradição, false se já puder responder por completo. Em "terms" escreva uma consulta curta de palavras-chave em português para BM25, sem operadores nem fatos inventados. Forneça termos mesmo se search for false para permitir uma comparação. Não consulte ferramentas."""


class Decision(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    answer: str = Field(min_length=1)
    search: bool
    terms: str = Field(min_length=1, max_length=400)


class Trial(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    question: int
    model: str
    decision: Decision


class Prompt(BaseModel):
    question: int
    ids: list[str]
    prompt: str


def decisions() -> list[Trial]:
    return [
        Trial.model_validate_json(line)
        for line in (ROOT / "decision-first.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]


def expand(
    db: sqlite3.Connection,
    eligible: dict[str, str],
    first: list[str],
    query: str,
    terms: str,
) -> list[str]:
    candidates = interleave([list(partial(db, q, eligible)) for q in (query, terms)])
    return complement(first, candidates)


def generate(stage: Literal["first", "always", "selective"]) -> list[Prompt]:
    cases, pool = corpus(decision=True)
    mapping = {d.id: d.text for d in pool}
    ranking = json.loads((ROOT / "decision-cpu.json").read_text(encoding="utf-8"))
    hits: list[list[str]] = ranking["hits"]
    if (
        ranking["revision"] != MANIFEST["bge-full"].revision
        or ranking["sha256"] != digest(cases, pool)
        or len(hits) != len(cases)
        or any(
            len(row) != 10 or len(set(row)) != 10 or not set(row) <= mapping.keys()
            for row in hits
        )
    ):
        raise ValueError("Invalid decision ranking")

    def prompt(i: int, ids: list[str]) -> Prompt:
        text = render(cases[i - 1].query, [mapping[key] for key in ids])
        if stage == "first":
            text += "\n\n" + REQUEST
        return Prompt(question=i, ids=ids, prompt=text)

    if stage == "first":
        return [prompt(i, row[:3]) for i, row in enumerate(hits, 1)]
    trials = decisions()
    if [t.question for t in trials] != list(range(1, len(cases) + 1)):
        raise ValueError("Invalid trial order")
    with TemporaryDirectory(prefix="lore-decision-") as folder:
        records, eligible = materialize(Path(folder), "loja", pool)
        rebuild(records)
        with closing(sqlite3.connect(database(records))) as db:
            return [
                prompt(
                    t.question,
                    expand(db, eligible, ids[:3], case.query, t.decision.terms),
                )
                for t, ids, case in zip(trials, hits, cases, strict=True)
                if stage == "always" or t.decision.search
            ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["first", "always", "selective"])
    for item in generate(parser.parse_args().stage):
        print(item.model_dump_json())
