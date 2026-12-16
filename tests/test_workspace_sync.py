import json
from pathlib import Path

import pytest

from lore import sync
from lore import workspaces as ws
from lore.codex import Note, draft, remember
from lore.memory import Memory
from lore.records import Records
from lore.storage import Conflict, Storage, git, initialize
from lore.workspace_sync import Target, synchronize


def create(
    root: Path, monkeypatch: pytest.MonkeyPatch, team: str, label: str = "app"
) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(root / "data"))
    repo = root / label
    repo.mkdir(parents=True)
    git(repo, "init", "-b", "main")
    monkeypatch.chdir(repo)
    initialize(Storage.EXTERNAL, label)
    r = Records.open(None)
    ws.join(r, team, True)
    return r


def share(r: Records, text: str) -> Memory:
    m = draft(r, Note(title="App", text=text, source="ADR"))
    path = r.shared / f"{m.metadata.id}.md"
    path.write_bytes(m.render().replace(b"visibility: private", b"visibility: shared"))
    return r.show(m.metadata.id)


def test_restore_and_isolate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    remote = tmp_path / "bare"
    remote.mkdir()
    git(remote, "init", "--bare")
    r = create(tmp_path / "one", monkeypatch, "blue")
    private = remember(r, Note(title="Private", text="PrivateOnly", source="hidden"))
    expected = {Target.PROJECT: share(r, "per project")}
    for level in ws.Level:
        expected[Target(level.value)] = ws.add(
            r, level, Note(title="Main", text=f"for {level}", source="ADR"), None, True
        )
    for target, note in expected.items():
        preview = synchronize(r, target, remote=str(remote))
        assert "PrivateOnly" not in str(preview)
        assert note.body.strip().splitlines()[-1] in str(preview["diff"])
        assert not git(remote, "for-each-ref", preview["ref"])
        synchronize(r, target, approve=preview["review"])
        assert list(
            sync.tree(
                remote,
                git(remote, "rev-parse", preview["ref"]),
                f"{sync.MARKER} {preview['ref']}",
            )
        ) == [f"{note.metadata.id}.md"]
    assert not git(remote, "for-each-ref", sync.REF)
    assert len(git(remote, "for-each-ref").splitlines()) == 3
    assert git(Path.cwd(), "status", "--porcelain") == ""
    assert (
        json.loads((r.private.parent / "sync.json").read_text())["project"] != r.project
    )
    with pytest.raises(Conflict):
        sync.sync(r, pull=True)
    with pytest.raises(Conflict):
        sync.bind(r, str(remote))
    with pytest.raises(Conflict):
        synchronize(r, Target.PROJECT, remote=str(tmp_path / "other"))
    copy = create(tmp_path / "two", monkeypatch, "blue")
    for target, note in expected.items():
        synchronize(copy, target, remote=str(remote))
        synchronize(copy, target, pull=True)
        store = (
            copy
            if target == Target.PROJECT
            else ws.store(copy, ws.require(copy), ws.Level(target.value))
        )
        assert store.show(note.metadata.id) == note
    with pytest.raises(FileNotFoundError):
        copy.show(private.metadata.id)
    other = create(tmp_path / "three", monkeypatch, "red")
    ref = synchronize(other, Target.PROJECT, remote=str(remote))["ref"]
    assert not synchronize(other, Target.PROJECT, pull=True)["commit"]
    wrong = "refs/heads/lore/workspaces/blue/projects/app"
    for sha in (wrong + "^", wrong):
        git(remote, "update-ref", ref, git(remote, "rev-parse", sha))
        with pytest.raises(Conflict):
            synchronize(other, Target.PROJECT, pull=True)
        assert not list(other.files())


def test_membership_revokes_pending_send(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    r = create(tmp_path / "one", monkeypatch, "alpha")
    remote = tmp_path / "missing"
    share(r, "old")
    preview = synchronize(r, Target.PROJECT, remote=str(remote))
    with pytest.raises(Conflict):
        synchronize(r, Target.PROJECT, approve=preview["review"])
    assert (r.private.parent / "sync-approved").is_file()
    ws.leave(r)
    ws.join(r, "alpha", True)
    remote.mkdir()
    git(remote, "init", "--bare")
    with pytest.raises(Conflict):
        synchronize(r, Target.PROJECT, resume=True)
    with pytest.raises(Conflict):
        synchronize(r, Target.PROJECT, approve=preview["review"])
    assert not git(remote, "for-each-ref")
    ws.leave(r)
    ws.join(r, "beta", False)
    with pytest.raises(Conflict):
        synchronize(r, Target.PROJECT, pull=True)


def test_same_file_conflict_keeps_local_and_remote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    remote = tmp_path / "bare"
    remote.mkdir()
    git(remote, "init", "--bare")
    a = create(tmp_path / "one", monkeypatch, "red")
    item = share(a, "Initial value")
    preview = synchronize(a, Target.PROJECT, remote=str(remote))
    synchronize(a, Target.PROJECT, approve=preview["review"])
    b = create(tmp_path / "two", monkeypatch, "red")
    synchronize(b, Target.PROJECT, remote=str(remote))
    synchronize(b, Target.PROJECT, pull=True)
    for record, value in ((a, "A"), (b, "B")):
        path = record.shared / f"{item.metadata.id}.md"
        path.write_text(path.read_text().replace("Initial value", value))
    synchronize(a, Target.PROJECT, approve=synchronize(a, Target.PROJECT)["review"])
    tip = git(remote, "rev-parse", preview["ref"])
    with pytest.raises(Conflict):
        synchronize(b, Target.PROJECT, approve=synchronize(b, Target.PROJECT)["review"])
    assert git(remote, "rev-parse", preview["ref"]) == tip
    assert b.show(item.metadata.id).body.endswith("B\n")


def test_project_label_ownership(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    one = create(tmp_path / "root", monkeypatch, "blue")
    remote = str(tmp_path / "bare")
    synchronize(one, Target.PROJECT, remote=remote)
    two = create(tmp_path / "another", monkeypatch, "blue")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "root/data"))
    initialize(Storage.EXTERNAL, "app")
    two = Records.open(None)
    ws.join(two, "blue", True)
    with pytest.raises(Conflict, match="already belongs"):
        synchronize(two, Target.PROJECT, remote=remote)
    assert not (two.private.parent / "sync.json").exists()
    with pytest.raises(Conflict):
        synchronize(two, Target.PROJECT, pull=True)
    ws.leave(two)
    ws.join(two, "red", True)
    assert synchronize(two, Target.PROJECT, remote=remote)["ref"].endswith(
        "/red/projects/app"
    )
