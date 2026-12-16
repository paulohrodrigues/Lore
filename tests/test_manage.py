import os
import sys
from pathlib import Path

import pytest

if sys.platform == "linux":
    from scripts import manage

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux installer")


def test_install_cycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    prefix = tmp_path / "managed"
    memory = tmp_path / "project.md"
    memory.write_bytes(b"private")

    def stage(
        folder: Path, offline: bool, models: Path | None, *, v2: bool = False
    ) -> None:
        (folder / ".managed").write_text(folder.name)
        if models:
            raise ValueError("migration failed")

    monkeypatch.setattr(manage, "stage", stage)

    def verify(folder: Path) -> None:
        assert folder.is_dir()

    monkeypatch.setattr(manage, "verify", verify)
    manage.manage(prefix, "install")
    first = os.readlink(prefix / "current")
    manage.manage(prefix, "install")
    assert os.readlink(prefix / "current") == first
    with pytest.raises(ValueError, match="migration failed"):
        manage.manage(prefix, "update", models=tmp_path / "models")
    assert os.readlink(prefix / "current") == first
    assert len(list(prefix.glob("release-*"))) == 1
    manage.manage(prefix, "update")
    assert os.readlink(prefix / "backup") == first
    manage.manage(prefix, "rollback")
    assert os.readlink(prefix / "current") == first
    manage.manage(prefix, "uninstall")
    assert not list(prefix.glob("release-*"))
    assert memory.read_bytes() == b"private"


def test_unowned(tmp_path: Path) -> None:
    prefix = tmp_path / "managed"
    prefix.mkdir(mode=0o700)
    other = prefix / ("release-" + "a" * 32)
    other.mkdir()
    (prefix / "current").symlink_to(other.name)
    with pytest.raises(ValueError):
        manage.manage(prefix, "install")
    (prefix / ".lore").write_text(manage.MARKER)
    with pytest.raises(ValueError):
        manage.manage(prefix, "uninstall")
    assert other.exists()
