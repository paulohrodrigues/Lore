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


def test_auto_capture(project: Records, monkeypatch: pytest.MonkeyPatch) -> None:
    run = codex.auto_capture
    batch = json.dumps(NOTES[:2]).encode()
    event = {
        "session_id": "abc",
        "cwd": str(Path.cwd()),
        "hook_event_name": "Stop",
        "last_assistant_message": "raw transcript",
    }
    with pytest.raises(Conflict):
        run(project, "stage", "abc", batch)
    run(project, "on")

    def unavailable(*args: object) -> None:
        raise ConnectionError

    monkeypatch.setattr(codex.daemon, "ensure", unavailable)
    assert "auto-capture stage" in str(
        codex.context(dict(event, hook_event_name="SessionStart"), monotonic() + 2)
    )
    for _ in range(2):
        assert run(project, "stage", "abc", batch)["pending"] == 2
    with pytest.raises(ValueError):
        run(project, "stage", "abc", batch.replace(b"modal", b"password=redacted"))
    assert run(project, "flush", "other")["pending"] == 0
    assert not list(project.private.glob("*.md"))
    for _ in range(2):
        assert codex.context(event, monotonic() + 3) == {}
    assert len(list(project.private.glob("*.md"))) == 2
    assert run(project, "status", "abc")["pending"] == 0
    run(project, "stage", "abc", batch.replace(b"modal", b"another"))
    assert run(project, "flush", "abc")["pending"] == 1
    path = project.private.parent / "auto-capture.json"
    assert "raw transcript" not in path.read_text()
    codex.authorize(project, "off", None)
    assert not path.exists()
    codex.authorize(project, "all", project.private)
    assert not run(project, "status")["enabled"]


def test_compaction_retry_without_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "plain"
    root.mkdir()
    monkeypatch.chdir(root)
    initialize(Storage.LOCAL, None)
    project = Records.open(None)
    codex.authorize(project, "all", root)
    codex.checkpoints(project, "on")
    codex.auto_capture(project, "on")
    codex.auto_capture(project, "stage", "first", json.dumps(NOTES).encode())
    codex.auto_capture(project, "stage", "other", json.dumps(NOTES[:1]).encode())

    def send(name: str) -> dict[str, object]:
        return codex.context(
            {"session_id": "first", "cwd": str(root), "hook_event_name": name},
            monotonic() + 5,
        )

    publish = codex.publish

    def interrupt(path: Path, data: bytes) -> None:
        if list(project.private.glob("*.md")):
            raise OSError
        publish(path, data)

    with monkeypatch.context() as patch:
        patch.setattr(codex, "publish", interrupt)
        assert send("PreCompact") == {}
    assert len(list(project.private.glob("*.md"))) == 1
    assert codex.auto_capture(project, "status", "first")["pending"] == 3
    assert send("PreCompact") == {}
    assert codex.auto_capture(project, "status", "first")["pending"] == 0
    assert len(list(project.private.glob("*.md"))) == 3
    codex.auto_capture(
        project,
        "stage",
        "first",
        json.dumps(
            [dict(NOTES[0], title="Later", text="Later topic", source="ADR-42")]
        ).encode(),
    )
    with ThreadPoolExecutor(2) as workers:
        assert list(workers.map(send, ["Stop", "PreCompact", "PreCompact"])) == [
            {},
            {},
            {},
        ]
    assert codex.auto_capture(project, "status", "other")["pending"] == 1
    assert len(list(project.private.glob("*.md"))) == 4


def test_session_coverage(project: Records) -> None:
    from lore.coverage import audit

    prior = codex.remember(project, codex.Note.model_validate(NOTES[0]))
    codex.auto_capture(project, "on")
    codex.auto_capture(project, "stage", "x", json.dumps(NOTES[1:2]).encode())
    topics = json.dumps(
        [
            *NOTES,
            {"title": "Proposal", "source": "plan", "state": "open"},
            {"title": "Excluded", "source": "other", "state": "skipped"},
        ]
    ).encode()
    report = audit(project, "x", topics)
    assert report["coverage"] == 1 / 3
    assert report["indices"] == {"pending": [1], "missing": [2], "review": []}
    assert report["counts"] == dict.fromkeys(
        ["existing", "pending", "missing", "open", "skipped"], 1
    )
    assert audit(project, "y", topics)["counts"]["missing"] == 2
    assert audit(project, None, b"[]")["coverage"] is None
    multiline = dict(
        NOTES[2], title="Other", source="ADR-X", text="First line\nSecond line"
    )
    codex.remember(project, codex.Note.model_validate(multiline))
    assert audit(project, "x", json.dumps([multiline]).encode())["coverage"] == 1
    with pytest.raises(ValueError):
        audit(project, "x", json.dumps(NOTES * 2).encode())
    project.forget(prior.metadata.id, "obsolete", False)
    assert audit(project, "x", topics)["counts"]["review"] == 1
    codex.authorize(project, "shared", project.private)
    with pytest.raises(Conflict):
        audit(project, "x", topics)


