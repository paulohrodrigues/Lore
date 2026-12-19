import json
from math import sqrt
from pathlib import Path
from typing import Any

import pytest

from lore.evaluation import AS_OF, Document, materialize
from lore.rewrite import focus_queries
from lore.v2 import retrieve
from lore.vectors import Provider

pytest.importorskip("faiss")


@pytest.mark.parametrize(
    "question",
    [
        "nao pesquisar na agenda",
        "no pending payments",
        "cache or uploads",
        "agenda sem pesquisa",
        "delete OPS-123 now",
        "x + y",
        "html",
        "cache and search",
        "foo bar and this other thing and more",
        "cache cache",
        "123 cards",
    ],
)
def test_guard(question: str) -> None:
    assert not focus_queries(question)


def test_focus_selection(tmp_path: Path) -> None:
    texts = [
        "O catálogo ignora acentos.",
        "O campo trata HTML como texto.",
        "São permitidas edições simultâneas em duas janelas.",
        "Logs record changes to accounts and log-ins.",
        "Quota applied per account.",
        "A quota affects every account.",
        "catalogo acentos antigos",
    ]
    docs = [
        Document(
            project="demo",
            id=f"id{i}",
            status="active" if i < 6 else "superseded",
            text=t,
        )
        for i, t in enumerate(texts)
    ]
    records = materialize(tmp_path, "demo", docs)[0]

    def vector(t: str) -> list[float]:
        score = 0.54 if "Logs" in t else 0.47
        return [score, sqrt(1 - score**2)]

    documents = Provider("focus", 2, lambda ts: [vector(t) for t in ts])
    queries = Provider("query", 2, lambda ts: [[1, 0] for _ in ts])
    trace: dict[str, Any] = {}

    def search(q: str, budget: int = 1750, shared: bool = False) -> str:
        return retrieve(
            records,
            documents,
            queries,
            q,
            now=AS_OF,
            shared_only=shared,
            budget=budget,
            trace=trace,
        ).context

    q = "logs of accounts and HTML in campo?"
    result = search(q)
    assert result.index("Logs") < result.index("HTML")
    assert "HTML" in search("Qual é a regra dos logs de log-ins e do HTML em campo?")
    assert "HTML" not in search(
        "Qual é a regra dos logs de log-ins e do HTML em campo removido?"
    )
    assert "HTML" in search(
        "What are the rules for logs of accounts and HTML in campo?"
    )
    assert trace["rewrite"] == "focused_terms" and "HTML" not in json.dumps(trace)
    assert "HTML" not in search(q, 1)
    assert not search(q, shared=True)
    assert "HTML" not in search("logs of accounts and export HTML in campo?")
    assert "HTML" not in search("OPS-12 logs of accounts and HTML in campo?")
    assert search("HTML in campo?").count("Logs") == 1

    # Rotate the query vector to keep every semantic candidate below the floor.
    queries = Provider("weak", 2, lambda ts: [[0.996, -0.09] for _ in ts])
    for q in (
        "a quota in account?",
        "posso exportar HTML no campo?",
        "no HTML in campo?",
        "o catálogo diferencia acentos antigos?",
    ):
        assert not search(q)
    queries = Provider("mid", 2, lambda ts: [[0.998, -0.06] for _ in ts])
    assert not search("a quota in account?")
    assert "HTML" in search("posso colocar HTML no campo?")
    assert "catálogo" in search("o catalogo diferencia acentos?")
    assert "simultâneas" in search("duas janelas editaram ao mesmo tempo, e agora?")
    assert not search("posso exportar HTML no campo?")
    assert not search("o catálogo diferencia acentos antigos?")
    assert not search("o catalogo diferencia acentos?", shared=True)
