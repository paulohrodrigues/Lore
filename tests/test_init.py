import json
import subprocess
from pathlib import Path

import pytest


def git(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "app"
    root.mkdir()
    git(root, "init", "-b", "main")
    return root


def init(root: Path, *args: str, error: int = 0) -> dict[str, str]:
    result = subprocess.run(
        ["lore", "init", "--json", *args],
        cwd=root,
        text=True,
        check=False,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == error, result.stderr
    if error:
        assert result.stderr and not result.stdout
        return {}
    return json.loads(result.stdout)


def commit(root: Path) -> None:
    git(
        root,
        "-c",
        "user.name=test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-m",
        "test",
        "--allow-empty",
    )


def test_no_changes_to_user_work(repo: Path) -> None:
    file = repo / "code"
    file.write_text("initial")
    git(repo, "add", "code")
    commit(repo)
    file.write_text("staged")
    git(repo, "add", "code")
    file.write_text("working")
    (repo / "new").touch()
    index = repo / ".git/index"
    before = index.read_bytes(), git(repo, "rev-parse", "HEAD")
    data = init(repo, "--project", "app")
    memory = Path(data["memories"])
    assert memory.is_dir() and not memory.is_relative_to(repo)
    assert git(memory, "branch", "--show-current") == "lore/memory"
    assert len(git(memory, "rev-list", "--parents", "HEAD").split()) == 1
    assert git(memory, "ls-files", "--full-name", ":/") == ".lore-memory"
    assert init(repo) == data
    assert before == (index.read_bytes(), git(repo, "rev-parse", "HEAD"))
    assert git(repo, "branch", "--show-current") == "main"
    assert git(repo, "status", "--porcelain") == "MM code\n?? new"
    assert file.read_text() == "working"
    assert git(repo, "show", ":code") == "staged"
    assert not Path(data["private"]).is_relative_to(memory.parent)


def test_unborn(repo: Path) -> None:
    data = init(repo)
    assert init(repo) == data
    assert git(repo, "symbolic-ref", "HEAD") == "refs/heads/main"
    assert not (repo / ".git/index").exists()
    init(repo, "--storage", "local", error=5)
    init(repo, "--project", "other", error=5)


def test_worktrees_share_identity(repo: Path, tmp_path: Path) -> None:
    commit(repo)
    other = tmp_path / "feature"
    git(repo, "worktree", "add", "-b", "feature", str(other))
    assert init(repo) == init(other)


def test_unrelated_branch(repo: Path) -> None:
    commit(repo)
    git(repo, "branch", "lore/memory")
    init(repo, error=5)
    assert git(repo, "rev-parse", "lore/memory") == git(repo, "rev-parse", "main")


@pytest.mark.parametrize("mode", ["local", "git-external"])
def test_alternative_storage(repo: Path, mode: str) -> None:
    data = init(repo, "--storage", mode)
    assert data == init(repo)
    assert (Path(data["memories"]).parent / ".git").exists() == (mode == "git-external")
    assert git(repo, "branch") == ""


def test_non_git_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    folder = tmp_path / "notes"
    folder.mkdir()
    assert init(folder, "--storage", "local")["storage"] == "local"
    assert not list(folder.iterdir())
    assert init(folder)["storage"] == "local"


def test_dangling_symbolic_branch_never_updates_main(repo: Path) -> None:
    git(repo, "symbolic-ref", "refs/heads/lore/memory", "refs/heads/main")
    init(repo, error=5)
    assert git(repo, "symbolic-ref", "refs/heads/lore/memory") == "refs/heads/main"
    assert not (repo / ".git/refs/heads/main").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_reject_merged_history_on_reinit(repo: Path) -> None:
    commit(repo)
    worktree = Path(init(repo)["memories"]).parent
    git(
        worktree,
        "-c",
        "user.name=test",
        "-c",
        "user.email=test@example.org",
        "merge",
        "--allow-unrelated-histories",
        "-m",
        "unexpected merge",
        "main",
    )
    before = git(repo, "rev-parse", "lore/memory")
    init(repo, error=5)
    assert git(repo, "rev-parse", "lore/memory") == before


def test_init_remote_is_local_and_pinned(repo: Path, tmp_path: Path) -> None:
    remote = tmp_path / "not-created.git"
    data = init(repo, "--project", "api", "--remote", str(remote))
    assert data["remote"] == str(remote)
    assert data["storage"] == "git-external"
    assert not remote.exists() and not git(repo, "branch")
    assert init(repo, "--storage", "git-external", "--remote", str(remote)) == data
    init(repo, "--remote", "https://example.org/other.git", error=5)
    preview = json.loads(subprocess.check_output(["lore", "sync"], cwd=repo, text=True))
    assert preview["remote"] == str(remote)
    assert not remote.exists()
    git(tmp_path, "init", "--bare", str(remote))
    subprocess.run(["lore", "sync", "--pull"], cwd=repo, check=True)
    assert not git(remote, "for-each-ref")


@pytest.mark.parametrize(
    "args",
    [
        ["--storage", "local", "--remote", "https://example.org/notes.git"],
        ["--remote", "relative.git"],
        ["--remote", ""],
        ["--remote", "https://user:Confidential@example.org/a.git"],
        ["--remote", "https://example.org/a?token=Confidential"],
        ["--remote", "https://example.org:invalid/a"],
        ["--remote", "https://%/a.git"],
        ["--remote", "https://foo|bar/a"],
        ["--remote", "https://[::1]junk/a.git"],
    ],
)
def test_invalid_destination_before_init(
    repo: Path, tmp_path: Path, args: list[str]
) -> None:
    result = subprocess.run(
        ["lore", "init", *args], check=False, cwd=repo, text=True, capture_output=True
    )
    assert result.returncode == 2
    assert "Confidential" not in result.stderr and not result.stdout
    assert not (tmp_path / "data/lore/projects").exists()
    assert not git(repo, "branch")


@pytest.mark.parametrize(
    ("answers", "mode"), [("1", "git-orphan"), ("2\n", "git-external"), ("3", "local")]
)
def test_guided_storage(repo: Path, answers: str, mode: str) -> None:
    result = subprocess.run(
        ["lore", "init", "--interactive", "--json"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
        input=answers + "\n\n",
        timeout=15,
    )
    assert result.stdout.startswith("{")
    data = json.loads(result.stdout)
    assert data["project"] == "app" and data["storage"] == mode
    assert "remote" not in data
    assert "Storage [1-3]" in result.stderr
    assert ("Single-project" in result.stderr) == (mode == "git-external")


def test_guided_retry_and_abort(repo: Path, tmp_path: Path) -> None:
    command = ["lore", "init", "-i", "--json"]
    aborted = subprocess.run(
        command,
        check=False,
        cwd=repo,
        capture_output=True,
        text=True,
        input="2\nhttps://example.org/notes.git\n",
        timeout=15,
    )
    assert aborted.returncode != 0 and not aborted.stdout
    assert not (tmp_path / "data/lore/projects").exists()
    result = subprocess.run(
        command,
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
        input="9\n2\ninvalid\nhttps://example.org/notes.git\napi\n",
        timeout=15,
    )
    data = json.loads(result.stdout)
    assert (
        data["remote"] == "https://example.org/notes.git" and data["project"] == "api"
    )
    assert data["storage"] == "git-external"
    assert "Choose 1" in result.stderr and "credential-free" in result.stderr


def test_explicit_orphan_remote_and_guided_flags(repo: Path) -> None:
    url = "https://example.org/single.git"
    data = init(repo, "--storage", "git-orphan", "--project", "api", "--remote", url)
    assert data["storage"] == "git-orphan" and data["remote"] == url
    assert (
        init(
            repo,
            "--interactive",
            "--storage",
            "git-orphan",
            "--project",
            "api",
            "--remote",
            url,
        )
        == data
    )
    assert git(repo, "remote") == "" and git(repo, "branch", "--show-current") == "main"


def test_remote_ipv6(repo: Path) -> None:
    remote = "https://[::1]:8443/notes.git"
    assert init(repo, "--remote", remote)["remote"] == remote


def test_terminal_remote_is_not_echoed(repo: Path) -> None:
    import os
    import pty
    import select
    import time

    master, slave = pty.openpty()
    try:
        with subprocess.Popen(
            [
                "lore",
                "init",
                "-i",
                "--storage",
                "git-external",
                "--project",
                "api",
                "--json",
            ],
            cwd=repo,
            stdin=slave,
            stderr=slave,
            stdout=subprocess.PIPE,
            start_new_session=True,
        ) as process:
            try:
                output = b""
                deadline = time.monotonic() + 15
                for i, answer in enumerate(
                    [
                        b"https://user:Confidential@example.org/a.git",
                        b"https://example.org/a.git",
                    ],
                    1,
                ):
                    while output.count(b"[input hidden]") < i:
                        assert select.select(
                            [master], [], [], max(0, deadline - time.monotonic())
                        )[0]
                        output += os.read(master, 4096)
                    os.write(master, answer + b"\n")
                stdout, _ = process.communicate(timeout=10)
                assert process.returncode == 0
                assert b"Confidential" not in output + stdout
                assert json.loads(stdout)["remote"] == "https://example.org/a.git"
            finally:
                if process.poll() is None:
                    process.kill()
    finally:
        os.close(master)
        os.close(slave)
