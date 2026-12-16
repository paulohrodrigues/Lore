"""Measure real Codex hook output without calling an external model."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Any

from benchmarks.evidence import Project, generate
from benchmarks.prepare import memory, provision
from lore import daemon
from lore.codex import EVENT
from lore.records import Records

# Run the installed adapter as a fresh process. Observe the daemon's response
# only to distinguish valid abstentions from failures that also print {}.
WORKER = """
from lore import codex, daemon
import sys
invoke = daemon.call
def observed(records, request):
    result = invoke(records, request)
    if request.action == 'recall':
        print('returned' if result['context'] else 'empty', file=sys.stderr)
    return result
daemon.call = observed
codex.run()
"""


def request(prompt: str) -> tuple[str, str]:
    event = {"hook_event_name": EVENT, "prompt": prompt, "cwd": str(Path.cwd())}
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", WORKER],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            timeout=2,
            check=True,
        )
        message = json.loads(proc.stdout)
    except (subprocess.SubprocessError, ValueError):
        return "error", ""
    context = message.get("hookSpecificOutput", {}).get("additionalContext", "")
    if context:
        return "returned", context
    return ("empty" if proc.stderr.strip() == "empty" else "error"), ""


def verify(context: str, sources: dict[str, tuple[str, str, str]]) -> list[str]:
    complete: list[str] = []
    for raw in re.findall(r"<lore-data>(.*?)</lore-data>", context):
        item = json.loads(raw)
        key, text, revision = sources[item["id"]]
        if (
            item["section"] != 0
            or item["revision"] != revision
            or not text.startswith(item["text"])
        ):
            raise ValueError("Invalid source or passage")
        if item["text"] == text:
            complete.append(key)
    if context and "<lore-data>" not in context:
        raise ValueError("Missing evidence framing")
    return complete


def delivery_details(
    context: str, sources: dict[str, tuple[str, str, str]]
) -> tuple[list[str], int]:
    if not context:
        return [], 0
    header, _, payload = context.partition("\n")
    if "<lore-data>" in header or not payload or len(payload.encode()) > 1750:
        raise ValueError("Unexpected framing or budget")
    ids: list[str] = []
    for line in payload.splitlines():
        match = re.fullmatch(r"<lore-data>(.+)</lore-data>", line)
        if not match:
            raise ValueError("Invalid evidence frame")
        item = json.loads(match[1])
        ids.append(sources[item["id"]][0])
    if len(ids) != len(set(ids)) or not 1 <= len(ids) <= 10:
        raise ValueError("Unexpected evidence count")
    return ids, len(payload.encode())


def trial(project: Project, output: Path, *, details: bool = False) -> None:
    records = Records.open(project.name)
    sources = {
        project.uid(n.key): (n.key, n.text, memory(project, n).revision)
        for n in project.notes
        if n.state == "shared"
    }
    try:
        with output.open("x", encoding="utf-8") as f:
            for cycle in ("initial", "warm"):
                for i, q in enumerate(project.questions):
                    start = monotonic()
                    status, context = request(q.prompt)
                    elapsed = round((monotonic() - start) * 1000, 3)
                    hits = verify(context, sources)
                    score = set(q.keys).issubset(hits) if q.keys else status == "empty"
                    row: dict[str, Any] = {
                        "cycle": cycle,
                        "case": i,
                        "status": status,
                        "category": q.category,
                        "complete": score,
                        "ms": elapsed,
                        "evidence": hits,
                    }
                    if details:
                        row["delivered"], row["bytes"] = delivery_details(
                            context, sources
                        )
                    print(json.dumps(row), file=f, flush=True)
    finally:
        try:
            daemon.call(
                records, daemon.Request(action="stop", deadline=monotonic() + 5)
            )
        except ConnectionRefusedError:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    dev = generate()
    target = args.output.resolve()
    with TemporaryDirectory() as tmp:
        provision(dev, args.models.resolve(), Path(tmp))
        trial(dev, target)
