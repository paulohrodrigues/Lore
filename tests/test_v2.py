import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from lore import engine
from lore.cli import app
from lore.evaluation import AS_OF, Document, materialize
from lore.records import Records
from lore.storage import Conflict, Storage, initialize
from lore.v2 import retrieve
from lore.vectors import Provider, cache_path

pytest.importorskip("faiss")


def vector(text: str) -> list[float]:
    return [float(t in text.casefold()) for t in ("retry", "cache", "upload")] + [0.1]


MODEL = Provider("v2-synthetic", 4, lambda texts: [vector(t) for t in texts])


def setup(tmp_path: Path, texts: list[str]) -> Records:
    docs = [
        Document(project="demo", id=f"id{i}", status="active", text=t)
        for i, t in enumerate(texts)
    ]
    docs.append(
        Document(
            project="demo", id="old", status="superseded", text="PAY-42 retry retired"
        )
    )
    return materialize(tmp_path, "demo", docs)[0]


def test_scope_sections_and_provenance(tmp_path: Path) -> None:
    records = setup(
        tmp_path,
        [
            "Intro.\n\n## Action\nPAY-42 retry now.\n\n## Storage\nPAY-42 cache invalidation.",
            "PAY-423 retry.",
            "Upload.",
        ],
    )
    rank = retrieve(records, MODEL, MODEL, "PAY-42", now=AS_OF)
    assert len(rank.delivered) == 2 and len(set(rank.delivered)) == 1
    items = [
        json.loads(x.removeprefix("<lore-data>").removesuffix("</lore-data>"))
        for x in rank.context.splitlines()
    ]
    assert {i["section"] for i in items} == {1, 2}
    assert all(i["id"] == rank.delivered[0] and len(i["revision"]) == 64 for i in items)
    assert "retired" not in rank.context
    assert not retrieve(
        records, MODEL, MODEL, "PAY-42", shared_only=True, now=AS_OF
    ).context
    assert not retrieve(records, MODEL, MODEL, "PAY-4", now=AS_OF).context
    assert not retrieve(records, MODEL, MODEL, "", now=AS_OF).context
    for query, budget in [("a" * 2049, 10), ("a", 2001), ("a", 0)]:
        with pytest.raises(ValueError):
            retrieve(records, MODEL, MODEL, query, budget=budget)


def test_duplicate_pressure_and_two_codes(tmp_path: Path) -> None:
    records = setup(
        tmp_path,
        ["OPS-19 retry schedule"] * 134 + ["OPS-21 retry schedule", "OPS-19 upload"],
    )
    rank = retrieve(records, MODEL, MODEL, "retry OPS-19 and OPS-21", now=AS_OF)
    assert rank.context.count("retry schedule") == 2
    assert "OPS-19" in rank.context and "OPS-21" in rank.context
    assert "upload" not in rank.context
    assert cache_path(records, MODEL) != cache_path(
        records, Provider("other", 4, MODEL.encode)
    )


def test_natural_and_removed(tmp_path: Path) -> None:
    records = setup(tmp_path, ["Retry policy.", "Upload limit."])
    rank = retrieve(records, MODEL, MODEL, "When do we retry?", now=AS_OF)
    assert "Retry policy." in rank.context and "Upload limit" not in rank.context
    tiny = retrieve(records, MODEL, MODEL, "retry", budget=1, now=AS_OF)
    assert tiny.truncated and not tiny.context
    (records.private / f"{rank.delivered[0]}.md").unlink()
    assert not retrieve(records, MODEL, MODEL, "retry", now=AS_OF).context


def test_project_local_config_and_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    runner = CliRunner()
    for name in ("left", "right"):
        root = tmp_path / name
        root.mkdir()
        monkeypatch.chdir(root)
        initialize(Storage.LOCAL, name)
        assert (
            runner.invoke(app, ["config", "get", "retrieval.engine"]).stdout.strip()
            == "v1"
        )
        assert runner.invoke(app, ["config", "set", "other", "v2"]).exit_code != 0
        assert (
            runner.invoke(app, ["config", "set", "retrieval.engine", "v2"]).exit_code
            == 0
        )
        assert engine.selected(Records.open(None)) == engine.Engine.V2
    records = Records.open(None)
    flag = records.private.parent / "retrieval.json"
    flag.write_text("{}")
    with pytest.raises(ValueError):
        engine.selected(records)
    assert (
        runner.invoke(app, ["config", "set", "retrieval.engine", "v1"]).exit_code == 0
    )
    assert engine.selected(records) == engine.Engine.V1
    assert not (records.private.parent / "codex.json").exists()
    monkeypatch.chdir(tmp_path / "left")
    assert engine.selected(Records.open(None)) == engine.Engine.V2


def test_wrong_model(tmp_path: Path) -> None:
    (tmp_path / engine.FOLDER).mkdir()
    (tmp_path / engine.FOLDER / engine.WEIGHTS).write_bytes(b"wrong weights")
    with pytest.raises(Conflict):
        engine.load(engine.Engine.V2, tmp_path)


def test_changed_source_during_warm_query(tmp_path: Path) -> None:
    records = setup(tmp_path, ["Retry schedule"])
    rank = retrieve(records, MODEL, MODEL, "retry", now=AS_OF)
    path = records.private / f"{rank.delivered[0]}.md"

    def change(texts: list[str]) -> list[list[float]]:
        path.write_bytes(path.read_bytes().replace(b"Retry schedule", b"Retry later"))
        return [vector(t) for t in texts]

    with pytest.raises(Conflict):
        retrieve(records, MODEL, Provider("query", 4, change), "retry", now=AS_OF)


