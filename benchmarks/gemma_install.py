"""Patch only a fresh, disposable installed copy of Lore for the hook experiment."""

import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

HERE = Path(__file__).parent


def replace(path: Path, old: str, new: str) -> None:
    data = path.read_text()
    if data.count(old) != 1:
        raise ValueError(old)
    # uv can hard-link installed files to its shared cache.
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(data.replace(old, new).encode())
    Path(stream.name).replace(path)


def install(folder: Path, inline: bool = False) -> None:
    if (
        not (folder / ".venv/pyvenv.cfg").exists()
        or folder.resolve() == HERE.resolve().parent
    ):
        raise ValueError("Use a disposable installation")
    (target,) = (folder / ".venv/lib").glob("python*/site-packages/lore")
    if not target.resolve().is_relative_to(folder.resolve()) or any(
        (target / name).read_bytes()
        != (
            HERE
            / (
                "frozen/daemon.py.txt"
                if name == "daemon.py"
                else "../src/lore/vectors.py"
            )
        ).read_bytes()
        for name in ("daemon.py", "vectors.py")
    ):
        raise ValueError("Unexpected runtime")
    for name in ("gemma.py", "gemma.mjs", "attribute.py"):
        with (target / name).open("xb") as stream:
            stream.write((HERE / name).read_bytes())
    replace(
        target / "daemon.py",
        "from lore.recall import recall",
        "from lore.attribute import recall",
    )
    replace(
        target / "daemon.py",
        "from lore.vectors import Provider, local",
        "from lore.vectors import Provider\nfrom lore.gemma import local",
    )
    if inline:
        with (target / "gemma_inline.py").open("xb") as stream:
            stream.write((HERE / "gemma_inline.py").read_bytes())
        replace(
            target / "attribute.py",
            "    split = parts(query)",
            "    from lore.gemma_inline import rewrite\n    split = parts(rewrite(query))",
        )
    replace(target / "attribute.py", "eligible[:100]", "eligible[:30]")
    replace(
        target / "attribute.py",
        "if score < 0.40 or peak - score > 0.115:\n                    break",
        "",
    )
    replace(
        target / "vectors.py",
        "matrix = provider.normalized([unique[k] for k in batch])",
        """from dataclasses import replace
                docs = replace(provider,encode=lambda values: provider.encode(values,documents=True))
                matrix = docs.normalized([unique[k] for k in batch])""",
    )


if __name__ == "__main__":
    install(Path(sys.argv[1]), inline=sys.argv[2:] == ["--inline"])
