import json
import os
import sys
from pathlib import Path
from time import monotonic
from typing import Any
from unittest.mock import Mock

import pytest

from lore import codex, daemon
from lore.records import Records
from lore.storage import Storage, initialize

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux Codex hook")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "app"
    root.mkdir()
    monkeypatch.chdir(root)
    initialize(Storage.LOCAL, None)
    records = Records.open(None)
    codex.authorize(records, "shared", tmp_path)
    return records


def hook(event: str = codex.EVENT, prompt: str = "SECRET question") -> dict[str, Any]:
    return codex.context(
        {"hook_event_name": event, "cwd": os.getcwd(), "prompt": prompt},
        monotonic() + codex.COLD_SECONDS,
    )


def test_upgrade(tmp_path: Path) -> None:
    codex.install(tmp_path)
    path = tmp_path / "hooks.json"
    fresh = json.loads(path.read_text())
    assert (
        fresh["hooks"][codex.START][0]["hooks"][0]["timeout"] > codex.COLD_SECONDS + 1
    )
    old = fresh["hooks"][codex.EVENT][0]
    old["hooks"][0]["timeout"] = 2
    extra = {"hooks": [{"command": "custom", "type": "command"}]}
    former = {"hooks": {codex.EVENT: [extra, old], codex.START: [extra]}}
    path.write_text(json.dumps(former))
    codex.install(tmp_path)
    installed = path.read_bytes()
    codex.install(tmp_path)
    assert path.read_bytes() == installed
    for event in (codex.START, codex.EVENT):
        entries = json.loads(installed)["hooks"][event]
        assert len(entries) == 2 and entries[0] == extra
        assert entries[1]["hooks"][0]["timeout"] == codex.HOOK_SECONDS
    codex.install(tmp_path, remove=True)
    assert json.loads(path.read_text()) == {
        "hooks": {codex.EVENT: [extra], codex.START: [extra]}
    }


def test_session_start(project: Records, monkeypatch: pytest.MonkeyPatch) -> None:
    ensure = Mock(return_value={"loaded_engine": None})
    call = Mock(return_value={"loaded_engine": "v1", "context": "SECRET evidence"})
    monkeypatch.setattr(daemon, "ensure", ensure)
    monkeypatch.setattr(daemon, "call", call)
    assert codex.hook_status(project) == {codex.START: None, codex.EVENT: None}
    answer = hook(codex.START)
    assert answer["hookSpecificOutput"]["hookEventName"] == codex.START
    assert "codex-recall" in str(answer) and "SECRET" not in str(answer)
    req = call.call_args.args[1]
    assert req.action == "warmup" and not req.query
    assert codex.hook_status(project)[codex.START]["state"] == "cold"
    ensure.return_value = {"loaded_engine": "v1"}
    assert hook(codex.START) == answer
    assert call.call_count == 1
    assert codex.hook_status(project)[codex.START]["state"] == "warm"
    codex.authorize(project, "off", None)
    assert hook(codex.START) == {} and hook() == {}
    assert ensure.call_count == 2
    assert codex.hook_status(project)[codex.START]["outcome"] == "denied"


@pytest.mark.parametrize("warm", [False, True])
def test_deadline_and_retry(
    project: Records, monkeypatch: pytest.MonkeyPatch, warm: bool
) -> None:
    monkeypatch.setattr(
        daemon, "ensure", Mock(return_value={"loaded_engine": "v1" if warm else None})
    )
    requests: list[daemon.Request] = []

    def respond(records: Records, request: daemon.Request) -> dict[str, Any]:
        requests.append(request)
        if len(requests) == 1:
            raise ConnectionResetError
        return {"context": "SECRET evidence"}

    monkeypatch.setattr(daemon, "call", respond)
    start = monotonic()
    assert "SECRET evidence" in str(hook())
    assert len(requests) == 2 and requests[0] == requests[1]
    req = requests[0]
    assert req.query == "SECRET question" and req.shared_only and req.budget == 1750
    assert req.deadline - start == pytest.approx(
        codex.WARM_SECONDS if warm else codex.COLD_SECONDS, abs=0.3
    )
    status = codex.hook_status(project)
    assert "SECRET" not in str(status)
    assert (
        status[codex.EVENT]["retried"] and status[codex.EVENT]["outcome"] == "emitted"
    )
    assert (
        project.private.parent / "hook-UserPromptSubmit.json"
    ).stat().st_mode & 0o077 == 0


