"""Offline smoke test for the installed Linux adapter, one disposable project per arm."""

import json
import os
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import monotonic

from benchmarks.deployment_apps import cli
from benchmarks.hook_trial import request
from lore.codex import Note, draft, remember
from lore.records import Records
from lore.storage import git

FIRST = "WEB-913 webhook retry delay starts at 17 seconds."
CAP = "WEB-913 webhook retry limit is 8 attempts."
REPORT = "WEB-913 webhook retry reports must be in English."
CSV = "EXP-52 CSV exports are limited to 120 MB."
CASES: list[tuple[str, list[str]]] = [
    ("WEB-913 webhook retry delay", [FIRST]),
    ("EXP-52 CSV export limit", [CSV]),
    ("WEB-913 webhook retry delay, limit and reporting language", [FIRST, CAP, REPORT]),
    ("WEB-913 webhook retry delay and limit", [FIRST, CAP]),
    ("EXP-500 CSV export limit", []),
    ("OPS-777 retry delay", []),
]


def run(root: Path, models: Path, joined: bool) -> None:
    repo = root / "app"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    os.environ["XDG_DATA_HOME"] = str(root / "data")
    os.chdir(repo)
    cli("init", "--storage", "git-external", "--project", "worker")
    cli("config", "set", "retrieval.engine", "v2")
    records = Records.open(None)
    note = draft(records, Note(title="Delay", text=FIRST, source="ADR"))
    path = root / "decision.md"
    path.write_bytes(
        note.render().replace(b"visibility: private", b"visibility: shared")
    )
    cli("capture", "--file", str(path), "--approve-share")
    remember(
        records, Note(title="Private", text="WEB-913 private 992217", source="local")
    )
    if joined:
        cli("workspace", "join", "shipping", "--include-global")
        for level, title, body in [
            ("workspace", "Limit", CAP),
            ("workspace", "Export", CSV),
            ("global", "Reports", REPORT),
            ("global", "Delay", "WEB-913 webhook retry delay starts at 53 seconds."),
        ]:
            cli(
                "workspace",
                "add",
                level,
                "--title",
                title,
                "--text",
                body,
                "--source",
                "ADR",
                "--approve-share",
            )
    cli("prepare", "--models", str(models))
    cli(
        "agent-access",
        "codex",
        "shared",
        "--models",
        str(models),
        *(["--workspace"] if joined else []),
    )
    try:
        for cycle in range(2):
            times: list[float] = []
            complete = negative = errors = project_hits = 0
            for query, required in CASES:
                start = monotonic()
                status, body = request(query)
                times.append(round(1000 * (monotonic() - start), 1))
                assert "992217" not in body and "53 seconds" not in body
                assert len(body.partition("\n")[2].encode()) <= 1750
                errors += status == "error"
                project_hits += FIRST in required and FIRST in body
                complete += bool(required) and all(fact in body for fact in required)
                negative += not required and bool(body)
            print(
                json.dumps(
                    {
                        "cycle": cycle,
                        "complete": complete,
                        "project_hits": project_hits,
                        "negative": negative,
                        "errors": errors,
                        "first_ms": times[0],
                        "median_ms": median(times),
                    }
                )
            )
        if joined:
            cli("workspace", "leave")
            assert CSV not in request(CASES[1][0])[1]
            cli("workspace", "join", "shipping", "--include-global")
            assert CSV not in request(CASES[1][0])[1]
        assert not git(repo, "status", "--porcelain")
        print(
            "data bytes",
            sum(p.stat().st_size for p in (root / "data").rglob("*") if p.is_file()),
        )
    finally:
        cli("stop")


if __name__ == "__main__":
    arm, folder = sys.argv[1:]
    if arm not in ("baseline", "joined"):
        raise ValueError("Expected baseline or joined")
    with TemporaryDirectory() as tmp:
        run(Path(tmp), Path(folder).resolve(), arm == "joined")
