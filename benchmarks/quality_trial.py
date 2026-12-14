"""Measure actual hook delivery and repeat the same recall without a deadline."""

import hashlib
import json
import os
import sys
from importlib import import_module
from pathlib import Path

from benchmarks import delivery, prepare
from benchmarks.evidence import Project
from benchmarks.gemma_trial import CANDIDATE, INLINE
from benchmarks.hook_trial import trial, verify
from lore import daemon
from lore.records import Records

DIGEST = "240f4934211ad47a16610682a0849832e59050e90b763b1e96691969299ecb86"
SUBJECT = {
    **CANDIDATE,
    "daemon.py": "d38504269cda439e6adcf97b012376e609d04459604effa4d447b9741e14974e",
    "vectors.py": "5d051c510c60fff8c210fc6b6a557844bf544e637fcbff2fae80500261eb9225",
    "gemma.py": "2534300016670e77ce1cc6839eab8ab1ba0ea3c60b6b69d0e3ca7f43f0e2b48a",
    "subject_hook.py": "b0e6ce1d0fc2637c14703b6741f56ae4808be4dcacf0c1c32831b8da6e27915f",
    "subjects.py": "4db29f5208cef4cfdae1abe345d7ecf8c942a0be207e4949ccaa6f66f11c36d4",
}


def check(path: Path, subject: bool) -> None:
    for filename, digest in (SUBJECT if subject else INLINE).items():
        if hashlib.sha256((path / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected runtime file {filename}")


def untimed(project: Project, models: Path, output: Path) -> None:
    records = Records.open(project.name)
    provider = import_module("lore.gemma").local(models)
    sources = {
        project.uid(n.key): (n.key, n.text, prepare.memory(project, n).revision)
        for n in project.notes
        if n.state == "shared"
    }
    with output.open("x") as f:
        for i, q in enumerate(project.questions):
            result = daemon.recall(
                records, provider, q.prompt, shared_only=True, budget=1750
            )
            if len(result.context.encode()) > 1750:
                raise ValueError("Budget exceeded")
            complete = verify(result.context, sources)
            ids = [sources[k][0] for k in result.delivered]
            print(
                json.dumps({"case": i, "evidence": complete, "delivered": ids}),
                file=f,
                flush=True,
            )


if __name__ == "__main__":
    action, root, model_dir = sys.argv[1:]
    base = Path(root).resolve()
    models = Path(model_dir).resolve()
    subject = base.name == "subject-delivery"
    if not subject and base.name != "delivery":
        raise ValueError("Wrong trial directory")
    check(Path(daemon.__file__).parent, subject)
    project = delivery.generate()
    if project.digest() != DIGEST:
        raise ValueError("Project drift")
    if action == "build":
        base.mkdir()
        prepare.local = import_module("lore.gemma").local
        prepare.provision(project, models, base)
    elif action in ("trial", "untimed"):
        os.environ["XDG_DATA_HOME"] = str(base / "data")
        os.chdir(base / "repo")
        if action == "trial":
            trial(project, base / "hook.jsonl")
        else:
            untimed(project, models, base / "untimed.jsonl")
    else:
        raise ValueError(action)
