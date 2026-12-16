"""Manage an isolated Linux installation from an inspected checkout using uv."""

import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
MARKER = "lore-managed-v1"


def target(prefix: Path, name: str) -> str | None:
    path = prefix / name
    if not path.is_symlink():
        if path.exists():
            raise ValueError("Destino ocupado")
        return None
    link = os.readlink(path)
    folder = prefix / link
    if (
        not re.fullmatch("release-[0-9a-f]{32}", link)
        or folder.is_symlink()
        or not folder.is_dir()
        or (folder / ".managed").is_symlink()
        or not (folder / ".managed").is_file()
        or (folder / ".managed").read_text() != link
    ):
        raise ValueError("Instalação redirecionada")
    return link


def point(prefix: Path, name: str, value: str) -> None:
    with TemporaryDirectory(dir=prefix) as temp:
        link = Path(temp) / name
        link.symlink_to(value)
        os.replace(link, prefix / name)


def verify(folder: Path) -> None:
    manifest = json.loads((folder / "release.json").read_text())
    if manifest["schema"] != 1 or not {"lore", "bin/lore"} <= manifest["files"].keys():
        raise ValueError("Versão de instalação desconhecida")
    for name, digest in manifest["files"].items():
        path = folder / name
        if (
            path.resolve() != path
            or not path.is_relative_to(folder)
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            raise ValueError("Arquivo divergente")
    subprocess.run([folder / "bin/lore", "--version"], check=True)


def prepare_models(
    python: Path, models: Path | None, offline: bool, v2: bool = False
) -> None:
    if v2:
        subprocess.run([python, "-I", "-c", "import llama_cpp"], check=True)
    if models:
        operation = "verify_variant" if offline else "provision"
        subprocess.run(
            [
                python,
                "-I",
                "-c",
                f"from lore.artifacts import {operation};from pathlib import Path;import sys;[{operation}(Path(sys.argv[1]),name) for name in sys.argv[2:]]",
                models,
                "bge-fp32",
                *(["gemma-q8"] if v2 else []),
            ],
            check=True,
        )


def stage(
    folder: Path, offline: bool, models: Path | None, *, v2: bool = False
) -> None:
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(folder), UV_MANAGED_PYTHON="1")
    args = [
        "uv",
        "sync",
        "--locked",
        "--no-editable",
        "--reinstall-package",
        "lore",
        "--no-dev",
        "--group",
        "native",
        "--python",
        "3.12",
    ]
    if v2:
        args.extend(["--group", "v2"])
        env.setdefault("CMAKE_BUILD_PARALLEL_LEVEL", "4")
    if offline:
        args.append("--offline")
    subprocess.run(args, cwd=ROOT, env=env, check=True)
    python = folder / "bin/python"
    (installed,) = folder.glob("lib/python*/site-packages/lore")
    source = ROOT / "src/lore"
    for original in source.rglob("*"):
        if (
            original.is_file()
            and original.suffix in (".py", ".md", ".yaml", ".json")
            and (installed / original.relative_to(source)).read_bytes()
            != original.read_bytes()
        ):
            raise ValueError("Pacote divergente do checkout")
    env["UV_PYTHON_INSTALL_DIR"] = subprocess.check_output(
        ["uv", "python", "dir"], cwd=ROOT, env=env, text=True
    ).strip()
    subprocess.run(
        [python, "-I", ROOT / "scripts/native_check.py"], check=True, env=env
    )
    prepare_models(python, models, offline, v2)
    launcher = folder / "lore"
    interpreter = shlex.quote(str(folder.parent / "current/bin/python"))
    launcher.write_text(f"""#!/bin/sh
exec {interpreter} -I -c 'from lore.cli import app; app(prog_name="lore")' "$@"
""")
    launcher.chmod(0o700)
    (folder / ".managed").write_text(folder.name)
    files = {"bin/lore": hashlib.sha256((folder / "bin/lore").read_bytes()).hexdigest()}
    files["lore"] = hashlib.sha256(launcher.read_bytes()).hexdigest()
    for script in (ROOT / "scripts/manage.py", ROOT / "install.sh"):
        shutil.copyfile(script, folder / script.name)
        files[script.name] = hashlib.sha256(script.read_bytes()).hexdigest()
    for path in folder.glob("lib/python*/site-packages/lore/**/*"):
        if path.is_file() and "__pycache__" not in path.parts:
            files[str(path.relative_to(folder))] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    packages = {}
    for dist in importlib.metadata.distributions(
        path=[str(p) for p in folder.glob("lib/python*/site-packages")]
    ):
        meta = dist.metadata
        license_text = (
            meta.get("License-Expression")
            or meta.get("License")
            or "verificar metadados"
        )
        packages[meta["Name"]] = {
            "version": dist.version,
            "license": license_text.splitlines()[0][:160],
        }
    (folder / "release.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "v2": v2,
                "packages": packages,
                "lock": hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
                "files": files,
            },
            indent=2,
        )
    )
    verify(folder)


