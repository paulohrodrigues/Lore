"""Build or measure fixed synthetic projects in disposable installations."""

import argparse
import hashlib
import os
from importlib import import_module
from pathlib import Path

from benchmarks import prepare, travel
from benchmarks.evidence import generate
from benchmarks.hook_trial import trial

TRAVEL = "3a98fdf9d8721b4607c8a78e7e31ab7715ad5328397afbb998e392852d6ef4bc"
COMMERCE = "20229766a7cc4b3c2473a8b46910710e2279b1cb6ada98773b079f84775355b4"
CANDIDATE = {
    "attribute.py": "ac6955e1f1752aa079ed9b98d221e8591c90008c671e5b3f1b620982b9cb42bb",
    "daemon.py": "efc0e439c324388393dab1d2643a411bea057a8fa8521427ea32ed065e9bb357",
    "vectors.py": "6d1683f01445ac6a3ec16a2965d5b708a78fa4e028be75654d66d742057f7314",
    "gemma.py": "3c3231a9f0744e2a52a3ae0bdbcdd66294fd8ab934b5421cb2947ee722c7d343",
    "gemma.mjs": "4bf0474a36a2d026627ed058eba8335365886dd18c79a2dbc53c494b49a4f4d4",
}
INLINE = {
    **CANDIDATE,
    "attribute.py": "052b7b1ef6df651f5b10e745832ee4705464e7e18fe4b2d3b9a7b417d76056f7",
    "gemma_inline.py": "374dfe7623c3b13eb1f920e441f81fb3fceb629b87df897c6c4ed1ba0d7ffcfc",
}
BASE = {
    "daemon.py": "25551ca7ceccaf75333ecc2956cec1f199e027a06510f6052989a8d221f0b5a3",
    "vectors.py": "cf96851291d6a973f1325b52f9622c9aed92643d59bcfd404e390cdcc100c43a",
}


def verify(target: Path, candidate: bool, inline: bool = False) -> None:
    for name, digest in (
        INLINE if inline else CANDIDATE if candidate else BASE
    ).items():
        if hashlib.sha256((target / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected runtime file {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("build", "trial"))
    parser.add_argument("project", choices=("commerce", "travel"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("models", type=Path)
    parser.add_argument("--inline", action="store_true")
    args = parser.parse_args()
    dev = args.project == "commerce"
    project = generate() if dev else travel.generate()
    if project.digest() != (COMMERCE if dev else TRAVEL):
        raise ValueError("Project drift")
    base = args.folder.resolve()
    daemon = import_module("lore.daemon")
    candidate = daemon.recall.__module__ == "lore.attribute"
    if base.name != ("candidate-" if candidate else "base-") + project.name:
        raise ValueError("Wrong trial folder")
    if args.inline and (not candidate or args.action != "trial" or dev):
        raise ValueError(
            "Expected a separate inline trial on the existing travel index"
        )
    verify(Path(daemon.__file__ or "").parent, candidate, args.inline)
    if args.action == "build":
        base.mkdir()
        if candidate:
            prepare.local = import_module("lore.gemma").local
        prepare.provision(project, args.models.resolve(), base)
    else:
        os.environ["XDG_DATA_HOME"] = str(base / "data")
        os.chdir(base / "repo")
        trial(project, base / ("inline.jsonl" if args.inline else "observations.jsonl"))
