import json
from pathlib import Path
from time import monotonic

import pytest

from lore import codex
from lore.memory import Memory
from lore.records import Records
from lore.storage import Conflict, Storage, git, initialize


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    repo = tmp_path / "shop"
    repo.mkdir()
    monkeypatch.chdir(repo)
    git(repo, "init")
    initialize(Storage.LOCAL, None)
    records = Records.open(None)
    codex.authorize(records, "all", tmp_path)
    return records


NOTES = [
    {"title": "Item", "text": "Criar no modal da compra.", "source": "PR #11"},
    {
        "title": "Frete",
        "text": "Explicar as quatro opções de rateio.",
        "source": "PR #12",
    },
    {"title": "Estoque", "text": "Cancelar por lote com motivo.", "source": "PR #13"},
]


def test_session_retry_and_review(project: Records) -> None:
    prior = codex.remember(project, codex.Note.model_validate(NOTES[-1]))
    payload = json.dumps(NOTES).encode()
    result = codex.remember_batch(project, payload)
    assert [r["status"] for r in result] == ["created", "created", "existing"]
    assert result[-1]["id"] == str(prior.metadata.id)
    assert codex.remember_batch(project, payload) == [
        dict(r, status="existing") for r in result
    ]
    project.forget(prior.metadata.id, "obsolete", False)
    changed = [
        dict(NOTES[0], text="different"),
        dict(NOTES[1], source="other"),
        NOTES[2],
    ]
    assert (
        codex.remember_batch(project, json.dumps(changed).encode())
        == [{"status": "review"}] * 3
    )
    assert len(list(project.private.glob("*.md"))) == 3
    assert not list(project.shared.glob("*.md"))


def test_preflight_and_grants(project: Records) -> None:
    for entries in ([], NOTES * 17, [*NOTES, dict(NOTES[0], text="password=invalid")]):
        with pytest.raises(ValueError):
            codex.remember_batch(project, json.dumps(entries).encode())
    assert not list(project.private.glob("*.md"))
    codex.checkpoints(project, "on")
    codex.authorize(project, "shared", project.private)
    assert not (project.private.parent / "checkpoints.json").exists()
    with pytest.raises(Conflict):
        codex.remember_batch(project, json.dumps(NOTES).encode())
    with pytest.raises(Conflict):
        codex.checkpoints(project, "on")


def test_session_hooks(project: Records) -> None:
    repo = Path.cwd()
    event = {
        "cwd": str(repo),
        "session_id": "private-session",
        "last_assistant_message": "private-text",
        "hook_event_name": "Stop",
    }
    path = project.private.parent / "checkpoints.json"
    assert codex.context(event, monotonic() + 2) == {}
    assert not path.exists()
    codex.checkpoints(project, "on")
    hashes: list[str] = []
    for name in ("Stop", "PreCompact"):
        git(
            repo,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "--allow-empty",
            "-m",
            "private-title",
        )
        hashes.append(git(repo, "rev-parse", "HEAD"))
        for _ in range(2):
            assert (
                codex.context(dict(event, hook_event_name=name), monotonic() + 2) == {}
            )
    assert "private" not in path.read_text()
    assert codex.checkpoints(project, "list", "private-session")["heads"] == hashes
    assert codex.checkpoints(project, "list", "other")["heads"] == []
    with pytest.raises(Conflict):
        codex.checkpoints(project, "list")
    for i in range(16):
        codex.checkpoints(project, "record", str(i))
    assert codex.checkpoints(project, "list", "private-session")["heads"] == []
    codex.checkpoints(project, "off")
    assert not path.exists()


def test_ambiguous_batch(project: Records) -> None:
    competing = [NOTES[0], dict(NOTES[0], text="Opposite choice")]
    assert (
        codex.remember_batch(project, json.dumps(competing).encode())
        == [{"status": "review"}] * 2
    )
    assert not list(project.private.glob("*.md"))
    codex.remember(project, codex.Note.model_validate(NOTES[0]))
    alias = [dict(NOTES[1], source="PR #11")]
    assert codex.remember_batch(project, json.dumps(alias).encode()) == [
        {"status": "review"}
    ]


def test_hypothesis_cannot_confirm_decision(project: Records) -> None:
    note = codex.Note.model_validate(NOTES[0])
    draft = codex.draft(project, note)
    meta = draft.metadata.model_copy(update={"claim_kind": "hypothesis"})
    source = project.private.parent / "hypothesis.md"
    source.write_bytes(Memory(metadata=meta, body=draft.body).render())
    project.capture(source, False)
    assert codex.remember_batch(project, json.dumps([NOTES[0]]).encode()) == [
        {"status": "review"}
    ]
    assert len(list(project.private.glob("*.md"))) == 1
