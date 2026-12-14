"""Add the frozen subject policy to a fresh, isolated Gemma benchmark build."""

import sys
from pathlib import Path

from benchmarks.gemma_install import HERE, install, replace


def patch(folder: Path) -> None:
    install(folder)
    (target,) = (folder / ".venv/lib").glob("python*/site-packages/lore")
    for name in ("subjects.py", "subject_hook.py"):
        with (target / name).open("xb") as f:
            f.write(
                (HERE / name).read_bytes().replace(b"from benchmarks.", b"from lore.")
            )
    replace(
        target / "daemon.py",
        "from lore.attribute import recall",
        "from lore.subject_hook import recall",
    )
    replace(target / "gemma.py", "qmd-2.9.0-neutral-v1:", "qmd-2.9.0-projected-v1:")
    replace(
        target / "vectors.py",
        "    keys = [",
        "    from lore.subjects import projection\n    texts = [projection(t) for t in texts]\n    keys = [",
    )


if __name__ == "__main__":
    patch(Path(sys.argv[1]))