def test_retry_checks_grant(project: Records, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(daemon, "ensure", Mock(return_value={}))

    def fail(records: Records, req: daemon.Request) -> None:
        codex.authorize(records, "off", None)
        raise ConnectionResetError

    call = Mock(side_effect=fail)
    monkeypatch.setattr(daemon, "call", call)
    assert hook() == {} and call.call_count == 1
    assert not codex.hook_status(project)[codex.EVENT]["retried"]
    assert codex.hook_status(project)[codex.EVENT]["outcome"] == "denied"


def test_fail_open(project: Records, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(daemon, "ensure", Mock(return_value={}))
    for error, outcome, count in [
        (TimeoutError(), "timeout", 1),
        (ValueError("SECRET exception"), "error", 1),
        (BrokenPipeError(), "error", 2),
        (None, "empty", 1),
    ]:
        call = Mock(side_effect=error, return_value={"context": ""})
        monkeypatch.setattr(daemon, "call", call)
        assert hook() == {} and call.call_count == count
        status = codex.hook_status(project)
        assert status[codex.EVENT]["outcome"] == outcome
        assert "SECRET" not in str(status)
    assert hook(prompt="z" * 2049) == {}
    assert codex.hook_status(project)[codex.EVENT]["outcome"] == "too_long"
    monkeypatch.setattr(codex, "atomic", Mock(side_effect=OSError()))
    monkeypatch.setattr(daemon, "call", Mock(return_value={"context": "evidence"}))
    assert "evidence" in str(hook())


def test_warmup_revocation(project: Records, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(daemon, "ensure", Mock(return_value={}))

    def warm(records: Records, req: daemon.Request) -> dict[str, Any]:
        codex.authorize(records, "off", None)
        return {"loaded_engine": "v1"}

    monkeypatch.setattr(daemon, "call", warm)
    assert hook(codex.START) == {}
    assert codex.hook_status(project)[codex.START]["outcome"] == "denied"


def test_redacted_diagnosis(project: Records, monkeypatch: pytest.MonkeyPatch) -> None:
    assert codex.explain_delivery(project)["diagnosis"] == "no_prompt_report"
    monkeypatch.setattr(daemon, "ensure", Mock(return_value={}))
    for error, context, limited, reason in [
        (None, "", False, "empty"),
        (None, "SECRET", True, "budget"),
        (None, "", True, "budget"),
        (None, "SECRET", False, "emitted"),
        (TimeoutError("SECRET"), "", False, "timeout"),
        (ValueError("SECRET"), "", False, "error"),
    ]:
        monkeypatch.setattr(
            daemon,
            "call",
            Mock(
                side_effect=error,
                return_value={
                    "context": context,
                    "truncated": limited,
                    "workspace_error": False,
                    "ids": ["SECRET"],
                },
            ),
        )
        hook()
        report = codex.explain_delivery(project)
        assert report["diagnosis"] == reason and report["model_use"] == "unknown"
        assert "SECRET" not in json.dumps(report)
        assert report["last_prompt"]["stage"] == (
            "delivery" if context else "retrieval"
        )
    codex.authorize(project, "off", None)
    assert codex.explain_delivery(project) == {
        "access": "off",
        "diagnosis": "denied",
        "model_use": "unknown",
    }


def test_lazy_start_is_project_local(
    project: Records, monkeypatch: pytest.MonkeyPatch
) -> None:
    from typer.testing import CliRunner

    from lore.cli import app

    runner = CliRunner()
    assert json.loads(runner.invoke(app, ["resources"]).stdout) == {
        "idle": 300,
        "lazy": False,
    }
    assert runner.invoke(app, ["resources", "--idle", "0"]).exit_code != 0
    assert runner.invoke(app, ["resources", "--idle", "15", "--lazy"]).exit_code == 0
    ensure = Mock(return_value={})
    monkeypatch.setattr(daemon, "ensure", ensure)
    monkeypatch.setattr(daemon, "call", Mock(return_value={"context": "evidence"}))
    assert "codex-recall" in str(hook(codex.START))
    assert codex.hook_status(project)[codex.START]["outcome"] == "deferred"
    ensure.assert_not_called()
    assert "evidence" in str(hook())
    assert ensure.call_args.args[2] == 15
    assert json.loads(runner.invoke(app, ["resources", "--warmup"]).stdout) == {
        "idle": 15,
        "lazy": False,
    }
    other = Path.cwd().parent / "other"
    other.mkdir()
    monkeypatch.chdir(other)
    initialize(Storage.LOCAL, None)
    assert daemon.resources(Records.open(None)) == daemon.Resources()
