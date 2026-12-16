import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from lore import workspaces as ws
from lore.cli import app
from lore.codex import Note, remember
from lore.records import Records
from lore.storage import Conflict, Storage, git, initialize


def project(
    root: Path, monkeypatch: pytest.MonkeyPatch, name: str, label: str = "app"
) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(root / "data"))
    repo = root / name
    repo.mkdir(parents=True)
    git(repo, "init", "-b", "main")
    monkeypatch.chdir(repo)
    initialize(Storage.EXTERNAL, label)
    return Records.open(None)


def test_local_lifecycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a = project(tmp_path, monkeypatch, "front")
    runner = CliRunner()
    cmd = ["workspace", "join", "team", "--include-global"]
    assert runner.invoke(app, cmd).exit_code == 0
    first = ws.require(a)
    assert ws.join(a, "team", True) == first
    with pytest.raises(Conflict):
        ws.join(a, "other", True)
    add = [
        "workspace",
        "add",
        "workspace",
        "--title",
        "Policy",
        "--text",
        "Retry after 17 seconds",
        "--source",
        "ADR",
    ]
    assert runner.invoke(app, add).exit_code == 5
    uid = json.loads(runner.invoke(app, [*add, "--approve-share"]).stdout)["id"]
    assert not list(a.files())
    assert git(Path.cwd(), "status", "--porcelain") == ""
    assert git(Path.cwd(), "branch", "--list") == ""
    b = project(tmp_path, monkeypatch, "back")
    ws.join(b, "team", False)
    show = ["workspace", "show", "workspace", uid]
    assert "17 seconds" in runner.invoke(app, show).stdout
    assert runner.invoke(app, ["workspace", "show", "global", uid]).exit_code == 5
    assert (
        runner.invoke(
            app,
            [
                "workspace",
                "forget",
                "workspace",
                uid,
                "--reason",
                "retired",
                "--approve-share",
            ],
        ).exit_code
        == 0
    )
    assert runner.invoke(app, show).exit_code == 5
    assert "invalidated" in runner.invoke(app, [*show, "--history"]).stdout
    ws.leave(b)
    assert runner.invoke(app, show).exit_code == 5
    ws.join(b, "other", False)
    assert runner.invoke(app, [*show, "--history"]).exit_code != 0
    ws.leave(a)
    assert ws.join(a, "team", True).generation != first.generation


def test_names_paths_and_consent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    r = project(tmp_path, monkeypatch, "code")
    for name in ("../bad", "a.b", "a/b", " ", "Team", "a" * 64):
        with pytest.raises(ValueError):
            ws.join(r, name, True)
    item = remember(r, Note(title="Private", text="Hidden", source="local"))
    member = ws.join(r, "demo", True)
    with pytest.raises(Conflict):
        ws.add(
            r,
            ws.Level.GLOBAL,
            Note(title="Private", text="Hidden", source=str(item.metadata.id)),
            None,
            True,
        )
    other = project(tmp_path, monkeypatch, "other")
    (other.private.parent / "workspace.json").write_text(member.model_dump_json())
    with pytest.raises(Conflict):
        ws.require(other)
    target = ws.store(r, member, ws.Level.GLOBAL)
    target.shared.rename(target.shared.with_name("previous"))
    target.shared.symlink_to(r.private, target_is_directory=True)
    with pytest.raises(Conflict):
        ws.store(r, member, ws.Level.GLOBAL)


@pytest.mark.parametrize("level", list(ws.Level))
def test_origin_private_id_never_enters_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: ws.Level
) -> None:
    r = project(tmp_path, monkeypatch, "app")
    member = ws.join(r, "alpha", True)
    private = remember(r, Note(title="Internal", text="Hidden", source="private"))
    item = ws.add(
        r, level, Note(title="Policy", text="shared", source="ADR"), None, True
    )
    result = CliRunner().invoke(
        app,
        [
            "workspace",
            "forget",
            level.value,
            str(item.metadata.id),
            "--reason",
            f"Replaced by {private.metadata.id}",
            "--approve-share",
        ],
    )
    assert result.exit_code == 5
    assert ws.store(r, member, level).show(item.metadata.id).revision == item.revision
