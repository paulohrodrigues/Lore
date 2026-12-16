"""Isolated, installed hook measurement for synthetic field service data."""

import hashlib
import json
import os
import sys
from importlib import import_module
from pathlib import Path

from benchmarks import prepare
from benchmarks.field_service import generate
from benchmarks.gemma_trial import verify
from benchmarks.hook_trial import trial
from lore import daemon

DIGEST = "e7363790fcf30c7bbb730afe2b860d5af65ba418595c3cdfbb120171bb158768"


def run(action: str, folder: Path, models: Path) -> None:
    root = folder.resolve()
    runtime = Path(daemon.__file__).parent
    candidate = root.name == "field-candidate"
    if not candidate and root.name != "field-base":
        raise ValueError("Unexpected trial directory")
    if candidate:
        manifest: dict[str, str] = json.loads(
            Path(__file__).with_name("field-manifest.json").read_text()
        )
        for name, digest in manifest.items():
            if hashlib.sha256((runtime / name).read_bytes()).hexdigest() != digest:
                raise ValueError("Unexpected runtime")
        if daemon.recall.__module__ != "lore.field_hook":
            raise ValueError("Wrong hook")
    else:
        verify(runtime, False)
    project = generate()
    if project.digest() != DIGEST:
        raise ValueError("Project drift")
    if action == "build":
        root.mkdir()
        if candidate:
            prepare.local = import_module("lore.gemma").local
        prepare.provision(project, models.resolve(), root)
    elif action == "trial":
        os.environ["XDG_DATA_HOME"] = str(root / "data")
        os.chdir(root / "repo")
        trial(project, root / "observations.jsonl", details=True)
    else:
        raise ValueError("Unknown action")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
