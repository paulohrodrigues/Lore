"""User-level onboarding for the default managed Linux installation."""

import json
import os
import re
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from urllib.request import urlopen

from lore import artifacts, codex, engine
from lore.records import check_path, read_bytes
from lore.storage import Conflict


def models() -> Path:
    return Path.home() / ".cache/lore/models"


def prefix() -> Path:
    return Path.home() / ".local/opt/lore"


def launcher() -> Path:
    return Path.home() / ".local/bin/lore"


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def managed() -> Path:
    root = prefix()
    check_path(root)
    active = root / "current"
    if (
        sys.platform != "linux"
        or Path(sys.prefix) != active
        or not active.is_symlink()
        or not re.fullmatch("release-[0-9a-f]{32}", os.readlink(active))
        or (root / os.readlink(active)).is_symlink()
        or root.stat().st_uid != os.getuid()
        or root.stat().st_mode & 0o077
        or read_bytes(root / ".lore") != b"lore-managed-v1"
    ):
        raise Conflict("Run the managed launcher at ~/.local/opt/lore/current/lore.")
    return active


def defaults() -> engine.Engine | None:
    path = prefix() / "setup.json"
    if Path(sys.prefix) != prefix() / "current" or not path.exists():
        return None
    managed()
    return engine.Engine(json.loads(read_bytes(path))["engine"])


def variant(choice: engine.Engine) -> str:
    return "gemma-q8" if choice == engine.Engine.V2 else "bge-fp32"


def check_cache(choice: engine.Engine) -> None:
    name = variant(choice)
    for file in artifacts.inputs(name):
        path = models() / artifacts.VARIANTS[name][0] / file
        check_path(path)
        if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
            raise Conflict("Use independent regular files in the model cache.")


def configure(choice: engine.Engine, integration: bool) -> None:
    managed()
    check_cache(choice)
    artifacts.provision(models(), variant(choice))
    if integration:
        codex.install(codex_home())
    codex.atomic(prefix() / "setup.json", json.dumps({"engine": choice}).encode())


def manager(action: str) -> None:
    active = managed()
    subprocess.run(
        [sys.executable, "-I", active / "manage.py", action, "--prefix", prefix()],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def diagnose() -> dict[str, object]:
    manager("verify")
    choice = defaults()
    if choice:
        check_cache(choice)
    size = artifacts.verify_variant(models(), variant(choice)) if choice else None
    on_path = shutil.which("lore")
    accessible = bool(on_path and Path(on_path).samefile(managed() / "lore"))
    return {
        "ok": accessible,
        "version": version("lore"),
        "on_path": accessible,
        "engine": choice,
        "verified_model_bytes": size,
        "setup_required": choice is None,
    }


def update() -> bool:
    active = managed()
    manager("verify")
    with urlopen(
        "https://api.github.com/repos/paulohrodrigues/Lore/releases/latest", timeout=30
    ) as response:
        tag = str(json.load(response)["tag_name"])
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise Conflict("Unexpected release tag.")
    if tuple(map(int, tag[1:].split("."))) <= tuple(
        map(int, version("lore").split("."))
    ):
        return False
    subprocess.run(["/bin/sh", active / "install.sh", "--update", tag], check=True)
    return True


def remove() -> None:
    check_path(launcher().parent)
    manager("verify")
    codex.install(codex_home(), remove=True)
    manager("uninstall")
    link = launcher()
    if link.is_symlink() and os.readlink(link) == str(prefix() / "current/lore"):
        link.unlink()
    (prefix() / "setup.json").unlink(missing_ok=True)
