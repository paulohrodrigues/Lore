"""Experimental entity and attribute intersection. Build only in a trial checkout."""

import re
from collections.abc import Generator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from filelock import FileLock

from lore.memory import Memory
from lore.recall import Ranking, pack
from lore.recall import recall as baseline
from lore.records import Records, read_bytes
from lore.retrieval import TOKEN_BUDGET
from lore.runtime import wait_seconds
from lore.snapshot import Snapshot, fingerprint, load, snapshot
from lore.storage import Conflict, directory
from lore.vectors import Provider, cache_path


def parts(query: str) -> tuple[str, list[str]] | None:
    match = re.fullmatch(
        r"([A-Z]{2,}-[0-9]+|[A-Z][a-z]+(?: [A-Z][a-z]+){1,3})\s*[:—]\s*(.+)",
        query.strip(),
    )
    if not match:
        return None
    questions = [q.strip() + "?" for q in match[2].split("?") if q.strip()]
    if not 1 <= len(questions) <= 3:
        return None
    return match[1], questions


@contextmanager
def checked(records: Records, provider: Provider) -> Generator[Snapshot]:
    # A read-only hit verifies the full source before and after scoring.
    # A miss delegates all recovery and publication to v1.
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        folder = directory(
            directory(records.private.parent / "snapshots")
            / cache_path(records, provider).stem
        )
        source = fingerprint(records)
        try:
            view = load(folder, source, provider)
        except (ValueError, KeyError, TypeError):
            view = None
        if view is not None:
            yield view
            if fingerprint(records) != source:
                raise Conflict("Source changed during retrieval")
            return
    with snapshot(records, provider) as view:
        yield view


def recall(
    records: Records,
    provider: Provider,
    query: str,
    *,
    shared_only: bool = False,
    budget: int = TOKEN_BUDGET,
    now: datetime | None = None,
) -> Ranking:
    split = parts(query)
    if (
        split is None
        or len(query) > 2048
        or not 0 < budget <= TOKEN_BUDGET
        or len(re.findall(r"[^\W_]+", query)) > 64
    ):
        return baseline(
            records, provider, query, shared_only=shared_only, budget=budget, now=now
        )
    entity, questions = split
    pattern = re.compile(r"\b" + re.escape(entity) + r"\b", re.IGNORECASE)
    with checked(records, provider) as view, closing(view.connect()) as db:
        instant = now or datetime.now(UTC)
        ts = instant.timestamp()
        rows = db.execute(
            "SELECT c.rowid,c.memory,c.ordinal,f.revision,s.content,f.path,s.title,f.status,f.visibility,f.start,f.end FROM chunks c JOIN files f ON f.id=c.memory JOIN search s ON s.rowid=c.rowid ORDER BY c.rowid"
        ).fetchall()
        if len(rows) != view.index.ntotal:
            raise Conflict("Inconsistent snapshot")
        allowed = {
            i
            for i, r in enumerate(rows)
            if r[7] == "active"
            and (not shared_only or r[8] == "shared")
            and r[9] <= ts
            and (r[10] is None or ts < r[10])
        }
        if not allowed:
            return Ranking([], [], [], [], "", False)
        matrix = provider.normalized(questions)
        scores, indices = view.index.search(matrix, len(rows))
        selected: dict[str, Any] = {}
        for values, order in zip(scores, indices, strict=True):
            eligible = [
                (float(v), int(i))
                for v, i in zip(values, order, strict=True)
                if int(i) in allowed
            ]
            peak = eligible[0][0]
            for score, i in eligible[:100]:
                if score < 0.40 or peak - score > 0.115:
                    break
                row = rows[i]
                if pattern.search(row[6] + "\n" + row[4]):
                    selected.setdefault(row[1], row)
                    break

        def verified(key: str) -> Memory:
            row = selected[key]
            path = records.private.parent / Path(row[5])
            if (
                path.parent not in (records.shared, records.private)
                or path.suffix.lower() != ".md"
            ):
                raise Conflict("Invalid snapshot path")
            note = records.from_file(path, read_bytes(path))
            meta = note.metadata
            if (
                str(meta.id) != key
                or not meta.current(instant)
                or (shared_only and meta.visibility != "shared")
                or note.body.partition("\n")[0][2:] != row[6]
            ):
                raise Conflict("Selected evidence changed")
            return note

        keys = list(selected)
        return pack(
            keys,
            [],
            keys,
            {key: row[:5] for key, row in selected.items()},
            verified,
            budget,
        )
