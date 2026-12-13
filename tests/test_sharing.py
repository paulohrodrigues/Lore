from pathlib import Path

import pytest

from lore.codex import Note, remember
from lore.index import search
from lore.records import Records
from lore.storage import REF, Conflict, Storage, git, initialize
from lore.sync import bind, sync


def project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, mode: Storage
) -> Records:
    root = tmp_path / name
    root.mkdir()
    git(root, "init", "-b", "main")
    monkeypatch.chdir(root)
    initialize(mode, "loja")
    return Records.open(None)


def share(records: Records, title: str, text: str) -> Path:
    item = remember(records, Note(title=title, text=text, source="ADR-1"))
    source = records.private / f"{item.metadata.id}.md"
    path = records.shared / source.name
    path.write_bytes(
        source.read_bytes().replace(b"visibility: private", b"visibility: shared")
    )
    source.unlink()
    return path


def send(records: Records) -> None:
    sync(records, approve=sync(records)["review"])


@pytest.mark.parametrize("mode", [Storage.ORPHAN, Storage.EXTERNAL])
def test_convergence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: Storage
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    remote = tmp_path / "bare"
    remote.mkdir()
    git(remote, "init", "--bare")
    a = project(tmp_path, monkeypatch, "a", mode)
    b = project(tmp_path, monkeypatch, "b", mode)
    for records in (a, b):
        bind(records, str(remote))
    remember(a, Note(title="Confidencial", text="DoNotShare", source="ADR-1"))
    path = share(a, "Broker", "RabbitMQ")
    token = sync(a)["review"]
    path.write_bytes(path.read_bytes() + b"changed\n")
    with pytest.raises(Conflict):
        sync(a, approve=token)
    share(b, "Storage", "SQLite")
    send(a)
    send(b)
    sync(a, pull=True)
    assert search(a, "SQLite", 5) and search(b, "RabbitMQ", 5)
    assert git(a.shared.parent, "rev-parse", "HEAD") == git(
        b.shared.parent, "rev-parse", "HEAD"
    )
    assert Records.open(None) == b
    path.write_bytes(path.read_bytes() + b"first\n")
    peer = b.shared / path.name
    peer.write_bytes(peer.read_bytes() + b"second\n")
    send(a)
    with pytest.raises(Conflict, match="Conflito"):
        send(b)
    assert "second" in peer.read_text()
    peer.write_bytes(path.read_bytes())
    sync(b, pull=True)
    conflict = share(b, "Broker", "Kafka")
    with pytest.raises(Conflict, match="vigentes"):
        send(b)
    b.forget(
        b.from_file(conflict, conflict.read_bytes()).metadata.id, "Duplicado", True
    )
    token = sync(b)["review"]
    backup = remote.rename(tmp_path / "offline")
    with pytest.raises(Conflict):
        sync(b, approve=token)
    backup.rename(remote)
    sync(b, resume=True)
    sync(a, pull=True)
    assert git(a.shared.parent, "rev-parse", "HEAD") == git(
        b.shared.parent, "rev-parse", "HEAD"
    )
    assert git(remote, "for-each-ref", "--format=%(refname)") == REF
    history = git(remote, "log", "--all", "--patch")
    assert "DoNotShare" not in history and "visibility: private" not in history
    assert git(tmp_path / "a", "symbolic-ref", "HEAD") == "refs/heads/main"


def test_privacy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    a = project(tmp_path, monkeypatch, "a", Storage.EXTERNAL)
    bind(a, str(tmp_path / "bare"))
    private = remember(a, Note(title="Privado", text="Privado", source="ADR-1"))
    path = share(a, "Broker", "RabbitMQ")
    body = path.read_bytes()
    path.write_bytes(body + str(private.metadata.id).encode())
    with pytest.raises(Conflict):
        sync(a)
    path.write_bytes(body + b"password: example")
    with pytest.raises(ValueError):
        sync(a)


def test_git_guards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    remote = tmp_path / "bare"
    remote.mkdir()
    git(remote, "init", "--bare")
    a = project(tmp_path, monkeypatch, "a", Storage.ORPHAN)
    bind(a, str(remote))
    private = remember(a, Note(title="Privado", text="Reservado", source="ADR-1"))
    path = share(a, "Broker", "Kafka")
    body = path.read_bytes()
    path.write_bytes(
        body.replace(b"---\n", f"---\n# {private.metadata.id}\n".encode(), 1)
    )
    with pytest.raises(Conflict):
        sync(a)
    path.write_bytes(body)
    root = a.shared.parent
    git(root, "symbolic-ref", "refs/lore/synchronized", "refs/heads/main")
    with pytest.raises(Conflict, match="simbólica"):
        send(a)
    git(root, "symbolic-ref", "--delete", "refs/lore/synchronized")
    assert not git(root, "for-each-ref", "refs/heads/main")
    with monkeypatch.context() as patch:
        patch.setenv("HOME", str(tmp_path))
        git(
            root,
            "config",
            "--global",
            "url." + str(tmp_path / "other") + ".pushInsteadOf",
            str(remote),
        )
        with pytest.raises(Conflict, match="reescrito"):
            send(a)
    assert not git(remote, "for-each-ref")


def test_repair_index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from lore import sync as sharing

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    remote = tmp_path / "bare"
    remote.mkdir()
    git(remote, "init", "--bare")
    a = project(tmp_path, monkeypatch, "a", Storage.ORPHAN)
    bind(a, str(remote))
    share(a, "Broker", "Kafka")

    def crash(root: Path, *args: str, data: str = "") -> str:
        if args[0] == "read-tree":
            raise InterruptedError
        return git(root, *args, data=data)

    with monkeypatch.context() as patch:
        patch.setattr(sharing, "git", crash)
        with pytest.raises(InterruptedError):
            send(a)
    assert sync(a, resume=True)["recovered"]
    from lore.diagnostics import stats

    assert stats(a)["index"] == "ready"
    assert not git(a.shared.parent, "status", "--porcelain")


def test_bound_path_and_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    records = project(tmp_path, monkeypatch, "a", Storage.EXTERNAL)
    a, b = tmp_path / "ra", tmp_path / "rb"
    for repo in (a, b):
        repo.mkdir()
        git(repo, "init", "--bare")
    link = tmp_path / "link"
    link.symlink_to(a)
    bind(records, str(link))
    private = remember(records, Note(title="Privado", text="A", source="A"))
    path = share(records, "Broker", "Kafka")
    for name in (f"note-{private.metadata.id}.md", "ghp_abcdefghijklmnop.md"):
        moved = path.rename(path.with_name(name))
        with pytest.raises(Conflict):
            sync(records)
        moved.rename(path)
    token = sync(records)["review"]
    link.unlink()
    link.symlink_to(b)
    sync(records, approve=token)
    assert not git(b, "for-each-ref")
    assert git(a, "for-each-ref")
