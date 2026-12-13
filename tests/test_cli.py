import json
import sqlite3
import subprocess
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

import pytest
from filelock import FileLock
from typer.testing import CliRunner

from lore.cli import app
from lore.runtime import wait_seconds


@pytest.mark.parametrize("args", [[], ["--help"], ["--version"], ["invalid"]])
def test_installed_cli(tmp_path: Path, args: list[str]) -> None:
    result = subprocess.run(
        ["lore", *args],
        check=False,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )
    if args == ["invalid"]:
        assert result.returncode == 2
        assert "invalid" in result.stderr
    else:
        assert result.returncode == 0, result.stderr
        if args == ["--version"]:
            assert result.stdout.strip() == f"lore {version('lore')}"
        else:
            assert "Lore" in result.stdout
            assert "--version" in result.stdout
    assert not list(tmp_path.iterdir())


def test_wait_limit_and_private_diagnostics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "private-project"
    root.mkdir()
    monkeypatch.chdir(root)
    runner = CliRunner()
    config = json.loads(
        runner.invoke(app, ["init", "--storage", "local", "--json"]).stdout
    )
    indexes = Path(config["indexes"])
    args = ["--timeout", "1", "--verbose", "search", "confidential-query", "--json"]
    with FileLock(indexes.parent / "records.lock", timeout=1):
        busy = runner.invoke(app, args)
    assert busy.exit_code == 4 and not busy.stdout
    assert "esgotado" in busy.stderr
    assert wait_seconds.get(5) == 5
    ok = runner.invoke(app, args)
    assert ok.exit_code == 0 and json.loads(ok.stdout)["results"] == []
    with closing(sqlite3.connect(indexes / "metadata.sqlite")) as db:
        db.execute("BEGIN IMMEDIATE")
        locked = runner.invoke(app, args)
    assert locked.exit_code == 4 and "ocupado" in locked.stderr
    for result in (busy, ok, locked):
        assert "lore search" in result.stderr and "ms" in result.stderr
        assert "confidential-query" not in result.stderr
        assert root.name not in result.stderr
    assert wait_seconds.get(5) == 5
    assert runner.invoke(app, ["--timeout", "0", "stats"]).exit_code == 2
