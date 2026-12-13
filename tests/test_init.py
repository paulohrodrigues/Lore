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
