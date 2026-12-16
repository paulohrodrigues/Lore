"""Exercise local application behavior with Codex-supplied rules."""

import json
from pathlib import Path

from benchmarks.deployment import ROOT
from benchmarks.scope_search import key
from benchmarks.version_report import Reply


def verify(root: Path) -> None:
    prompts: dict[str, str] = json.loads((root / "apps.json").read_text())
    replies: dict[str, Reply] = json.loads((root / "app_answers.json").read_text())
    for name in ["shop", "worker"]:
        assert key(prompts[name]) == replies[name]["prompt_hash"]
    shop: dict[str, int] = json.loads(replies["shop"]["answer"])
    worker: dict[str, int] = json.loads(replies["worker"]["answer"])
    assert all(type(x) is int for x in [*shop.values(), *worker.values()])

    def quote(km: int) -> int:
        return shop["base_cents"] + max(0, km - shop["free_km"]) * shop["extra_cents"]

    assert [quote(km) for km in (0, 4, 5, 6, 15)] == [425, 425, 425, 505, 1225]
    assert worker["attempts"] == 8
    assert [
        worker["initial_seconds"] * worker["multiplier"] ** i
        for i in range(worker["attempts"])
    ] == [17, 34, 68, 136, 272, 544, 1088, 2176]


if __name__ == "__main__":
    verify(ROOT)
