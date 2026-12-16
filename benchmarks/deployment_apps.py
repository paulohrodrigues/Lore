"""Run isolated local Git app checks with the installed CLI and real adapter."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.evidence import Note, Project
from benchmarks.hook_trial import request
from benchmarks.prepare import memory
from lore.codex import authorize
from lore.records import Records
from lore.storage import Storage, initialize

CASES = {
    "shop": (
        "Implement express delivery pricing",
        [
            "Express delivery pricing starts at 425 cents.",
            "Express delivery pricing adds 80 cents for each kilometer beyond 5 km.",
        ],
        "Return JSON with integer fields base_cents, free_km, extra_cents.",
    ),
    "worker": (
        "Implement WEB-913 webhook retry delay and limit",
        [
            "WEB-913 schedules the first webhook retry after 17 seconds.",
            "WEB-913 limits webhook retry attempts to 8.",
            "WEB-913 uses exponential backoff, doubling the delay after every retry.",
        ],
        "Return JSON with integer fields initial_seconds, multiplier, attempts.",
    ),
}


def cli(*args: str) -> str:
    return subprocess.check_output(
        [Path(sys.executable).with_name("lore"), *args], text=True
    )


def run(models: Path) -> dict[str, str]:
    start = Path.cwd()
    results: dict[str, str] = {}
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        os.environ["XDG_DATA_HOME"] = str(root / "data")
        for name, (prompt, facts, instructions) in CASES.items():
            project = Project(name, 0, [], [])
            repo = root / name
            repo.mkdir()
            os.chdir(repo)
            subprocess.run(["git", "init", "-q"], check=True)
            initialize(Storage.LOCAL, name)
            records = Records.open(None)
            try:
                for j, text in enumerate(
                    facts
                    + [
                        "Standard delivery is free.",
                        "WEB-913 handles priority alerts at 11pm.",
                        "WEB-913 express delivery pricing 97111.",
                        "WEB-913 express delivery pricing 97222.",
                    ]
                ):
                    state = (
                        "private"
                        if "97111" in text
                        else "superseded"
                        if "97222" in text
                        else "shared"
                    )
                    note = memory(project, Note(str(j), text, state))
                    folder = records.private if state == "private" else records.shared
                    (folder / f"{note.metadata.id}.md").write_bytes(note.render())
                cli("config", "set", "retrieval.engine", "v2")
                cli("prepare", "--models", str(models))
                assert not request(prompt)[1]
                authorize(records, "shared", models)
                for engine in ("v2", "v1", "v2"):
                    cli("config", "set", "retrieval.engine", engine)
                    cli("prepare", "--models", str(models))
                    answer = cli(
                        "recall",
                        "--daemon",
                        "--shared-only",
                        "--models",
                        str(models),
                        prompt,
                    )
                    assert "97111" not in answer and "97222" not in answer
                    assert cli("config", "get", "retrieval.engine").strip() == engine
                    if engine == "v2":
                        status, context = request(prompt)
                        assert status == "returned" and all(
                            f in context for f in facts
                        ), (status, context)
                        assert not any(x in context for x in ("97111", "97222"))
                        results[name] = (
                            "Use only the supplied project data. If incomplete return {}. "
                            + prompt
                            + ". "
                            + instructions
                            + "\n"
                            + context
                        )
                authorize(records, "off", None)
                assert not request(prompt)[1]
                assert not subprocess.check_output(["git", "status", "--porcelain"])
            finally:
                cli("stop")
                os.chdir(start)
    return results


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve())))
