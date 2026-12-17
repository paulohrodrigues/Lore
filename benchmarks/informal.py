"""Offline passage-selection benchmark. Use the same script on both releases."""

import json
import re
import resource
import statistics
import sys
from collections import defaultdict
from importlib import import_module
from pathlib import Path
from time import perf_counter

from lore import engine, v2

NAMES = [
    "Lore",
    "Redis",
    "RabbitMQ",
    "Kafka",
    "PostgreSQL",
    "Grafana",
    "SQLite",
    "Terraform",
    "MinIO",
    "Sentry",
    "Stripe",
    "Kubernetes",
    "Nginx",
    "Docker",
    "Cypress",
    "Datadog",
    "Prometheus",
    "Tailwind",
    "Jenkins",
    "Ansible",
]
POSITIVE = {
    "pt": [
        "vc tem o contexto sobre questao do {}?",
        "questao do {}",
        "vc tem o contexto sobre questao do {0}?",
        "você lembra da decisão sobre {}?",
        "lembra do {}?",
        "e a questão do {}?",
        "contexto sobre {}",
        "oq decidimos sobre {}?",
    ],
    "en": [
        "do you remember the decision about {}?",
        "context on {}",
        "what did we decide about {}?",
        "remind me about {}",
    ],
}
NEGATIVE = {
    "pt": [
        "qual é a cor do ícone do {}?",
        "como desinstalar o {}?",
        "qual a senha do {}?",
        "vc lembra do preço do {}?",
    ],
    "en": [
        "how to uninstall {}?",
        "what is the license fee for {}?",
        "which version of {}?",
    ],
}


def cases() -> list[tuple[str, str, int | None, str]]:
    items: list[tuple[str, str, int | None, str]] = []
    for i, name in enumerate(NAMES):
        for lang, questions in POSITIVE.items():
            for j, question in enumerate(questions):
                word = name if j == 2 else name.lower()
                items.append((lang, question.format(word), i, name))
        if len(name) >= 6:
            items.append(("typo", f"lembra do {name[:-2] + name[-1]}?", i, name))
        for lang, questions in NEGATIVE.items():
            items.extend((lang, q.format(name.lower()), None, name) for q in questions)
    for term in [
        "neptune",
        "orion",
        "hadoop",
        "aws",
        "google",
        "angular",
        "nextjs",
        "netlify",
        "elixir",
        "apollo",
    ]:
        items.append(("absent", f"vc lembra do {term}?", None, term))
    return items


def corpus() -> dict[int, v2.Passage]:
    pairs = [
        (
            f"Uso do {name} na loja",
            f"Utilizar o {name} no repositório da loja para apoiar o fluxo de trabalho da equipe {i}.",
        )
        for i, name in enumerate(NAMES)
    ]
    pairs.extend(
        (
            f"Registro operacional {i}",
            f"Evento de sincronização da equipe {i % 17} no ambiente de testes do módulo {i}.",
        )
        for i in range(200)
    )
    return {
        i: v2.Passage(str(i), 0, "", body, title, "")
        for i, (title, body) in enumerate(pairs)
    }


def run(root: Path, keyword: bool) -> None:
    faiss = import_module("faiss")
    runtime = engine.load(engine.Engine.V2, root)
    pool = corpus()
    index = faiss.IndexFlatIP(runtime.documents.dimension)
    for start in range(0, len(pool), 12):
        index.add(
            runtime.documents.normalized(
                [p.text for p in list(pool.values())[start : start + 12]]
            )
        )
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    times: list[float] = []
    for lang, query, expected, term in cases():
        q = term if keyword else query
        started = perf_counter()
        _, _, order = v2.choose(
            pool, index, runtime.queries, q, re.findall(r"[^\W_]+", q)
        )
        times.append((perf_counter() - started) * 1000)
        row = counts[lang + ("_hit" if expected is not None else "_false")]
        row[0] += int(expected in order[:3] if expected is not None else bool(order))
        row[1] += 1
        row[2] += len(order[:3])
    print(
        json.dumps(
            {
                "counts": counts,
                "median_ms": statistics.median(times),
                "p95_ms": sorted(times)[int(len(times) * 0.95)],
                "rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "index_bytes": len(faiss.serialize_index(index)),
            }
        )
    )


if __name__ == "__main__":
    if "--export" in sys.argv:
        root = Path(sys.argv[1])
        (root / "notes").mkdir(parents=True)
        for key, passage in corpus().items():
            (root / "notes" / f"{key}.md").write_text(
                "# " + passage.text + "\n", encoding="utf-8"
            )
        (root / "cases.json").write_text(json.dumps(cases()), encoding="utf-8")
    else:
        run(Path(sys.argv[1]), "--keyword" in sys.argv)
