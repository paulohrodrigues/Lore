"""Trace frozen v1 ranks on synthetic development data only."""

import argparse
import json
import re
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from benchmarks.fts5 import AS_OF, ROOT, Case, materialize
from benchmarks.scale import sample
from lore.recall import recall
from lore.retrieval import CONTEXT, WINDOW, accepts
from lore.snapshot import snapshot
from lore.vectors import Provider, local


def rank(items: list[str], key: str) -> int | None:
    return items.index(key) + 1 if key in items else None


def diagnose(root: Path, size: int, provider: Provider) -> list[dict[str, Any]]:
    docs = sample(size)
    texts = {d.id: d.text for d in docs}
    records, ids = materialize(root, "loja", docs)
    cases = [
        c
        for line in (ROOT / "queries.jsonl").read_text(encoding="utf-8").splitlines()
        if (c := Case.model_validate_json(line)).split == "dev"
    ]
    if any(c.project != "loja" or len(c.expected) > 1 for c in cases):
        raise ValueError("Expected single-source development questions")
    with snapshot(records, provider) as view, closing(view.connect()) as db:
        keys = [r[0] for r in db.execute("SELECT memory FROM chunks ORDER BY rowid")]
        if len(keys) != size or set(keys) != set(ids):
            raise ValueError("Expected one active passage per note")
        queries: list[tuple[list[str], list[str], dict[str, float]]] = []
        for case in cases:
            terms = re.findall(r"[^\W_]+", case.query)
            expression = " AND ".join(f'"{term}"' for term in terms)
            strict = [
                r[0]
                for r in db.execute(
                    "SELECT c.memory FROM search JOIN chunks c ON c.rowid=search.rowid "
                    "WHERE search MATCH ? ORDER BY bm25(search,3.0,1.0),c.memory,c.ordinal",
                    (expression,),
                )
            ]
            scores, positions = view.index.search(
                provider.normalized([case.query]), size
            )
            values = {
                keys[int(i)]: float(s)
                for i, s in zip(positions[0], scores[0], strict=True)
            }
            dense = sorted(keys, key=lambda k: (-values[k], k))
            queries.append((strict, dense, values))

    result: list[dict[str, Any]] = []
    for n, (case, (strict, dense, values)) in enumerate(
        zip(cases, queries, strict=True), 1
    ):
        actual = recall(records, provider, case.query, now=AS_OF)
        if actual.lexical != strict[:WINDOW] or actual.dense != dense[:WINDOW]:
            raise ValueError("Diagnostic rankings diverged from production")
        peak = values[dense[0]]
        expected = case.expected[0] if case.expected else None
        hybrid = [ids[k] for k in actual.hybrid]
        delivered = [ids[k] for k in actual.delivered]
        trace: dict[str, Any] = {
            "case": n,
            "expected": expected,
            "peak": round(peak, 6),
            "accepted": accepts(peak),
            "strict_hits": len(strict),
            "dense_duplicates": WINDOW - len({texts[ids[k]] for k in dense[:WINDOW]}),
            "delivered": delivered,
            "truncated": actual.truncated,
        }
        if expected:
            key = next(k for k, v in ids.items() if v == expected)
            pos = rank(hybrid, expected)
            if expected in delivered:
                stage = "delivered"
            elif pos is not None:
                stage = "budget" if len(delivered) < CONTEXT else "context limit"
            elif key in strict[:WINDOW] or (accepts(peak) and key in dense[:WINDOW]):
                stage = "fusion"
            elif not accepts(peak) and key in dense[:WINDOW]:
                stage = "threshold"
            else:
                stage = "window"
            trace.update(
                stage=stage,
                lexical=rank(strict, key),
                dense=rank(dense, key),
                distinct_dense=len(
                    {texts[ids[k]] for k in dense[: dense.index(key) + 1]}
                ),
                cosine=round(values[key], 6),
                hybrid=pos,
                section=0 if expected in delivered else None,
            )
        else:
            trace["stage"] = "false positive" if delivered else "abstained"
        result.append(trace)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model = local(args.models)
    with TemporaryDirectory() as tmp:
        data: dict[int, list[dict[str, Any]]] = {}
        for count in (1000, 2111, 10000):
            base = Path(tmp) / str(count)
            base.mkdir()
            data[count] = diagnose(base, count, model)
        args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
