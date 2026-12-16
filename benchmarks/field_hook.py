"""Disposable, single-passage retrieval policy. No change to the installed product."""

import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from typing import Any

from benchmarks.attribute import checked
from benchmarks.rank_tools import fuse, mmr
from lore.memory import Memory
from lore.recall import Ranking, pack
from lore.records import Records, read_bytes
from lore.retrieval import TOKEN_BUDGET
from lore.storage import Conflict
from lore.vectors import Provider

CODE = re.compile(r"(?<![\w-])[a-z]{2,}-[0-9]+(?![\w-])")


def select(query: str, ranked: list[str], texts: dict[str, str]) -> list[str]:
    codes = set(CODE.findall(query.casefold()))
    if len(codes) != 1:
        return []
    return [k for k in ranked if codes == set(CODE.findall(texts[k].casefold()))]


def recall(
    records: Records,
    provider: Provider,
    query: str,
    *,
    shared_only: bool = False,
    budget: int = TOKEN_BUDGET,
    now: datetime | None = None,
) -> Ranking:
    if not shared_only or len(query) > 2048 or not 0 < budget <= TOKEN_BUDGET:
        raise ValueError("Shared synthetic trial only")
    with checked(records, provider) as view, closing(view.connect()) as db:
        instant = now or datetime.now(UTC)
        ts = instant.timestamp()
        rows = db.execute(
            "SELECT c.rowid,c.memory,c.ordinal,f.revision,s.content,f.path,s.title,f.status,f.visibility,f.start,f.end FROM chunks c JOIN files f ON f.id=c.memory JOIN search s ON s.rowid=c.rowid ORDER BY c.rowid"
        ).fetchall()
        if len(rows) != view.index.ntotal or any(
            r[2] != 0 or r[6] != "—" for r in rows
        ):
            raise Conflict("Expected one neutral section per source")
        eligible = {
            r[1]: r
            for r in rows
            if r[7] == "active"
            and r[8] == "shared"
            and r[9] <= ts
            and (r[10] is None or ts < r[10])
        }
        codes = set(CODE.findall(query.casefold()))
        if len(codes) != 1:
            return Ranking([], [], [], [], "", False)
        texts = {k: r[4] for k, r in eligible.items()}
        with closing(sqlite3.connect(":memory:")) as temp:
            temp.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED,body)")
            temp.executemany("INSERT INTO docs VALUES (?,?)", texts.items())
            expression = " OR ".join(f'"{word}"' for word in re.findall(r"\w+", query))
            lexical = [
                k
                for (k,) in temp.execute(
                    "SELECT id FROM docs WHERE docs MATCH ? ORDER BY rank,id LIMIT 128",
                    (expression,),
                )
            ]
        _, indices = view.index.search(provider.normalized([query]), len(rows))
        dense = [rows[int(i)][1] for i in indices[0] if rows[int(i)][1] in eligible][
            :128
        ]
        fused = fuse(lexical, dense, depth=128)
        keys = select(query, mmr(fused, texts, weight=0.75), texts)

        def resolve(key: str) -> Memory:
            row: Any = eligible[key]
            path = records.private.parent / row[5]
            if path.parent != records.shared or path.suffix != ".md":
                raise Conflict("Invalid source")
            note = records.from_file(path, read_bytes(path))
            if (
                str(note.metadata.id) != key
                or note.metadata.visibility != "shared"
                or not note.metadata.current(instant)
            ):
                raise Conflict("Evidence changed")
            return note

        return pack(
            keys, lexical, dense, {k: eligible[k][:5] for k in keys}, resolve, budget
        )
