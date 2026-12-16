"""Explicit download and checksum verification, separate from offline evaluation."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from pydantic import BaseModel


class Snapshot(BaseModel):
    repo: str
    revision: str
    license: str
    files: dict[str, str]


MANIFEST = {
    name: Snapshot.model_validate(entry)
    for name, entry in json.loads(
        Path(__file__).with_name("models.json").read_text()
    ).items()
}
# Each experiment loads either the ONNX graph or Sentence Transformers weights.
VARIANTS = {
    "gemma-q8": ("embeddinggemma", "embeddinggemma-300M-Q8_0.gguf"),
    "bge-rank": ("rank", "model.safetensors"),
    "e5-fp32": ("e5", "onnx/model.onnx"),
    "e5-int8": ("e5", "onnx/model_qint8_avx512_vnni.onnx"),
    "mini-fp32": ("mini", "onnx/model.onnx"),
    "mini-uint8": ("mini", "onnx/model_quint8_avx2.onnx"),
    "bge-fp32": ("bge-full", "onnx/model.onnx"),
    "bge-int8": ("bge", "onnx/model_int8.onnx"),
    "e5-st": ("e5", "model.safetensors"),
    "mini-st": ("mini", "model.safetensors"),
}


def inputs(variant: str) -> dict[str, str]:
    name, weights = VARIANTS[variant]
    files = MANIFEST[name].files
    if weights.endswith(".safetensors"):
        return {f: h for f, h in files.items() if not f.startswith("onnx/")}
    if name in ("bge-full", "embeddinggemma"):
        return files
    return {f: files[f] for f in [weights, "tokenizer.json"]}


def verify(path: Path, expected: str) -> int:
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"SHA-256 inválido para {path.name}")
    return path.stat().st_size


def provision(root: Path, variant: str) -> None:
    name, _ = VARIANTS[variant]
    model = MANIFEST[name]
    for file, digest in inputs(variant).items():
        path = root / name / file
        if path.exists():
            verify(path, digest)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/{model.repo}/resolve/{model.revision}/{file}"
        with TemporaryDirectory(dir=path.parent) as folder:
            tmp = Path(folder) / "partial"
            with urlopen(url, timeout=120) as source, tmp.open("xb") as output:
                shutil.copyfileobj(source, output)
            verify(tmp, digest)
            tmp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("models", nargs="+", choices=VARIANTS)
    args = parser.parse_args()
    for variant in args.models:
        provision(args.cache, variant)


def verify_variant(root: Path, variant: str) -> int:
    name, _ = VARIANTS[variant]
    directory = root / name
    files = inputs(variant)
    if variant.endswith("-st") or variant == "bge-rank":
        allowed = (
            set(files)
            | {"1_Pooling", "onnx"}
            | {p for p in MANIFEST[name].files if p.startswith("onnx/")}
        )
        for path in directory.rglob("*"):
            if (
                path.is_symlink()
                or path.relative_to(directory).as_posix() not in allowed
            ):
                raise ValueError(f"Arquivo inesperado: {path.name}")
    return sum(verify(directory / path, digest) for path, digest in files.items())