def test_project_switch_during_query(tmp_path: Path) -> None:
    records = setup(tmp_path, ["Retry schedule"])
    engine.configure(records, engine.Engine.V2)

    def switch(texts: list[str]) -> list[list[float]]:
        engine.configure(records, engine.Engine.V1)
        return [vector(t) for t in texts]

    runtime = engine.Runtime(engine.Engine.V2, MODEL, Provider("query", 4, switch))
    with pytest.raises(Conflict, match="engine changed"):
        runtime.search(records, "retry", shared_only=False, budget=1750)


def test_distinct_passages_cannot_displace_second_code(tmp_path: Path) -> None:
    records = setup(
        tmp_path,
        [f"OPS-19 retry {i}." for i in range(128)]
        + ["OPS-21 retry schedule is 8 seconds after failure."],
    )
    provider = Provider(
        "mock",
        2,
        lambda texts: [
            [0.85, 0.52] if t.startswith("OPS-21") else [1.0, 0.0] for t in texts
        ],
    )
    rank = retrieve(records, provider, provider, "retry OPS-19 and OPS-21", now=AS_OF)
    assert "OPS-21 retry schedule is 8 seconds after failure." in rank.context
    assert "OPS-19 retry" in rank.context


def test_embedding_batch_fits_physical_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    def create(**options: object) -> object:
        assert options["n_ubatch"] == options["n_batch"] == options["n_ctx"] == 2048
        return object()

    (tmp_path / engine.FOLDER).mkdir()
    (tmp_path / engine.FOLDER / engine.WEIGHTS).touch()

    def backend(_: str) -> SimpleNamespace:
        return SimpleNamespace(Llama=create)

    monkeypatch.setattr(
        engine, "SHA256", engine.digest(tmp_path / engine.FOLDER / engine.WEIGHTS)
    )
    monkeypatch.setattr(engine, "import_module", backend)
    assert engine.load(engine.Engine.V2, tmp_path).documents.dimension == 768


def test_related_sources_respect_scope_and_budget(tmp_path: Path) -> None:
    records = setup(tmp_path, ["PAY-42 retry.", "Upload limit.", "Cache policy."])
    docs = {m.body.splitlines()[-1]: (path, m) for path, m in records.validated_files()}
    root, seed = docs["PAY-42 retry."]
    target, linked = docs["Upload limit."]
    _, third = docs["Cache policy."]
    _, old = docs["PAY-42 retry retired"]
    baseline = retrieve(records, MODEL, MODEL, "PAY-42", now=AS_OF)
    assert baseline.delivered == [str(seed.metadata.id)]

    def link(path: Path, source_ids: list[str]) -> None:
        from lore.memory import Memory

        record = records.from_file(path, path.read_bytes())
        meta = record.metadata.model_copy(update={"sources": tuple(source_ids)})
        path.write_bytes(Memory(metadata=meta, body=record.body).render())

    link(root, [str(old.metadata.id), str(linked.metadata.id)])
    link(target, [str(seed.metadata.id), str(third.metadata.id)])
    rank = retrieve(records, MODEL, MODEL, "PAY-42", now=AS_OF)
    assert rank.delivered == [str(seed.metadata.id), str(linked.metadata.id)]
    assert "Upload limit" in rank.context and "Cache policy" not in rank.context
    assert not retrieve(records, MODEL, MODEL, "ZZZ-999", now=AS_OF).context
    limit = len(rank.context.splitlines(keepends=True)[0].encode())
    tiny = retrieve(records, MODEL, MODEL, "PAY-42", now=AS_OF, budget=limit)
    assert tiny.delivered == baseline.delivered and len(tiny.context.encode()) <= limit
    from lore.memory import Memory

    meta = seed.metadata.model_copy(
        update={"visibility": "shared", "sources": (str(linked.metadata.id),)}
    )
    (records.shared / root.name).write_bytes(
        Memory(metadata=meta, body=seed.body).render()
    )
    root.unlink()
    public = retrieve(records, MODEL, MODEL, "PAY-42", shared_only=True, now=AS_OF)
    assert (
        public.delivered == baseline.delivered and "Upload limit" not in public.context
    )


def test_supported_title_limits() -> None:
    from lore.rewrite import supported_titles

    rows = [
        (1, "a", "Modal de insumo"),
        (2, "b", "Rateio de frete"),
        (3, "c", "Cancelar estoque"),
    ]
    scores = {1: 0.42, 2: 0.41, 3: 0.23}
    assert supported_titles("insumo e frete", rows, scores) == [1, 2]
    for query in (
        "insumo e insumo",
        "insumo e café",
        "insumo e frete externo",
        "posso atualizar estoque e café?",
        "insumo e frete OPS-99",
    ):
        assert supported_titles(query, rows, scores) == []
    assert not supported_titles(
        "insumo e frete", [*rows, (4, "d", "Insumo")], {**scores, 4: 0.5}
    )
    assert not supported_titles("insumo e frete", rows[:1], {1: 0.48})
    assert not supported_titles("insumo e frete", rows, {1: 0.42, 2: 0.2, 3: 0.1})
    query = "posso remover estoque duplicado?"
    assert supported_titles(query, rows, {1: 0.2, 2: 0.1, 3: 0.48}) == [3]
    assert not supported_titles(query, rows, {1: 0.4, 2: 0.1, 3: 0.48})
    assert not supported_titles(query, rows, {1: 0.1, 2: 0.1, 3: 0.32})
    assert not supported_titles(
        "can I change cache security?", [(0, "a", "Cache policy")], {0: 0.49}
    )
    assert not supported_titles(
        "posso remover estoque?", [(0, "a", "Consultar estoque")], {0: 0.49}
    )
