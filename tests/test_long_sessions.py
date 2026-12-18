"""Synthetic Codex lifecycle stress cases. No external accounts or models."""

import json
from pathlib import Path
from time import monotonic

import pytest

from lore import codex
from lore.coverage import audit
from lore.records import Records
from lore.storage import Conflict, Storage, initialize


def test_long_sessions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    projects: list[tuple[Path, Records, list[dict[str, str]]]] = []
    for shop in ("inventory", "payments"):
        root = tmp_path / shop
        root.mkdir()
        monkeypatch.chdir(root)
        initialize(Storage.LOCAL, None)
        records = Records.open(None)
        codex.authorize(records, "all", tmp_path)
        codex.auto_capture(records, "on")
        projects.append((root, records, []))

    for turn in range(120):
        for root, records, expected in projects:
            monkeypatch.chdir(root)
            thread = f"thread-{turn % 3}"
            # Every fourth turn is an unresolved question. Never stage it.
            if turn % 4 != 3:
                note = {
                    "title": f"{root.name} {turn}",
                    "text": f"Set {root.name} threshold {turn} in region {turn}.",
                    "source": f"ADR-{turn}",
                }
                expected.append(note)
                for _ in range(2):
                    codex.auto_capture(
                        records, "stage", thread, json.dumps([note]).encode()
                    )
            event = {
                "session_id": thread,
                "cwd": str(root),
                "last_assistant_message": "Maybe replace everything?",
            }
            # Simulate missing Stops and delivery of duplicate compaction events.
            if turn % 10 in (7, 8, 9):
                for _ in range(2):
                    codex.context(
                        dict(event, hook_event_name="PreCompact"), monotonic() + 5
                    )
            elif turn % 5 == 0:
                codex.context(dict(event, hook_event_name="Stop"), monotonic() + 5)

    for root, records, expected in projects:
        monkeypatch.chdir(root)
        reopened = Records.open(None)
        assert audit(reopened, None, json.dumps(expected).encode())["counts"] == {
            "existing": 90
        }
        assert len(list(records.private.glob("*.md"))) == 90
        assert not list(records.shared.glob("*.md"))
        assert all(
            root.name in m.body and "Maybe" not in m.body
            for _, m in reopened.validated_files()
        )
        for i in range(3):
            assert not codex.auto_capture(records, "status", f"thread-{i}")["pending"]


def test_no_silent_eviction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "app"
    root.mkdir()
    monkeypatch.chdir(root)
    initialize(Storage.LOCAL, None)
    records = Records.open(None)
    codex.authorize(records, "all", tmp_path)
    run = codex.auto_capture
    run(records, "on")
    payload = b'[{"title":"Stock","text":"Require a reason","source":"ADR-1"}]'
    for i in range(32):
        run(records, "stage", str(i), payload)
    with pytest.raises(Conflict):
        run(records, "stage", "extra", payload)
    assert run(records, "status", "0")["pending"] == 1
    run(records, "flush", "0")
    assert run(records, "stage", "extra", payload)["pending"] == 1
