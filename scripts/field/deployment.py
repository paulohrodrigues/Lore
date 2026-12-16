"""Optional online evaluation. Supply a synthetic engine name and a fresh output file."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from benchmarks.deployment import prompts
from benchmarks.deployment import records as load_records

engine, output = sys.argv[1:]
if Path(output).exists():
    raise ValueError("Expected a known engine and a new file")
records = {}
for label, msg in prompts(load_records(engine)).items():
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [
            "codex",
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "-s",
            "read-only",
            "-c",
            'web_search="disabled"',
            "-c",
            'model_reasoning_effort="low"',
        ]
        for feature in ["hooks", "memories", "apps", "plugins", "shell_tool"]:
            cmd.extend(["--disable", feature])
        proc = subprocess.run(
            [*cmd, "-"],
            cwd=tmp,
            input=msg,
            text=True,
            capture_output=True,
            check=True,
            timeout=120,
            env={**os.environ, "PWD": tmp},
        )
        model = re.search(r"^model: +(.+)$", proc.stderr, re.MULTILINE)
        tokens = re.search(r"tokens used\s*([0-9,]+)", proc.stderr)
        if not tokens or not model:
            raise RuntimeError("Missing Codex session metadata")
        records[label] = {
            "answer": proc.stdout.strip(),
            "tokens": int(tokens[1].replace(",", "")),
            "model": model[1],
            "prompt_hash": hashlib.sha256(msg.encode()).hexdigest(),
        }
with Path(output).open("x") as stream:
    json.dump(records, stream, ensure_ascii=False, indent=2)
