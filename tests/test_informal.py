import json
from pathlib import Path
from time import monotonic
from typing import Any
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from lore import cli, codex, daemon, engine
from lore.records import Records
from lore.rewrite import subject, title_hit
from lore.storage import Storage, initialize
from lore.vectors import Provider

pytest.importorskip("faiss")
runner = CliRunner()


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    repo = tmp_path / "demo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    initialize(Storage.LOCAL, None)
    records = Records.open(None)
    codex.remember(
        records,
        codex.Note(
            title="Uso do Atlas na loja",
            text="Privado: retenção das decisões.",
            source="ADR",
        ),
    )
    engine.configure(records, engine.Engine.V2)
    docs = Provider("test", 2, lambda ts: [[1, 0] for _ in ts])
    questions = Provider("query", 2, lambda ts: [[0, 1] for _ in ts])
    monkeypatch.setattr(
        engine,
        "load",
        Mock(return_value=engine.Runtime(engine.Engine.V2, docs, questions)),
    )
    return records


@pytest.mark.parametrize(
    "query",
    [
        "vc tem o contexto sobre questao do atlas?",
        "vc tem o contexto sobre questão do Atlas?",
        "questao do atlas",
        "você lembra da decisão sobre atlas?",
        "do you remember the decision about Atlas?",
        "lembra do Atlas?",
        "context on ATLAS",
    ],
)
def test_rewrite(app: Records, query: str) -> None:
    run = runner.invoke(
        cli.app, ["recall", query, "--models", ".", "--json", "--explain"]
    )
    assert run.exit_code == 0, run.output
    data = json.loads(run.stdout)
    assert "Privado" in data["context"]
    trace = data["explanation"]
    assert trace["rewrite"] == "title" and trace["threshold"] == 0.5
    assert trace["outcome"] == "delivered"
    assert trace["candidates"][0]["score"] == 0
    assert "Atlas" not in json.dumps(trace)


@pytest.mark.parametrize(
    "query",
    [
        "qual a cor do ícone do Atlas?",
        "como desinstalar Atlas?",
        "vc lembra do preço do atlas?",
        "context on OPS-77",
        "context on not Atlas",
        "questão do atlas antigo",
    ],
)
def test_preserve_intent(app: Records, query: str) -> None:
    result = runner.invoke(
        cli.app, ["recall", query, "--models", ".", "--json", "--explain"]
    )
    data = json.loads(result.stdout)
    assert data["explanation"]["outcome"] == "empty" and not data["context"]
    assert "Privado" not in result.stdout


def test_title_scope_and_typos() -> None:
    titles = [(1, "id", "Decisão sobre PostgreSQL")]
    assert title_hit(subject("lembra do postgresql?"), titles) == (1, "title")
    assert title_hit(subject("lembra do postgreql?"), titles) == (1, "title_typo")
    assert not title_hit(
        subject("lembra do postgresql?"), titles + [(2, "other", "PostgreSQL")]
    )
    assert not title_hit(subject("questão do lore"), [(1, "id", "Florence")])
    assert title_hit(subject("lembra da revisao?"), [(1, "id", "Revisão")]) == (
        1,
        "title",
    )


def test_explain_limits(app: Records) -> None:
    args = ["recall", "questão do Atlas", "--models", ".", "--json"]
    assert "explanation" not in json.loads(runner.invoke(cli.app, args).stdout)
    info = json.loads(
        runner.invoke(cli.app, [*args, "--explain", "--shared-only"]).stdout
    )
    assert not info["context"] and not info["explanation"]["candidates"]
    tiny = json.loads(
        runner.invoke(cli.app, [*args, "--explain", "--budget", "1"]).stdout
    )
    assert not tiny["context"] and tiny["explanation"]["outcome"] == "truncated"
    assert runner.invoke(cli.app, [*args, "--explain", "--daemon"]).exit_code == 2
    engine.configure(app, engine.Engine.V1)
    assert runner.invoke(cli.app, [*args, "--explain"]).exit_code == 2


def test_scoped_retries(
    app: Records, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args = ["codex-recall", "--", "first", "second"]
    monkeypatch.setattr(daemon, "ensure", Mock())
    requests: list[daemon.Request] = []

    def reply(r: Records, req: daemon.Request) -> dict[str, Any]:
        requests.append(req)
        return {"context": "second hit" if req.query == "second" else ""}

    monkeypatch.setattr(daemon, "call", reply)
    assert runner.invoke(cli.app, args).exit_code == 5 and not requests
    codex.authorize(app, "shared", tmp_path)
    assert runner.invoke(cli.app, args).stdout.strip() == "second hit"
    assert len(requests) == 2 and requests[0].deadline == requests[1].deadline
    assert all(
        req.shared_only and req.budget == 1750 and req.membership is None
        for req in requests
    )
    requests.clear()
    assert codex.authorized_recall(["second", "first"], monotonic() + 10)
    assert len(requests) == 1

    def revoke(r: Records, req: daemon.Request) -> dict[str, Any]:
        codex.authorize(r, "all", tmp_path)
        return {"context": "secret"}

    monkeypatch.setattr(daemon, "call", revoke)
    result = runner.invoke(cli.app, args)
    assert result.exit_code == 5 and "secret" not in result.output
    monkeypatch.setattr(daemon, "call", Mock(side_effect=TimeoutError()))
    assert runner.invoke(cli.app, args).exit_code == 4
    monkeypatch.setattr(daemon, "call", Mock(side_effect=ValueError()))
    assert runner.invoke(cli.app, args).exit_code == 3


def test_skill_install(tmp_path: Path) -> None:
    codex.install(tmp_path)
    skill = tmp_path / "skills/recall/SKILL.md"
    assert skill.is_file()
    codex.install(tmp_path, remove=True)
    assert not skill.exists()


@pytest.mark.parametrize(
    "query", ["context on react", "vc lembra do react?", "context on preac"]
)
def test_distinct_neighbor(app: Records, query: str) -> None:
    codex.remember(app, codex.Note(title="Preact", text="UI", source="ADR"))
    result = runner.invoke(
        cli.app, ["recall", query, "--models", ".", "--explain", "--json"]
    )
    assert result.exit_code == 0
    assert not json.loads(result.stdout)["context"]
