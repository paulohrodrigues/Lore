"""Project-local retrieval selection, independent of agent authorization."""

import json
import os
from dataclasses import dataclass
from enum import StrEnum
from importlib import import_module
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from lore import recall
from lore.artifacts import MANIFEST, VARIANTS
from lore.records import Records, check_path, read_bytes
from lore.snapshot import digest
from lore.storage import Conflict
from lore.vectors import Provider, local

FOLDER, WEIGHTS = VARIANTS["gemma-q8"]
SHA256 = MANIFEST[FOLDER].files[WEIGHTS]


class Engine(StrEnum):
    V1 = "v1"
    V2 = "v2"


def selected(records: Records) -> Engine:
    path = records.private.parent / "retrieval.json"
    check_path(path)
    if not path.exists():
        return Engine.V1
    data = json.loads(read_bytes(path))
    if data not in ({"engine": "v1"}, {"engine": "v2"}):
        raise ValueError("Invalid retrieval settings")
    return Engine(data["engine"])


def configure(records: Records, engine: Engine) -> None:
    path = records.private.parent / "retrieval.json"
    check_path(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(json.dumps({"engine": engine}).encode())
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


@dataclass(frozen=True)
class Runtime:
    engine: Engine
    documents: Provider
    queries: Provider

    def search(
        self, records: Records, query: str, *, shared_only: bool, budget: int
    ) -> recall.Ranking:
        return self.scoped(
            records, query, shared_only=shared_only, budget=budget, membership=None
        )

    def scoped(
        self,
        records: Records,
        query: str,
        *,
        shared_only: bool,
        budget: int,
        membership: str | None,
    ) -> recall.Ranking:
        if membership is not None:
            from lore.inheritance import retrieve

            result = retrieve(self, records, query, shared_only, budget, membership)
        else:
            result = self.single(records, query, shared_only, budget)
        if selected(records) != self.engine:
            raise Conflict("Retrieval engine changed during search. Retry.")
        return result

    def single(
        self, records: Records, query: str, shared_only: bool, budget: int
    ) -> recall.Ranking:
        if self.engine == Engine.V1:
            result = recall.recall(
                records, self.documents, query, shared_only=shared_only, budget=budget
            )
        else:
            from lore.v2 import retrieve

            result = retrieve(
                records,
                self.documents,
                self.queries,
                query,
                shared_only=shared_only,
                budget=budget,
            )
        return result


def load(engine: Engine, root: Path) -> Runtime:
    if engine == Engine.V1:
        provider = local(root)
        return Runtime(engine, provider, provider)
    model = root.resolve() / FOLDER / WEIGHTS
    if not model.is_file() or digest(model) != SHA256:
        raise Conflict(f"Missing or invalid {WEIGHTS} in the model directory.")
    try:
        llama = import_module("llama_cpp").Llama(
            model_path=str(model),
            n_ctx=2048,
            n_batch=2048,
            # Non-causal embedding batches must fit in a single physical batch.
            n_ubatch=2048,
            n_threads=4,
            n_threads_batch=4,
            embedding=True,
            verbose=False,
        )
    except (ImportError, RuntimeError, OSError, ValueError) as exc:
        raise Conflict(
            "Install the v2 dependency group and verify the local model."
        ) from exc

    def embed(texts: list[str]) -> Any:
        return llama.embed(texts, normalize=True)

    def documents(texts: list[str]) -> Any:
        return embed([f"title: — | text: # —\n\n{text}\n" for text in texts])

    def queries(texts: list[str]) -> Any:
        return embed([f"task: search result | query: {text}" for text in texts])

    key = "embeddinggemma:llama-cpp-python-0.3.38:neutral-v1:" + SHA256
    return Runtime(
        engine, Provider(key, 768, documents), Provider(key + ":query", 768, queries)
    )
