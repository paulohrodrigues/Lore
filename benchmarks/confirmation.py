"""Phase 6 confirmation. Run both policies against one isolated, fixed snapshot."""

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.evidence import generate
from benchmarks.hook_trial import trial
from benchmarks.prepare import provision
from lore.daemon import recall

CORPUS = "05ed63d191f21aa7ee4d4ff979cde024fba9ad4deeacb0aa7a351f52c1503e87"
CANDIDATE = "e605f9ed05c4a8488ca97c7dabff67138d2148a889e0a510e8e47430ed76b401"


def verify_candidate() -> None:
    if recall.__module__ != "lore.attribute":
        raise ValueError("Expected the isolated candidate build")
    path = Path(sys.modules[recall.__module__].__file__ or "")
    if hashlib.sha256(path.read_bytes()).hexdigest() != CANDIDATE:
        raise ValueError("Candidate differs from the frozen version")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("candidate_python", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--confirm-infrastructure", action="store_true", required=True)
    args = parser.parse_args()
    directory = args.output.resolve()
    executable = args.candidate_python.absolute()
    if recall.__module__ != "lore.recall":
        raise ValueError("Expected the original runtime")
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    check = "from benchmarks.confirmation import verify_candidate;verify_candidate()"
    subprocess.run([executable, "-c", check], env=env, check=True)
    project = generate(reserved=True)
    if project.digest() != CORPUS:
        raise ValueError("Corpus drift")
    directory.mkdir()
    with TemporaryDirectory() as tmp:
        provision(project, args.models.resolve(), Path(tmp))
        trial(project, directory / "v1.jsonl")
        env["XDG_DATA_HOME"] = os.environ["XDG_DATA_HOME"]
        env["PWD"] = str(Path.cwd())
        code = (
            check
            + ";from benchmarks.confirmation import trial,generate,Path,sys;trial(generate(reserved=True),Path(sys.argv[1]))"
        )
        subprocess.run(
            [executable, "-c", code, str(directory / "candidate.jsonl")],
            env=env,
            check=True,
        )
