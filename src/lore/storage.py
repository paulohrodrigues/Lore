"""Local project association. No remote access or changes to the code index."""

import hashlib
import json
import os
import subprocess
from enum import StrEnum
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from filelock import FileLock
from platformdirs import user_data_path

from lore.runtime import wait_seconds

BRANCH = "lore/memory"
REF = f"refs/heads/{BRANCH}"
MARKER = "lore-memory-v1"


class Storage(StrEnum):
    ORPHAN = "git-orphan"
    EXTERNAL = "git-external"
    LOCAL = "local"


class Conflict(Exception):
    pass


def git(root: Path, *args: str, data: str = "") -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1"
    )
    result = subprocess.run(
        ["git", "-c", f"core.hooksPath={os.devnull}", "-C", str(root), *args],
        input=data,
        capture_output=True,
        encoding="utf-8",
        env=env,
        timeout=wait_seconds.get(30),
        check=False,
    )
    if args[:2] == ("symbolic-ref", "-q") and result.returncode == 1:
        return ""
    if result.returncode:
        raise Conflict(
            f"Git recusou a operação {args[0]}. Confira o repositório e as permissões."
        )
    return result.stdout.removesuffix("\n")


def common_dir(root: Path) -> Path:
    return Path(
        git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    ).resolve()


def directory(path: Path) -> Path:
    if path.is_symlink() or path.is_junction():
        raise Conflict("Diretório de dados redirecionado.")
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def create_branch(repo: Path) -> None:
    # Plumbing creates a parentless commit without reading or updating any index.
    blob = git(repo, "hash-object", "-w", "--stdin", data=MARKER + "\n")
    tree = git(repo, "mktree", data=f"100644 blob {blob}\t.lore-memory\n")
    commit = git(
        repo,
        "-c",
        "user.name=Lore",
        "-c",
        "user.email=lore@localhost",
        "commit-tree",
        tree,
        "-m",
        "Initialize Lore memory",
    )
    git(repo, "update-ref", "--no-deref", REF, commit, "")


def orphan(repo: Path, target: Path, common: Path) -> None:
    if git(repo, "symbolic-ref", "-q", "--no-recurse", REF):
        raise Conflict("A referência de memória não pode ser simbólica.")
    listing = git(repo, "worktree", "list", "--porcelain", "-z").split("\0")
    if target.is_symlink() or target.is_junction():
        raise Conflict("Worktree redirecionado.")
    if not target.exists():
        if f"branch {REF}" in listing:
            raise Conflict("lore/memory já está em uso em outro worktree.")
        refs = git(
            repo, "for-each-ref", "--format=%(refname)", REF, "refs/remotes"
        ).splitlines()
        if REF not in refs:
            if any(r.endswith("/" + BRANCH) for r in refs):
                raise Conflict(
                    "Memória remota detectada. Associe a branch local antes de iniciar."
                )
            create_branch(repo)
    roots = git(repo, "rev-list", "--max-parents=0", REF).splitlines()
    if (
        len(roots) != 1
        or git(repo, "ls-tree", "--name-only", roots[0]) != ".lore-memory"
        or git(repo, "show", f"{roots[0]}:.lore-memory") != MARKER
        or git(repo, "show", f"{REF}:.lore-memory") != MARKER
    ):
        raise Conflict("Branch de memória desconhecida.")
    if not target.exists():
        git(repo, "worktree", "add", str(target), BRANCH)
    if (
        not (target / ".git").is_file()
        or common_dir(target) != common
        or git(target, "symbolic-ref", "HEAD") != REF
        or Path(git(target, "rev-parse", "--show-toplevel")).resolve() != target
    ):
        raise Conflict("Worktree de memória incompatível.")


def project_location() -> tuple[Path, Path, str, Path]:
    cwd = Path.cwd().resolve()
    if not any((p / ".git").exists() for p in (cwd, *cwd.parents)):
        repo = common = cwd
    else:
        repo = Path(git(cwd, "rev-parse", "--show-toplevel")).resolve()
        common = common_dir(repo)
    key = hashlib.sha256(os.fsencode(os.path.normcase(common))).hexdigest()
    home = user_data_path("lore", appauthor=False).resolve()
    trees = [repo]
    if common != repo:
        trees.extend(
            Path(item[9:]).resolve()
            for item in git(repo, "worktree", "list", "--porcelain", "-z").split("\0")
            if item.startswith("worktree ")
        )
    if any(home.is_relative_to(tree) for tree in trees) or home.is_relative_to(common):
        raise Conflict("O diretório de dados precisa ficar fora do projeto.")
    return repo, common, key, home


def initialize(mode: Storage | None, name: str | None) -> dict[str, str | int]:
    repo, common, key, home = project_location()
    if (
        common == repo
        and mode != Storage.LOCAL
        and (
            mode is not None or not (home / "projects" / key / "project.json").is_file()
        )
    ):
        raise Conflict("Fora de um projeto Git, use --storage local.")
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    base = directory(directory(home / "projects") / key)
    config = base / "project.json"
    with FileLock(str(base / "init.lock"), timeout=wait_seconds.get(5)):
        if config.is_symlink():
            raise Conflict("Configuração redirecionada.")
        current: dict[str, Any] = (
            json.loads(config.read_text(encoding="utf-8")) if config.exists() else {}
        )
        if config.exists():
            if current["schema_version"] != 1 or current["id"] != key:
                raise Conflict("Associação incompatível.")
            if (mode and mode != current["storage"]) or (
                name and name != current["project"]
            ):
                raise Conflict("Associação existente. Migração automática desativada.")
            mode, name = Storage(current["storage"]), current["project"]
        mode = mode or Storage.ORPHAN
        target = base / mode.value
        if mode == Storage.ORPHAN:
            orphan(repo, target, common)
        else:
            directory(target)
            if mode == Storage.EXTERNAL:
                if not (target / ".git").exists():
                    git(target, "init", "-b", "main")
                if common_dir(target) != target / ".git":
                    raise Conflict("Repositório externo incompatível.")
        memories = directory(target / "memories")
        private = directory(base / "private")
        indexes = directory(base / "indexes")
        result: dict[str, str | int] = {
            "schema_version": 1,
            "id": key,
            "project": name or repo.name,
            "storage": mode.value,
            "memories": str(memories),
            "private": str(private),
            "indexes": str(indexes),
        }
        if not current:
            with NamedTemporaryFile(
                mode="w", dir=base, encoding="utf-8", delete=False
            ) as output:
                temp = Path(output.name)
                json.dump(result, output, ensure_ascii=False)
            temp.replace(config)
        return result
