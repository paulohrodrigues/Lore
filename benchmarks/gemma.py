"""Pinned local EmbeddingGemma provider for disposable synthetic installations."""

import atexit
import base64
import hashlib
import json
import os
import subprocess
from importlib import import_module
from pathlib import Path
from typing import Any

from lore.vectors import Provider

DIGEST = "b5ce9d77a3fc4b3b39ccb5643c36777911cc4eb46a66962eadfa3f5f60490d63"


def local(root: Path) -> Provider:
    model = root / "embeddinggemma-300M-Q8_0.gguf"
    with model.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Wrong model")
    worker = subprocess.Popen(
        [os.environ["LORE_BUN"], str(Path(__file__).with_suffix(".mjs")), str(model)],
        text=True,
        encoding="utf8",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )

    def stop() -> None:
        if worker.stdin:
            worker.stdin.close()
        try:
            worker.wait(timeout=3)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.wait()

    atexit.register(stop)

    def encode(texts: list[str], *, documents: bool = False) -> Any:
        if not worker.stdin or not worker.stdout:
            raise RuntimeError("Missing encoder")
        print(json.dumps([documents, texts]), file=worker.stdin, flush=True)
        raw = base64.b64decode(worker.stdout.readline().strip(), validate=True)
        return (
            import_module("numpy").frombuffer(raw, dtype="<f4").reshape(len(texts), 768)
        )

    return Provider("qmd-2.9.0-neutral-v1:" + DIGEST, 768, encode)
