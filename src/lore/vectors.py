"""Project-local queue and content-addressed vectors. No network access."""

import hashlib
import json
import sqlite3
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from importlib import import_module
from itertools import batched
from pathlib import Path
from typing import Any

from filelock import FileLock

from lore.artifacts import MANIFEST, VARIANTS, inputs, verify_variant
from lore.memory import Metadata
from lore.onnx import onnx_encoder
from lore.records import Records, check_path
from lore.retrieval import MODEL
from lore.runtime import wait_seconds
from lore.storage import Conflict, directory


@dataclass(frozen=True)
class Provider:
    identity: str
    dimension: int
    encode: Callable[[list[str]], Any]

    # Retain only one verified project generation. Do not cache memory bodies.
    access: dict[tuple[Path, Path, str, str], dict[str, tuple[Path, Metadata]]] = field(
        default_factory=dict[
            tuple[Path, Path, str, str], dict[str, tuple[Path, Metadata]]
        ],
        compare=False,
        repr=False,
    )

    def normalized(self, texts: list[str]) -> Any:
        np = import_module("numpy")
        matrix = np.array(self.encode(texts), dtype="float32", order="C", copy=True)
        if matrix.shape != (len(texts), self.dimension):
            raise ValueError("Dimensão vetorial inválida.")
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or (norms <= 0).any():
            raise ValueError("Vetor inválido.")
        return matrix / norms


def local(root: Path, variant: str = MODEL) -> Provider:
    dimensions = {MODEL: 1024, "mini-uint8": 384}
    dim = dimensions[variant]
    verify_variant(root, variant)
    name, _ = VARIANTS[variant]
    identity = json.dumps(
        [variant, MANIFEST[name].revision, inputs(variant), "onnx-cpu-v1", dim],
        sort_keys=True,
    )
    np = import_module("numpy")
    embed = onnx_encoder(root, variant, np)
    if variant == "mini-uint8":
        # Dynamic quantization changes with batch neighbors. Cache by text only.
        def single(texts: list[str]) -> Any:
            return np.concatenate([embed([text]) for text in texts])

        return Provider(identity + ":single", dim, single)
    return Provider(identity, dim, embed)


def cache_path(records: Records, provider: Provider) -> Path:
    config = json.dumps(
        [
            records.project,
            provider.identity,
            provider.dimension,
            "sections-v1",
            "l2-f32-v1",
        ]
    )
    key = hashlib.sha256(config.encode()).hexdigest()
    folder = directory(records.private.parent / "vectors")
    path = folder / f"{key}.sqlite"
    for suffix in ("", "-journal", "-wal", "-shm", ".lock"):
        candidate = folder / (path.name + suffix)
        check_path(candidate.absolute())
        if candidate.exists() and (
            not candidate.is_file() or candidate.stat().st_nlink != 1
        ):
            raise Conflict("Cache vetorial redirecionado.")
    return path


@dataclass
class Vectors:
    index: Any
    computed: int


def build_vectors(
    records: Records, provider: Provider, texts: Sequence[str]
) -> Vectors:
    """Order matches the supplied snapshot. A NULL vector is a pending job."""
    np = import_module("numpy")
    faiss = import_module("faiss")
    index = faiss.IndexFlatIP(provider.dimension)
    path = cache_path(records, provider)
    keys = [
        hashlib.sha256(path.stem.encode() + text.encode()).hexdigest() for text in texts
    ]
    unique = dict(zip(keys, texts, strict=True))
    computed = 0
    with FileLock(str(path) + ".lock", timeout=wait_seconds.get(5)):
        path.touch(mode=0o600, exist_ok=True)
        with closing(sqlite3.connect(path)) as db:
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS jobs (digest TEXT PRIMARY KEY, vector BLOB, checksum TEXT)"
                )
                db.execute("CREATE TEMP TABLE live (digest TEXT PRIMARY KEY)")
                db.executemany("INSERT INTO live VALUES (?)", ((k,) for k in unique))
                db.execute(
                    "DELETE FROM jobs WHERE digest NOT IN (SELECT digest FROM live)"
                )
                db.execute("INSERT OR IGNORE INTO jobs(digest) SELECT digest FROM live")
            pending: list[str] = []
            vectors: dict[str, bytes] = {}
            for key, data, checksum in db.execute(
                "SELECT digest,vector,checksum FROM jobs ORDER BY digest"
            ):
                if (
                    not isinstance(data, bytes)
                    or len(data) != 4 * provider.dimension
                    or hashlib.sha256(key.encode() + data).hexdigest() != checksum
                ):
                    pending.append(key)
                else:
                    vectors[key] = data
            for batch in batched(pending, 8):
                matrix = provider.normalized([unique[k] for k in batch])
                with db:
                    for key, row in zip(batch, matrix, strict=True):
                        data = row.tobytes()
                        checksum = hashlib.sha256(key.encode() + data).hexdigest()
                        db.execute(
                            "UPDATE jobs SET vector=?,checksum=? WHERE digest=?",
                            (data, checksum, key),
                        )
                        vectors[key] = data
                        computed += 1
            for group in batched(keys, 512):
                index.add(
                    np.frombuffer(
                        b"".join(vectors[key] for key in group), dtype=np.float32
                    ).reshape(len(group), provider.dimension)
                )
    return Vectors(index, computed)
