"""Candidate ablations on approved synthetic development projects only."""

import argparse
import json
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from benchmarks.diversity import Diversifier
from benchmarks.evidence import generate
from benchmarks.fts5 import ROOT, Case, materialize
from benchmarks.prepare import memory
from benchmarks.scale import sample
from lore.evaluation import Document, metrics
from lore.records import Records
from lore.retrieval import MIN_COSINE, WINDOW
from lore.snapshot import snapshot
from lore.vectors import Provider, local


def collapse(keys: list[str], texts: dict[str, str]) -> list[str]:
    representatives: dict[str, str] = {}
    for k in keys:
        representatives.setdefault(texts[k], k)
    return list(representatives.values())


def rrf(lists: list[list[str]], limit: int) -> list[str]:
    score: dict[str, float] = defaultdict(float)
    for ranking in lists:
        for position, k in enumerate(ranking[:limit], 1):
            score[k] += 1 / (60 + position)
    return sorted(score, key=lambda k: (-score[k], k))[:WINDOW]


def lexical(db: sqlite3.Connection, prompt: str, partial: bool = False) -> list[str]:
    terms = re.findall(r"[^\W_]+", prompt)
    if not terms:
        return []
    expression = (" OR " if partial else " AND ").join(f'"{term}"' for term in terms)
    return [
        r[0]
        for r in db.execute(
            "SELECT c.memory FROM search JOIN chunks c ON c.rowid=search.rowid WHERE search MATCH ? ORDER BY bm25(search,3.0,1.0),c.memory,c.ordinal",
            (expression,),
        )
    ]


def scoped(prompt: str, texts: dict[str, str], ranking: list[str]) -> list[str]:
    phrases = re.findall(r"\b(?:[A-Z]{2,}-\d+|[A-Z][a-z]+(?: [A-Z][a-z]+)+)\b", prompt)
    if not phrases:
        return ranking
    pattern = re.compile(
        r"\b(?:" + "|".join(map(re.escape, phrases)) + r")\b", re.IGNORECASE
    )
    return [key for key in ranking if pattern.search(texts[key])]


def evaluate(
    model: Provider, folder: Path, documents: list[Document], cases: list[Case]
) -> dict[str, Any]:
    if any(c.split != "dev" for c in cases):
        raise ValueError("Development only")
    if documents[0].project == "loja":
        records, ids = materialize(folder, "loja", documents)
    else:
        dev = generate()
        records = Records(dev.name, folder / "private", folder / "shared")
        records.private.mkdir()
        records.shared.mkdir()
        ids = {}
        for note in dev.notes:
            item = memory(dev, note)
            target = records.private if note.state == "private" else records.shared
            with (target / f"{item.metadata.id}.md").open("xb") as f:
                f.write(item.render())
            if note.state == "shared":
                ids[str(item.metadata.id)] = note.key
    bodies = {doc.id: doc.text for doc in documents}
    texts = {key: bodies[value] for key, value in ids.items()}
    diversify = Diversifier(texts)
    results: dict[str, list[tuple[list[str], list[str]]]] = defaultdict(list)
    with snapshot(records, model) as view, closing(view.connect()) as db:
        keys = [r[0] for r in db.execute("SELECT memory FROM chunks ORDER BY rowid")]
        if len(keys) != len(set(keys)) or not set(ids) <= set(keys):
            raise ValueError("Expected a single passage per eligible source")
        for case in cases:
            strict = [k for k in lexical(db, case.query) if k in ids]
            partial = [k for k in lexical(db, case.query, True) if k in ids]
            scores, indices = view.index.search(
                model.normalized([case.query]), len(keys)
            )
            score = {
                keys[int(i)]: float(s)
                for i, s in zip(indices[0], scores[0], strict=True)
            }
            ordered = sorted(ids, key=lambda key: (-score[key], key))
            dense = ordered if score[ordered[0]] >= MIN_COSINE else []

            def add(
                name: str, ranked: list[str], expected: list[str] = case.expected
            ) -> None:
                results[name].append((expected, [ids[k] for k in ranked]))

            for limit in (50, 100, 250):
                add(f"rrf-{limit}", rrf([strict, dense], limit))
                add(
                    f"group-{limit}",
                    rrf([collapse(strict, texts), collapse(dense, texts)], limit),
                )
            groups = [
                collapse(strict, texts),
                collapse(scoped(case.query, texts, dense), texts),
            ]
            add("scope-group", rrf(groups, 50))
            topics = diversify.topics([case.query], partial[:250], True)
            add("rare", rrf([strict, dense, topics], 50))
            add(
                "scope-group-rare",
                rrf([*groups, scoped(case.query, texts, topics)], 50),
            )
            add("partial", rrf([strict, dense, partial], 50))
            add("scope", rrf([strict, scoped(case.query, texts, dense)], 50))
            add(
                "scope-partial",
                rrf(
                    [
                        strict,
                        scoped(case.query, texts, dense),
                        scoped(case.query, texts, partial),
                    ],
                    50,
                ),
            )
            for threshold in (0.55, 0.6, 0.65, 0.7, 0.75):
                add(
                    f"cut-{threshold}",
                    rrf(
                        [strict, ordered if score[ordered[0]] >= threshold else []], 50
                    ),
                )
    return {
        name: {
            "metrics": metrics(rows),
            "complete": sum(bool(exp) and set(exp) <= set(got) for exp, got in rows),
            "missed": [
                i for i, (exp, got) in enumerate(rows, 1) if not set(exp) <= set(got)
            ],
            "false_positive_cases": [
                i for i, (exp, got) in enumerate(rows, 1) if not exp and got
            ],
        }
        for name, rows in results.items()
    }


def inputs(repeats: bool) -> tuple[list[Document], list[Case]]:
    if repeats:
        return sample(10000), [
            c
            for line in (ROOT / "queries.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if (c := Case.model_validate_json(line)).split == "dev"
        ]
    project = generate()
    return [
        Document(id=n.key, project=project.name, text=n.text, status="active")
        for n in project.notes
        if n.state == "shared"
    ], [
        Case(split="dev", project=project.name, query=q.prompt, expected=list(q.keys))
        for q in project.questions
    ]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("models", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--repeats", action="store_true")
    args = cli.parse_args()
    with TemporaryDirectory() as tmp:
        result = evaluate(local(args.models), Path(tmp), *inputs(args.repeats))
        args.output.write_text(json.dumps(result, indent=2) + "\n")
