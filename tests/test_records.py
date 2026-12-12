import json
import os
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from lore.records import publish

EXAMPLE = (Path(__file__).parents[1] / "examples/decisao.md").read_text()
ID = "550e8400-e29b-41d4-a716-446655440000"


def cli(root: Path, *args: str, error: int = 0) -> dict[str, Any]:
    result = subprocess.run(
        ["lore", *args, "--json"],
        cwd=root,
        text=True,
        check=False,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == error, result.stderr
    if error:
        assert not result.stdout and result.stderr and "Traceback" not in result.stderr
        assert "SENSITIVE" not in result.stderr and "RabbitMQ" not in result.stderr
        return {}
    return json.loads(result.stdout)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "lore-cobaia"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", root], check=True)
    cli(root, "init")
    (tmp_path / "input.md").write_text(EXAMPLE)
    return root


def test_private_and_shared(project: Path) -> None:
    config = cli(project, "init")
    file = project.parent / "input.md"
    capture = ("capture", "--file", str(file))
    receipt = cli(project, *capture)
    assert receipt["id"] == ID and "body" not in receipt
    record = cli(project, "show", ID)
    assert receipt["revision"] == record["revision"] and "RabbitMQ" in record["body"]
    assert (Path(config["private"]) / f"{ID}.md").is_file()
    assert not list(Path(config["memories"]).iterdir())
    cli(project, *capture, error=5)
    cli(project, "show", ID, "--project", "different", error=5)
    shared = str(uuid4())
    data = EXAMPLE.replace(ID, shared).replace("private", "shared")
    file.write_text(data + ID)
    cli(project, *capture, "--approve-share", error=5)
    file.write_text(data)
    cli(project, *capture, error=5)
    cli(project, *capture, "--approve-share")
    assert cli(project, "show", shared)["visibility"] == "shared"
    assert (Path(config["memories"]) / f"{shared}.md").exists()
    assert (
        subprocess.check_output(
            ["git", "branch", "--show-current"], cwd=project, text=True
        ).strip()
        == "main"
    )


def test_rejections(project: Path) -> None:
    file = project.parent / "input.md"
    capture = ("capture", "--file", str(file))
    file.write_text(EXAMPLE + "password: SENSITIVE")
    cli(project, *capture, error=3)
    file.write_text(EXAMPLE.replace("lore-cobaia", "outro"))
    cli(project, *capture, error=5)
    link = project / "link"
    link.symlink_to(file)
    cli(project, "capture", "--file", "link", error=5)
    cli(project, "capture", "--file", "../input.md", error=5)
    cli(project, "show", ID, error=3)


def test_interrupted_publish(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise OSError

    monkeypatch.setattr(os, "link", fail)
    with pytest.raises(OSError):
        publish(tmp_path / "record.md", b"text")
    assert not list(tmp_path.iterdir())


def test_private_compact_id(project: Path) -> None:
    source = project.parent / "input.md"
    capture = ("capture", "--file", str(source))
    cli(project, *capture)
    shared = EXAMPLE.replace(ID, str(uuid4())).replace("private", "shared")
    compact = ID.replace("-", "")
    for content in (
        shared.replace("sources: []", f"sources: [{compact}]"),
        shared + compact.upper(),
    ):
        source.write_text(content)
        cli(project, *capture, "--approve-share", error=5)


def test_recover_after_link(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    record = Path(cli(project, "init")["private"]) / f"{ID}.md"

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail)
        with pytest.raises(OSError):
            publish(record, EXAMPLE.encode())
    assert record.stat().st_nlink == 2
    assert cli(project, "show", ID)["id"] == ID
    assert record.stat().st_nlink == 1
    external = project / "external"
    os.link(record, external)
    cli(project, "show", ID, error=3)
    assert external.exists()
