from pathlib import Path
from time import monotonic
from typing import Any

import pytest

from lore import codex, daemon, engine
from lore import workspaces as ws
from lore.records import Records
from lore.storage import Conflict, Storage, initialize
from lore.vectors import Provider

pytest.importorskip("faiss")


def encode(texts: list[str]) -> list[list[float]]:
    return [[1.0, 0.0] if "retry" in t.casefold() else [0.0, 1.0] for t in texts]


model = Provider("ws-synthetic", 2, encode)


@pytest.fixture
def records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    repo = tmp_path / "app"
    repo.mkdir()
    monkeypatch.chdir(repo)
    initialize(Storage.LOCAL, "app")
    return Records.open(None)


def note(title: str, text: str) -> codex.Note:
    return codex.Note(title=title, text=text, source="ADR")


@pytest.mark.parametrize("choice", list(engine.Engine))
def test_scope_order_and_budget(records: Records, choice: engine.Engine) -> None:
    runtime = engine.Runtime(choice, model, model)
    engine.configure(records, choice)
    member = ws.join(records, "team", True)
    local = codex.remember(records, note("Retry policy", "Retry after 17 seconds."))
    team = ws.add(
        records,
        ws.Level.WORKSPACE,
        note("Retry cap", "Retry at most 8 times."),
        "cap",
        True,
    )
    ws.add(
        records,
        ws.Level.WORKSPACE,
        note("RETRY   POLICY", "Retry after 6 seconds."),
        None,
        True,
    )
    global_note = ws.add(
        records,
        ws.Level.GLOBAL,
        note("Retry format", "Retry reports in English."),
        None,
        True,
    )
    ws.add(
        records,
        ws.Level.GLOBAL,
        note("Fallback", "Retry at most 88 times."),
        "CAP",
        True,
    )
    target = ws.store(records, member, ws.Level.GLOBAL)
    codex.remember(target, note("Never", "Retry private hidden."))
    baseline = runtime.search(records, "retry", budget=1750, shared_only=False)
    assert baseline.delivered == [str(local.metadata.id)]

    def query(budget: int, shared: bool = False):
        return runtime.scoped(
            records,
            "retry",
            budget=budget,
            shared_only=shared,
            membership=ws.token(records),
        )

    full = query(1750)
    assert full.delivered == [str(m.metadata.id) for m in (local, team, global_note)]
    assert full.context.startswith(baseline.context)
    assert (
        '"scope":"workspace.team"' in full.context
        and '"scope":"global"' in full.context
    )
    assert (
        "hidden" not in full.context
        and "6 seconds" not in full.context
        and "88 times" not in full.context
    )
    assert "17 seconds" not in query(1750, True).context
    small = query(len(baseline.context.encode()) + 5)
    assert small.truncated and small.context == baseline.context
    assert len(full.context.encode()) <= 1750
    assert not runtime.scoped(
        records,
        "unrelated",
        budget=1750,
        shared_only=False,
        membership=ws.token(records),
    ).context
    target.shared.rename(target.shared.with_name("missing"))
    assert query(1750).context == baseline.context


def test_recheck_earlier_source_and_membership(records: Records) -> None:
    ws.join(records, "team", False)
    ws.add(
        records,
        ws.Level.WORKSPACE,
        note("Retries", "Retry after 17 seconds."),
        None,
        True,
    )
    local = codex.remember(records, note("Limit", "Retry at most twice."))
    source = records.private / f"{local.metadata.id}.md"
    calls = 0

    def change(texts: list[str]) -> list[list[float]]:
        nonlocal calls
        calls += 1
        if calls == 2:
            source.write_text(source.read_text().replace("twice", "once"))
        return encode(texts)

    engine.configure(records, engine.Engine.V2)
    runtime = engine.Runtime(engine.Engine.V2, model, Provider("q", 2, change))
    with pytest.raises(Conflict):
        runtime.scoped(
            records,
            "retry",
            shared_only=False,
            budget=1750,
            membership=ws.token(records),
        )
    old = ws.token(records)
    ws.leave(records)
    ws.join(records, "team", True)
    with pytest.raises(Conflict):
        runtime.scoped(records, "retry", shared_only=False, budget=1750, membership=old)


def test_legacy_and_codex_consent(
    records: Records, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = daemon.Request.model_validate(
        {"action": "recall", "query": "test", "deadline": monotonic() + 10}
    )
    assert old.membership is None
    observed: list[str | None] = []
    revoke = False

    def reply(r: Records, req: daemon.Request) -> dict[str, Any]:
        observed.append(req.membership)
        if revoke:
            ws.leave(r)
        return {"context": "evidence"}

    def ensure(*args: object) -> dict[str, Any]:
        return {}

    monkeypatch.setattr(daemon, "ensure", ensure)
    monkeypatch.setattr(daemon, "call", reply)

    def ask() -> dict[str, Any]:
        return codex.context(
            {"prompt": "retry", "cwd": str(Path.cwd()), "hook_event_name": codex.EVENT},
            monotonic() + 5,
        )

    codex.authorize(records, "all", tmp_path)
    ws.join(records, "team", False)
    assert ask() and observed[-1] is None
    codex.authorize(records, "shared", tmp_path, workspace=True)
    assert ask() and observed[-1] == ws.token(records)
    ws.leave(records)
    ws.join(records, "team", True)
    assert ask() and observed[-1] is None
    codex.authorize(records, "shared", tmp_path, workspace=True)
    revoke = True
    assert not ask()


@pytest.mark.parametrize("choice", list(engine.Engine))
def test_budget_cannot_invert_precedence(
    records: Records, choice: engine.Engine
) -> None:
    ws.join(records, "team", True)
    engine.configure(records, choice)
    runtime = engine.Runtime(choice, model, model)
    ws.add(
        records,
        ws.Level.WORKSPACE,
        note("Near", "Retry 7 times. " + "x" * 900),
        "limit",
        True,
    )
    ws.add(records, ws.Level.GLOBAL, note("Far", "Retry 2 times."), "limit", True)
    for budget in (500, 1750):
        output = runtime.scoped(
            records,
            "retry",
            budget=budget,
            shared_only=True,
            membership=ws.token(records),
        )
        assert "2 times" not in output.context
        assert "7 times" in output.context or output.truncated
        assert len(output.context.encode()) <= budget


def test_failed_scope_diagnostic(
    records: Records, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    runtime = engine.Runtime(engine.Engine.V1, model, model)
    ws.join(records, "team", False)
    member = ws.token(records)
    assert member
    codex.authorize(records, "all", records.private, workspace=True)
    monkeypatch.setattr(ws, "store", Mock(side_effect=OSError("secret")))
    result = runtime.scoped(
        records, "retry", shared_only=False, budget=1750, membership=member
    )
    assert result.workspace_error and result.truncated and not result.context
    monkeypatch.setattr(daemon, "ensure", Mock(return_value={}))
    monkeypatch.setattr(
        daemon,
        "call",
        Mock(return_value={"context": "", "truncated": True, "workspace_error": True}),
    )
    codex.context(
        {"cwd": str(Path.cwd()), "prompt": "retry", "hook_event_name": codex.EVENT},
        monotonic() + 2,
    )
    assert codex.explain_delivery(records)["diagnosis"] == "workspace_error"