def manage(
    prefix: Path,
    action: str,
    offline: bool = False,
    models: Path | None = None,
    *,
    v2: bool = False,
) -> None:
    if (
        sys.platform != "linux"
        or not prefix.is_absolute()
        or prefix.resolve() != prefix
    ):
        raise ValueError("Use um prefixo absoluto sem links no Linux")
    if not prefix.exists() and action == "install":
        prefix.mkdir(mode=0o700, parents=True)
    if (
        not prefix.is_dir()
        or prefix.stat().st_uid != os.getuid()
        or prefix.stat().st_mode & 0o077
    ):
        raise ValueError("Use diretório privado")
    descriptor = os.open(prefix, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        marker = prefix / ".lore"
        if action == "install" and not any(prefix.iterdir()):
            marker.write_text(MARKER)
        if marker.is_symlink() or not marker.is_file() or marker.read_text() != MARKER:
            raise ValueError("Prefixo não gerenciado")
        if models and models.resolve().is_relative_to(prefix):
            raise ValueError("Use cache externo ao prefixo")
        active = target(prefix, "current")
        previous = target(prefix, "backup")
        if action == "verify" and active:
            verify(prefix / active)
            return
        if action == "uninstall":
            for name in ("current", "backup"):
                (prefix / name).unlink(missing_ok=True)
            for link in {active, previous}:
                if link:
                    shutil.rmtree(prefix / link)
            return
        if (
            action in ("install", "update")
            and active
            and (prefix / active / "release.json").is_file()
        ):
            metadata = json.loads((prefix / active / "release.json").read_text())
            v2 = v2 or metadata.get("v2", False) is True
        if action == "install" and active:
            verify(prefix / active)
            prepare_models(prefix / active / "bin/python", models, offline, v2)
            return
        if not active and action != "install":
            raise ValueError("Instalação ausente")
        if action == "rollback":
            if not previous:
                raise ValueError("Backup ausente")
            verify(prefix / previous)
            point(prefix, "current", previous)
            if active:
                point(prefix, "backup", active)
            return
        if action not in ("install", "update"):
            raise ValueError("Operação inválida")
        release = "release-" + uuid4().hex
        folder = prefix / release
        folder.mkdir(mode=0o700)
        try:
            stage(folder, offline, models, v2=v2)
            if active:
                point(prefix, "backup", active)
            point(prefix, "current", release)
        finally:
            if target(prefix, "current") != release:
                shutil.rmtree(folder)
        if previous and previous != active:
            shutil.rmtree(prefix / previous)
    finally:
        os.close(descriptor)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["install", "update", "rollback", "uninstall", "verify"]
    )
    parser.add_argument("--prefix", type=Path, default=Path.home() / ".local/opt/lore")
    parser.add_argument("--models", type=Path)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument(
        "--v2",
        action="store_true",
        help="Include the optional local EmbeddingGemma backend alongside v1.",
    )
    args = parser.parse_args()
    manage(args.prefix, args.action, args.offline, args.models, v2=args.v2)
