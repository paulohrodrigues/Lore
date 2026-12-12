import subprocess
from importlib.metadata import version
from pathlib import Path

import pytest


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
