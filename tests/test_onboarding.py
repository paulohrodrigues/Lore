import io
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from lore import cli, engine, onboarding
from lore.storage import Conflict

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux onboarding")
runner = CliRunner()


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / ".codex"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = onboarding.prefix()
    root.mkdir(mode=0o700, parents=True)
    (root / ".lore").write_text("lore-managed-v1")
    release = root / ("release-" + "a" * 32)
    release.mkdir()
    (root / "current").symlink_to(release.name)
    monkeypatch.setattr(sys, "prefix", str(root / "current"))
    monkeypatch.setattr("importlib.util.find_spec", Mock(return_value=True))
    return tmp_path


def test_setup_consent(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    provision = Mock()
    monkeypatch.setattr(onboarding.artifacts, "provision", provision)
    assert runner.invoke(cli.app, ["setup"], input="\nn\n").exit_code != 0
    provision.assert_not_called()
    assert onboarding.defaults() is None
    assert runner.invoke(cli.app, ["setup"], input="\ny\nn\n").exit_code == 0
    provision.assert_called_once_with(onboarding.models(), "gemma-q8")
    assert onboarding.defaults() == engine.Engine.V2
    assert not (home / ".codex").exists()
    provision.side_effect = ValueError()
    assert runner.invoke(cli.app, ["setup"], input="v1\ny\ny\n").exit_code == 3
    assert onboarding.defaults() == engine.Engine.V2
    assert not (home / ".codex").exists()
    provision.side_effect = None
    assert runner.invoke(cli.app, ["setup"], input="v1\ny\ny\n").exit_code == 0
    assert onboarding.defaults() == engine.Engine.V1
    assert (home / ".codex/hooks.json").exists()
    assert not (home / "data").exists()


def test_bad_model_cache(home: Path) -> None:
    model = onboarding.models() / engine.FOLDER / engine.WEIGHTS
    model.parent.mkdir(parents=True)
    (home / "model").write_text("test")
    model.hardlink_to(home / "model")
    with pytest.raises(Conflict):
        onboarding.configure(engine.Engine.V2, False)
    assert onboarding.defaults() is None


def test_script_and_guided_access(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = home / "app"
    app.mkdir()
    monkeypatch.chdir(app)
    onboarding.models().mkdir(parents=True)
    monkeypatch.setattr(cli, "build_index", Mock())
    monkeypatch.setattr(onboarding.artifacts, "provision", Mock())
    onboarding.configure(engine.Engine.V2, False)
    result = runner.invoke(cli.app, ["init", "--storage", "local", "--json"])
    access = Path(json.loads(result.stdout)["private"]).parent / "codex.json"
    assert not access.exists()
    assert runner.invoke(cli.app, ["init"]).exit_code == 0
    assert not access.with_name("retrieval.json").exists()
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    for option in ["", "shared", "off"]:
        monkeypatch.setattr(cli, "setup_prompt", Mock(side_effect=["3", "", option]))
        cli.init()
        doctor = runner.invoke(cli.app, ["doctor", "--json"])
        assert doctor.exit_code == 0
        assert json.loads(doctor.stdout)["model"] == "embeddinggemma"
        assert access.exists() == (option == "shared")
        if access.exists():
            assert json.loads(access.read_text())["scope"] == "shared"
    assert json.loads(access.with_name("retrieval.json").read_text()) == {
        "engine": "v2"
    }


@pytest.mark.parametrize("tag", ["v2.2.0", "v9.0.0", "v9.0.0-rc1"])
def test_stable_only(home: Path, monkeypatch: pytest.MonkeyPatch, tag: str) -> None:
    monkeypatch.setattr(onboarding, "manager", Mock())
    monkeypatch.setattr(
        onboarding,
        "urlopen",
        Mock(return_value=io.BytesIO(json.dumps({"tag_name": tag}).encode())),
    )
    run = Mock()
    monkeypatch.setattr(subprocess, "run", run)
    if tag.endswith("rc1"):
        with pytest.raises(Conflict):
            onboarding.update()
    else:
        assert onboarding.update() == (tag == "v9.0.0")
    assert run.call_count == int(tag == "v9.0.0")


def test_preserve_unrelated_launcher(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = Mock()
    monkeypatch.setattr(onboarding, "manager", manager)
    launcher = onboarding.launcher()
    launcher.parent.mkdir()
    launcher.write_text("unrelated")
    assert runner.invoke(cli.app, ["uninstall"], input="n\n").exit_code != 0
    manager.assert_not_called()
    assert runner.invoke(cli.app, ["uninstall"], input="y\n").exit_code == 0
    manager.assert_called_with("uninstall")
    assert launcher.read_text() == "unrelated"


def test_bootstrap_collision(tmp_path: Path) -> None:
    link = tmp_path / ".local/bin/lore"
    link.parent.mkdir(parents=True)
    link.write_text("mine")
    script = Path(__file__).parents[1] / "install.sh"
    result = subprocess.run(
        ["sh", script],
        check=False,
        env=dict(os.environ, HOME=str(tmp_path)),
        capture_output=True,
    )
    assert result.returncode != 0
    assert link.read_text() == "mine"


@pytest.mark.parametrize("args", [(), ("--update", "v2.3.0")])
def test_bootstrap_isolates_git(tmp_path: Path, args: tuple[str, ...]) -> None:
    if not os.getuid():
        pytest.skip("Installer refuses root")
    app = tmp_path / "app"
    subprocess.run(["git", "init", "-q", app], check=True)
    head = (app / ".git/HEAD").read_bytes()
    tools = tmp_path / "tools"
    tools.mkdir()
    uv = tools / "uv"
    uv.write_text("#!/bin/sh\necho 'uv 0.10.9'\n")
    uv.chmod(0o700)
    git = tools / "git"
    git.write_text("""#!/bin/sh
set -eu
test -z "${GIT_DIR-}${GIT_WORK_TREE-}${GIT_COMMON_DIR-}${GIT_INDEX_FILE-}${GIT_NAMESPACE-}${UV_PROJECT-}"
echo "$*" >> "$HOME/calls"
if [ "$1" = init ]; then mkdir source; else exit 42; fi
""")
    git.chmod(0o700)
    result = subprocess.run(
        ["sh", Path(__file__).parents[1] / "install.sh", *args],
        env=dict(
            os.environ,
            HOME=str(tmp_path),
            PATH=f"{tools}:{os.environ['PATH']}",
            GIT_DIR=str(app / ".git"),
            GIT_WORK_TREE=str(app),
            GIT_COMMON_DIR=str(app / ".git"),
            GIT_INDEX_FILE=str(app / ".git/index"),
            GIT_NAMESPACE="project",
            UV_PROJECT=str(app),
        ),
        check=False,
        capture_output=True,
    )
    assert result.returncode == 42, result.stderr
    assert "fetch" in (tmp_path / "calls").read_text()
    assert (app / ".git/HEAD").read_bytes() == head
