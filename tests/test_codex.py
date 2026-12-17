import json
import sys
from pathlib import Path
from time import monotonic
from typing import Any

import pytest

from lore import codex
from lore.records import Records
from lore.storage import Conflict, Storage, initialize

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux Codex adapter")


def test_install(tmp_path: Path) -> None:
    hooks = tmp_path / "hooks.json"
    existing = {"hooks": [{"type": "command", "command": "example"}]}
    hooks.write_text(json.dumps({"hooks": {codex.EVENT: [existing]}}))
    codex.install(tmp_path)
    original = hooks.read_bytes()
    codex.install(tmp_path)
    assert hooks.read_bytes() == original
    first, second = json.loads(original)["hooks"][codex.EVENT]
    assert first == existing
    assert second["hooks"][0]["timeout"] == codex.HOOK_SECONDS
    skill = tmp_path / "skills" / "historiador" / "SKILL.md"
    skill.write_text("custom")
    with pytest.raises(Conflict):
        codex.install(tmp_path)
    assert skill.read_text() == "custom"


def test_authorization(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    initialize(Storage.LOCAL, None)
    records = Records.open(None)
    note = codex.remember(
        records, codex.Note(title="Fila", text="RabbitMQ", source="ADR-1")
    )
    assert note.metadata.visibility == "private"
    event = {"hook_event_name": codex.EVENT, "prompt": "fila", "cwd": str(repo)}
    calls: list[bool] = []

    def ensure(*args: object) -> dict[str, Any]:
        return {}

    def respond(project: Records, req: codex.daemon.Request) -> dict[str, Any]:
        calls.append(req.shared_only)
        return {"context": "texto"}

    monkeypatch.setattr(codex.daemon, "ensure", ensure)
    monkeypatch.setattr(codex.daemon, "call", respond)
    assert codex.context(event, monotonic() + 2) == {}
    assert not calls
    for scope in ("shared", "all"):
        codex.authorize(records, scope, tmp_path)
        assert (
            codex.context(event, monotonic() + 2)["hookSpecificOutput"]["hookEventName"]
            == codex.EVENT
        )
    assert calls == [True, False]
    codex.authorize(records, "off", None)
    assert not codex.context(event, monotonic() + 2)
    assert calls == [True, False]


def test_detach(tmp_path: Path) -> None:
    config = tmp_path / "hooks.json"
    before: dict[str, Any] = {"hooks": {codex.EVENT: [{"hooks": []}]}}
    config.write_text(json.dumps(before))
    codex.install(tmp_path)
    skill = tmp_path / "skills/historiador"
    (skill / "SKILL.md").write_text("custom")
    codex.install(tmp_path, remove=True)
    codex.install(tmp_path, remove=True)
    assert json.loads(config.read_bytes()) == before
    assert (skill / "SKILL.md").read_text() == "custom"
    assert not (skill / "agents/openai.yaml").exists()


def test_detach_preserves_other_installation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    codex.install(tmp_path)
    original = (tmp_path / "hooks.json").read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(sys, "executable", "/tmp/second python")
        codex.install(tmp_path)
        codex.install(tmp_path, remove=True)
    assert (tmp_path / "hooks.json").read_bytes() == original
    assert (tmp_path / "skills/historiador/SKILL.md").exists()
    codex.install(tmp_path, remove=True)
    assert not (tmp_path / "skills/historiador/SKILL.md").exists()
