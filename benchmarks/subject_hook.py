"""Disposable, single-passage retrieval policy. No change to the installed product."""

from contextlib import closing
from datetime import UTC, datetime
from typing import Any

from benchmarks.attribute import checked
from benchmarks.subjects import group, parse, select
from lore.memory import Memory
from lore.recall import Ranking, pack
from lore.records import Records, read_bytes
from lore.retrieval import TOKEN_BUDGET
from lore.storage import Conflict
from lore.vectors import Provider

GAP = 0.05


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
        groups = group({k: r[4] for k, r in eligible.items()})
        views = {
            k: text
            for index in groups.values()
            for text, keys in index.items()
            for k in keys
        }
        request = parse(query, set(groups))
        if request is None:
            return Ranking([], [], [], [], "", False)
        scores, indices = view.index.search(
            provider.normalized(list(request.clauses)), len(rows)
        )
        ranks: dict[str, list[tuple[str, float]]] = {}
        for clause, values, order in zip(request.clauses, scores, indices, strict=True):
            best: dict[str, float] = {}
            for v, i in zip(values, order, strict=True):
                key = rows[int(i)][1]
                if views.get(key):
                    best.setdefault(views[key], float(v))
            ranks[clause] = sorted(best.items(), key=lambda pair: (-pair[1], pair[0]))
        keys = select(request, groups, ranks, GAP)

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

        return pack(keys, [], keys, {k: eligible[k][:5] for k in keys}, resolve, budget)
