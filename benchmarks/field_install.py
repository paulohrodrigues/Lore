"""Install the frozen C20 experiment only in a disposable Gemma environment."""

import hashlib
import json
import sys
from pathlib import Path

from benchmarks.gemma_install import HERE, install, replace


def patch(folder: Path) -> dict[str, str]:
    install(folder)
    (runtime,) = (folder / ".venv/lib").glob("python*/site-packages/lore")
    for name in ("rank_tools.py", "field_hook.py"):
        with (runtime / name).open("xb") as stream:
            stream.write(
                (HERE / name).read_bytes().replace(b"from benchmarks.", b"from lore.")
            )
    replace(
        runtime / "daemon.py",
        "from lore.attribute import recall",
        "from lore.field_hook import recall",
    )
    return {
        name: hashlib.sha256((runtime / name).read_bytes()).hexdigest()
        for name in (
            "daemon.py",
            "vectors.py",
            "attribute.py",
            "recall.py",
            "codex.py",
            "gemma.py",
            "gemma.mjs",
            "rank_tools.py",
            "field_hook.py",
        )
    }


if __name__ == "__main__":
    print(json.dumps(patch(Path(sys.argv[1]).resolve()), indent=2))
