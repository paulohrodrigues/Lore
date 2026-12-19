"""Offline pipeline gate and optional local model comparison on Linux."""

import argparse
import json
import os
import resource
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Any
from unittest.mock import patch

from lore import codex, engine
from lore.records import Records
from lore.storage import Storage, initialize
from lore.vectors import Provider

CASES = (
    (
        "Modal de insumo",
        "Criar o insumo na compra sem sair do formulário.",
        "como cadastrar um insumo durante a compra?",
        "insumo",
    ),
    (
        "Rateio de frete",
        "Distribuir o frete por peso como padrão.",
        "qual o padrão do frete?",
        "frete",
    ),
    (
        "Cancelamento de estoque",
        "Exigir motivo e preservar o histórico de estoque.",
        "posso remover o estoque duplicado?",
        "estoque",
    ),
    (
        "Queue retries",
        "Retry queue delivery after seven seconds.",
        "when do we retry the queue?",
        "queue",
    ),
    ("Cache policy", "Expire the cache after one hour.", "cache lifetime?", "cache"),
    (
        "Acceso de usuarios",
        "Revocar el acceso al desactivar una cuenta.",
        "cómo revocar acceso?",
        "acceso",
    ),
)
NEGATIVES = ("Where do we host the email service?", "Como emitir uma nota fiscal?")


def encode(texts: list[str]) -> list[list[float]]:
    return [
        [float(key in text.casefold()) for *_, key in CASES] + [0.01] for text in texts
    ]


def score(
    expected: list[set[int]], saved: set[int], results: list[set[int]]
) -> dict[str, Any]:
    needed = {i for group in expected for i in group}
    hits = eligible = joint = extra = false = negative = positive = 0
    for want, got in zip(expected, results, strict=True):
        extra += len(got - want)
        if not want:
            negative += 1
            false += bool(got)
            continue
        positive += 1
        eligible += len(want & saved)
        hits += len(want & saved & got)
        joint += want <= saved and want <= got
    return {
        "captured": len(needed & saved),
        "required": len(needed),
        "recall_hits": hits,
        "recall_required": eligible,
        "joint_hits": joint,
        "questions": positive,
        "extra": extra,
        "missed_queries": [
            i
            for i, (want, got) in enumerate(zip(expected, results, strict=True))
            if want - got
        ],
        "false_positive_queries": [
            i
            for i, (want, got) in enumerate(zip(expected, results, strict=True))
            if got - want
        ],
        "false_answers": false,
        "unanswerable": negative,
    }


def run(home: Path, models: Path | None) -> dict[str, Any]:
    started = monotonic()
    root = home / "repo"
    root.mkdir()
    with chdir(root), patch.dict(os.environ, XDG_DATA_HOME=str(home / "data")):
        initialize(Storage.LOCAL, None)
        r = Records.open(None)
        engine.configure(r, engine.Engine.V2)
        codex.authorize(r, "all", models or home)
        codex.auto_capture(r, "on")
        for i, (title, text, _, _) in enumerate(CASES):
            payload = json.dumps(
                [{"title": title, "text": text, "source": f"ADR-{i}"}]
            ).encode()
            codex.auto_capture(r, "stage", "trial", payload)
            codex.context(
                {
                    "cwd": str(root),
                    "session_id": "trial",
                    "hook_event_name": "Stop" if i % 2 else "PreCompact",
                },
                monotonic() + 5,
            )
        r = Records.open(None)
        labels = {
            f"# {title}\n\n{text}": i for i, (title, text, _, _) in enumerate(CASES)
        }
        saved = {
            str(m.metadata.id): labels[m.body.strip()]
            for _, m in r.validated_files()
            if m.metadata.visibility == "private"
            and m.metadata.sources == (f"ADR-{labels[m.body.strip()]}",)
        }
        if len(saved) != len(set(saved.values())):
            raise ValueError("Duplicate capture.")
        if models:
            runtime = engine.load(engine.Engine.V2, models)
        else:
            p = Provider("offline-topic-terms", len(CASES) + 1, encode)
            runtime = engine.Runtime(engine.Engine.V2, p, p)
        queries = [q for _, _, q, _ in CASES] + ["insumo e frete", *NEGATIVES]
        expected = [{i} for i in range(len(CASES))] + [{0, 1}, set(), set()]
        if models:
            queries.append("can I change cache security?")
            expected.append(set())
        outputs: list[set[int]] = []
        for q in queries:
            rank = runtime.search(r, q, shared_only=False, budget=1750)
            outputs.append({saved[k] for k in rank.delivered})
        return {
            **score(expected, set(saved.values()), outputs),
            "provider": "gemma" if models else "synthetic",
            "seconds": round(monotonic() - started, 3),
            "peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "disk_bytes": sum(p.stat().st_size for p in home.rglob("*") if p.is_file()),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", type=Path)
    models = parser.parse_args().models
    with TemporaryDirectory() as folder:
        report = run(Path(folder), models.resolve() if models else None)
    print(json.dumps(report))
    if not models and (
        report["captured"] != len(CASES)
        or report["joint_hits"] != len(CASES) + 1
        or report["extra"]
    ):
        raise SystemExit(1)
