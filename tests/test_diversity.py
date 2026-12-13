import json

from benchmarks.diversity import Diversifier, pairs, pilot, words
from benchmarks.fts5 import ROOT
from benchmarks.natural import corpus


def test_bigrams_and_rarity() -> None:
    assert pairs(words("A fila de Pedidos e o CATÁLOGO")) == [
        ("fila", "pedidos"),
        ("pedidos", "catalogo"),
    ]
    engine = Diversifier(
        {
            "a": "fila de pedidos painel",
            "b": "fila de pedidos painel",
            "c": "fila de pedidos destino oficial",
            "d": "outra fila",
        }
    )
    ranked = ["a", "b", "c", "d"]
    assert engine.topics(["fila de pedidos"], ranked, False)[0] == "a"
    assert engine.topics(["fila de pedidos"], ranked, True)[0] == "c"
    assert engine.topics(["fila de pedidos"], ["d"], True) == []


def test_mmr_and_fallback() -> None:
    engine = Diversifier(
        {"a": "rotina estoque", "b": "rotina estoque", "c": "outra rotina"}
    )
    hits = engine.compare(["a"], ["rotina"], [{"b": 1.0, "c": 0.9}, {}])
    assert hits["mmr"] == ["a", "c", "b"]
    assert hits["specific"] == hits["baseline"] == ["a", "b", "c"]
    assert all(ids == ["a"] for ids in engine.compare(["a"], [], []).values())


def test_rankings_and_pilot() -> None:
    _, docs = corpus()
    eligible = {d.id for d in docs}
    results = json.loads((ROOT / "diversity-results.json").read_text(encoding="utf-8"))

    def read(file: str):
        return [
            json.loads(line)
            for line in (ROOT / file).read_text(encoding="utf-8").splitlines()
        ]

    baseline = read("decision-always.jsonl") + [
        r for r in read("followup-results.jsonl") if r["mode"] == "mixed"
    ]
    for row, old in zip(results["rows"], baseline, strict=True):
        assert row["question"] == old["question"]
        assert row["hits"]["baseline"] == old["ids"]
        for ids in row["hits"].values():
            assert ids[:3] == old["ids"][:3]
            assert len(ids) == len(set(ids)) <= 10
            assert set(ids) <= eligible
    for item, answer in zip(pilot(), read("diversity-answers.jsonl"), strict=True):
        assert item.question == answer["question"]
        assert item.ids == answer["ids"]
        assert "expected" not in item.prompt
