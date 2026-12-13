"""Query a disposable local ai-memory server containing only the synthetic export."""

import json
import subprocess
from pathlib import Path


def search(query: str) -> list[str]:
    result = subprocess.run(
        [
            "./ai-memory",
            "search",
            "--project",
            "commerce",
            "--workspace",
            "default",
            "--json",
            "-n",
            "50",
            query,
        ],
        text=True,
        capture_output=True,
        check=True,
    )
    return [Path(row["path"]).stem for row in json.loads(result.stdout)]


if __name__ == "__main__":
    questions: list[str] = json.loads(Path("data.json").read_text(encoding="utf8"))[
        "questions"
    ]
    for name in ("ai", "ai-entity"):
        ranks = [search(q if name == "ai" else q.partition(":")[0]) for q in questions]
        Path(f"{name}.json").write_text(json.dumps(ranks))
