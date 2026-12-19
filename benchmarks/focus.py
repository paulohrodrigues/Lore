"""Measure selector evidence on short questions and unrelated operational notes."""

import argparse
import json
import re
import resource
import statistics
from importlib import import_module
from pathlib import Path
from time import perf_counter
from typing import Any

from benchmarks.lifecycle import score
from lore import engine, v2

NOTES = (
    (
        "Edições simultâneas em duas janelas",
        "Rejeitar alterações concorrentes com conflito.",
    ),
    ("Pesquisa de produtos", "A pesquisa ignora acentos e maiúsculas."),
    ("Entrada de dados", "Tratar HTML no campo como texto simples."),
    ("Frete no reembolso parcial", "Manter o custo original do transporte."),
    ("Cupom de boas-vindas", "O cupom de boas-vindas vence em dez dias."),
    ("Audit history", "Record all changes to account balances."),
    ("Invoice delivery", "Deliver invoices by email after confirmation."),
)
CASES: tuple[tuple[str, set[int]], ...] = (
    ("duas janelas editaram ao mesmo tempo, e agora?", {0}),
    ("a pesquisa diferencia acentos?", {1}),
    ("posso colocar HTML no campo?", {2}),
    ("Qual é a regra do reembolso parcial e do cupom de boas-vindas?", {3, 4}),
    ("pesquisa por acentos e HTML em campo?", {1, 2}),
    ("What are the rules for audit history and invoice delivery?", {5, 6}),
    ("posso exportar HTML do campo?", set()),
    ("a pesquisa diferencia preços?", set()),
    ("how to print audit history?", set()),
    ("como habilitar a assinatura digital?", set()),
    ("qual o desconto anual?", set()),
    ("are there mobile push notifications?", set()),
)


def distractors(count: int) -> list[tuple[str, str]]:
    """Mix workflow vocabulary with operational events from unrelated services."""
    topics = (
        ("Busca de clientes", "O índice de clientes usa o nome de exibição"),
        ("Anexos de suporte", "Apenas o autor pode baixar o arquivo da mensagem"),
        ("Checklist de implantação", "O deploy requer homologação do pacote"),
        ("Revisão da cobrança", "O pagamento passa por análise contábil"),
        ("Sessão do navegador", "O token é renovado ao retornar para a aba"),
        ("Histórico de acesso", "O acesso ao relatório exige perfil de auditoria"),
        ("Prioridade da fila", "A fila de impressão ordena solicitações por unidade"),
        ("Descrição do produto", "Descrições são traduzidas para o idioma da loja"),
    )
    return [
        (f"{title} na unidade {i}", f"{body} na unidade {i} do setor {i % 13}.")
        for i in range(count)
        for title, body in [topics[i % len(topics)]]
    ]


def run(models: Path, count: int) -> dict[str, Any]:
    faiss = import_module("faiss")
    runtime = engine.load(engine.Engine.V2, models)
    pool = {
        i: v2.Passage(str(i), 0, "", body, title, "")
        for i, (title, body) in enumerate([*NOTES, *distractors(count)])
    }
    index = faiss.IndexFlatIP(runtime.documents.dimension)
    texts = [p.text for p in pool.values()]
    for start in range(0, len(pool), 12):
        index.add(runtime.documents.normalized(texts[start : start + 12]))
    outputs: list[set[int]] = []
    elapsed: list[float] = []
    literal: list[set[int]] = []
    for query, _ in CASES:
        literal.append(
            {i for i, p in pool.items() if query.casefold() in p.text.casefold()}
        )
        start_time = perf_counter()
        _, _, order = v2.choose(
            pool, index, runtime.queries, query, re.findall(r"[^\W_]+", query)
        )
        elapsed.append((perf_counter() - start_time) * 1000)
        outputs.append(set(order[:10]))
    expected = [want for _, want in CASES]
    return {
        "passages": len(pool),
        "literal": score(expected, set(pool), literal),
        "selector": score(expected, set(pool), outputs),
        "selected": [sorted(got) for got in outputs],
        "median_ms": round(statistics.median(elapsed), 2),
        "max_ms": round(max(elapsed), 2),
        "peak_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "index_bytes": len(faiss.serialize_index(index)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--distractors", type=int, default=240)
    args = parser.parse_args()
    if not 0 <= args.distractors <= 10000:
        parser.error("Choose between 0 and 10000 distractors.")
    print(json.dumps(run(args.models, args.distractors)))
