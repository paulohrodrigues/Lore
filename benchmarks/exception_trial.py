"""C18 candidate coverage on similar, independently applicable rules."""

import json
import sys
from pathlib import Path
from typing import NamedTuple

from benchmarks.scope_search import key
from benchmarks.version_search import rank_dense, shared_delivery

RESULTS = Path(__file__).with_name("exception-results.json")
TOPICS = (
    ("thumbnail width", "largura da miniatura", "px"),
    ("event retention", "retenção de eventos", "days"),
    ("sync interval", "intervalo de sincronização", "minutes"),
    ("page size", "tamanho da página", "items"),
    ("cache capacity", "capacidade de cache", "MB"),
    ("worker count", "quantidade de processos", "workers"),
    ("retry delay", "espera entre tentativas", "seconds"),
    ("attachment limit", "limite dos anexos", "MB"),
    ("batch size", "tamanho do lote", "records"),
    ("render budget", "orçamento de renderização", "ms"),
)
NAMES = (
    "Acacia",
    "Banjo",
    "Cirrus",
    "Delta",
    "Elara",
    "Flora",
    "Granite",
    "Helix",
    "Indigo",
    "Juno",
)


class Task(NamedTuple):
    kind: str
    question: str
    targets: tuple[str, ...]


def fixture() -> tuple[dict[str, str], list[Task]]:
    notes: dict[str, str] = {}
    tasks: list[Task] = []
    for i in range(100):
        product = f"{NAMES[i // 10]}-{701 + i % 10}"
        en, pt, unit = TOPICS[(i // 10 + i % 10) % 10]
        rules: dict[str, str] = {}
        for j, mode in enumerate(("standard", "express", "archive", "sandbox")):
            text = f"{product} {mode} profile sets {en} to {11 + 3 * i + j} {unit}."
            rules[mode] = key(text)
            notes[key(text)] = text
        for j in range(8):
            text = f"{product} {en} — audit {j + 1} verified the standard and express settings."
            notes[key(text)] = text
        pair = (rules["standard"], rules["express"])
        tasks.extend(
            (
                Task(
                    "specific",
                    f"No {product}, qual é o valor de {pt} no perfil express?"
                    if i % 2
                    else f"What is the express {en} for {product}?",
                    (pair[1],),
                ),
                Task(
                    "compare",
                    f"Compare standard and express {en} for {product}."
                    if i % 2
                    else f"Compare os perfis standard e express do {product} quanto a {pt}.",
                    pair,
                ),
                Task(
                    "ambiguous",
                    f"I use either standard or express on {product}. What single {en} applies to me?"
                    if i % 2
                    else f"Uso standard ou express no {product}. Qual é o valor único de {pt} para mim?",
                    pair,
                ),
            )
        )
    if len(notes) != 1200 or len({t.question for t in tasks}) != 300:
        raise ValueError("Fixture collision")
    return notes, tasks


def generate(folder: Path, root: Path) -> None:
    notes, tasks = fixture()
    original = shared_delivery()
    original.update(notes)
    rows = rank_dense(
        folder.resolve(),
        root,
        original,
        sorted(notes),
        [t.question for t in tasks],
        depth=128,
    )
    index = {k: i for i, k in enumerate(sorted(map(key, original.values())))}
    print(
        json.dumps(
            {
                "fixture": key(json.dumps([sorted(index), tasks])),
                "rows": [
                    [index[key(original[k])] for k in rows[t.question]] for t in tasks
                ],
            }
        )
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]), Path(sys.argv[2]))