def test_multi_source_decision_counts_once(project: Records) -> None:
    note = codex.draft(project, codex.Note.model_validate(NOTES[0]))
    meta = note.metadata.model_copy(update={"sources": ("PR #11", "ADR-A")})
    source = project.private.parent / "several.md"
    source.write_bytes(Memory(metadata=meta, body=note.body).render())
    project.capture(source, False)
    from lore.coverage import audit

    with pytest.raises(ValueError):
        audit(
            project,
            None,
            json.dumps([NOTES[0], dict(NOTES[0], source="ADR-A"), NOTES[1]]).encode(),
        )
    assert audit(project, None, json.dumps(NOTES[:2]).encode())["coverage"] == 0.5


def test_semantic_review_only(project: Records) -> None:
    from lore.overlap import compare
    from lore.vectors import Provider

    prior = codex.remember(project, codex.Note.model_validate(NOTES[0]))
    other = codex.remember(project, codex.Note.model_validate(NOTES[1]))

    def encode(texts: list[str]) -> list[list[int]]:
        return [[0, 1] if "Frete" in t else [1, 0] for t in texts]

    provider = Provider("test", 2, encode)
    payload = json.dumps(
        [
            dict(NOTES[0], text="Não criar no modal."),
            dict(NOTES[0], text="Cadastro sem sair da compra."),
        ]
    ).encode()
    rows = compare(project, payload, provider)
    assert len(rows) == 2
    for row in rows:
        assert row == [
            {
                "id": str(prior.metadata.id),
                "revision": prior.revision,
                "score": 1.0,
                "status": "review",
            }
        ]
    project.forget(prior.metadata.id, "outdated", False)
    assert compare(project, payload, provider) == [[], []]

    def revoke(texts: list[str]) -> list[list[int]]:
        codex.authorize(project, "off", None)
        return encode(texts)

    with pytest.raises(Conflict):
        compare(project, payload, Provider("test", 2, revoke))
    assert len(list(project.private.glob("*.md"))) == 2
    assert other.metadata.current(other.metadata.created_at)


def test_local_history(project: Records) -> None:
    from lore.history import import_history, inspect_history

    def commit(title: str) -> str:
        git(
            Path.cwd(),
            "-c",
            "user.name=Tester",
            "-c",
            "user.email=test@example.org",
            "commit",
            "--allow-empty",
            "-m",
            title,
        )
        return git(Path.cwd(), "rev-parse", "HEAD")

    first = commit("Modal for new inventory items")
    commit("password=hidden")
    commit("Contact private@example.org")
    (draft,) = inspect_history(project, 3)
    assert inspect_history(project, 50) == [draft]
    with pytest.raises(ValueError):
        inspect_history(project, 51)
    assert draft.source == f"git:{first}"
    assert not list(project.private.glob("*.md"))

    def payload(text: str, ref: str) -> bytes:
        return json.dumps(
            [{"title": draft.title, "text": text, "source": ref}]
        ).encode()

    with pytest.raises(Conflict):
        import_history(project, 3, payload(draft.text, draft.source))
    for ref in ["--help", "git:HEAD", "git:" + "a" * 40]:
        with pytest.raises(Conflict):
            import_history(project, 3, payload("Verified", ref))
    data = payload("Create items inside the purchase form.", draft.source)
    with pytest.raises(Conflict):
        import_history(project, 1, data)
    assert import_history(project, 3, data)[0]["status"] == "created"
    assert import_history(project, 3, data)[0]["status"] == "existing"
    git(Path.cwd(), "checkout", "--orphan", "other")
    commit("Unrelated")
    with pytest.raises(Conflict):
        import_history(project, 3, data)
    codex.authorize(project, "shared", project.private)
    with pytest.raises(Conflict):
        inspect_history(project, 3)


def test_pending_correction_after_adoption(project: Records) -> None:
    from lore import evolution

    run = codex.auto_capture
    run(project, "on")
    first = codex.remember(
        project,
        codex.Note(
            title="Welcome coupon", text="Expire after seven days.", source="SHOP-32"
        ),
    )
    edited = codex.Note(
        title="Welcome coupon",
        text="Expire after ten days.",
        source="SHOP-32 amendment",
    )
    run(project, "stage", "trial", json.dumps([edited.model_dump()]).encode())
    codex.context(
        {"session_id": "trial", "hook_event_name": "Stop", "cwd": str(Path.cwd())},
        monotonic() + 5,
    )
    assert run(project, "status", "trial")["pending"] == 1
    assert run(project, "status", "fresh")["pending"] == 0
    assert run(project, "flush", "trial")["results"] == [{"status": "review"}]
    assert evolution.updates(project) == []
    assert [m.metadata.id for _, m in project.validated_files()] == [first.metadata.id]
    new = codex.remember(project, edited)
    (change,) = evolution.updates(project)
    assert change.retire == (first.metadata.id,)
    preview = evolution.consolidate(project, change)
    assert edited.text in preview["sources"][str(new.metadata.id)]
    assert (
        evolution.consolidate(project, change, approve=preview["review"])["status"]
        == "applied"
    )
    result = run(project, "flush", "trial")
    assert result["pending"] == 0
    assert result["results"] == [{"status": "existing", "id": str(new.metadata.id)}]
    assert {
        m.metadata.id
        for _, m in project.validated_files()
        if m.metadata.status == "active"
    } == {new.metadata.id}
    assert not list(project.shared.glob("*.md"))
