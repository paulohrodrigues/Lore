"""Hybrid retrieval over one verified, project-local generation."""

import json
import re
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path
from typing import Any

from lore.index import sections
from lore.memory import Memory
from lore.records import Records, read_bytes
from lore.retrieval import CONTEXT, TOKEN_BUDGET, WINDOW, fuse
from lore.snapshot import fingerprint, snapshot
from lore.storage import Conflict
from lore.vectors import Provider


@dataclass(frozen=True)
class Ranking:
    lexical: list[str]
    dense: list[str]
    hybrid: list[str]
    delivered: list[str]
    context: str
    truncated: bool
    paths: tuple[Path, ...] = ()
    workspace_error: bool = False


def recall(
    records: Records,
    provider: Provider,
    query: str,
    *,
    shared_only: bool = False,
    budget: int = TOKEN_BUDGET,
    now: datetime | None = None,
) -> Ranking:
    if not 0 < budget <= TOKEN_BUDGET or len(query) > 2048:
        raise ValueError("Limite inválido.")
    terms = re.findall(r"[^\W_]+", query)
    if len(terms) > 64:
        raise ValueError("Consulta longa.")
    if not terms:
        return Ranking([], [], [], [], "", False)
    expression = " AND ".join(f'"{term}"' for term in terms)
    with (
        snapshot(records, provider) as view,
        closing(view.connect()) as db,
    ):
        instant = now or datetime.now(UTC)
        cache_key = (
            records.private.absolute(),
            records.shared.absolute(),
            records.project,
            view.source,
        )
        metadata = provider.access.get(cache_key)
        if metadata is None:
            metadata = {
                str(m.metadata.id): (path, m.metadata)
                for path, m in records.validated_files()
            }
            if fingerprint(records) != view.source:
                raise Conflict("Memórias alteradas durante validação.")
            provider.access.clear()
            provider.access[cache_key] = metadata
        allowed = {
            key: path
            for key, (path, meta) in metadata.items()
            if meta.current(instant)
            and (not shared_only or meta.visibility == "shared")
        }
        if not allowed:
            return Ranking([], [], [], [], "", False)
        rows = db.execute(
            "SELECT c.rowid,c.memory,c.ordinal,f.revision,s.content FROM chunks c JOIN files f ON f.id=c.memory JOIN search s ON s.rowid=c.rowid ORDER BY c.rowid"
        ).fetchall()
        if len(rows) != view.index.ntotal:
            raise Conflict("Snapshot inconsistente.")
        matches: dict[str, int] = {}
        for key, position in db.execute(
            "SELECT c.memory,c.rowid FROM search JOIN chunks c ON c.rowid=search.rowid WHERE search MATCH ? ORDER BY bm25(search,3.0,1.0),c.memory,c.ordinal",
            (expression,),
        ):
            if key in allowed:
                matches.setdefault(key, position)
        strict = list(matches)[:WINDOW]
        if not rows:
            return Ranking([], [], [], [], "", False)
        scores, indices = view.index.search(provider.normalized([query]), len(rows))
        best: dict[str, tuple[float, int]] = {}
        for score, i in zip(scores[0], indices[0], strict=True):
            key = rows[int(i)][1]
            if key in allowed:
                best.setdefault(key, (float(score), int(i)))
        dense = sorted(best, key=lambda k: (-best[k][0], k))[:WINDOW]
        hybrid = fuse(strict, dense, best[dense[0]][0] if dense else -1)
        selected = {key: rows[pos] for key, (_, pos) in best.items()}
        for row in rows:
            if row[1] in strict and matches[row[1]] == row[0]:
                selected[row[1]] = row

        def verified(key: str) -> Memory:
            path = allowed[key]
            memory = records.from_file(path, read_bytes(path))
            if memory.metadata != metadata[key][1]:
                raise Conflict("Metadados divergentes.")
            return memory

        result = pack(
            hybrid,
            strict,
            dense,
            selected,
            verified,
            budget,
        )
        return replace(result, paths=tuple(allowed[key] for key in result.delivered))


def pack(
    hybrid: list[str],
    strict: list[str],
    dense: list[str],
    selected: dict[str, Any],
    resolve: Callable[[str], Memory],
    budget: int,
) -> Ranking:
    delivered: list[str] = []
    context = ""
    truncated = False
    for key in hybrid:
        if len(delivered) >= CONTEXT:
            break
        _, _, ordinal, revision, body = selected[key]
        memory = resolve(key)
        if (
            memory.revision != revision
            or ordinal < 0
            or next(islice(sections(memory.body), ordinal, None), None) != body
        ):
            raise Conflict("Fonte divergente.")
        item = {
            "id": key,
            "revision": revision,
            "section": ordinal,
            "sources": memory.metadata.sources,
            "title": memory.body.partition("\n")[0][2:],
            "text": body,
        }

        # UTF-8 bytes conservatively bound byte-level BPE tokens, including framing.
        candidate = render(context, item)
        if len(candidate.encode()) > budget:
            truncated = True
            item["text"] = ""
            space = budget - len(render(context, item).encode())
            if space <= 0:
                continue
            low, high = 0, min(space, len(body))
            while low < high:
                middle = (low + high + 1) // 2
                item["text"] = body[:middle]
                if len(render(context, item).encode()) <= budget:
                    low = middle
                else:
                    high = middle - 1
            item["text"] = body[:low]
            candidate = render(context, item)
            if not item["text"] or len(candidate.encode()) > budget:
                continue
        context = candidate
        delivered.append(key)
    return Ranking(
        strict,
        dense,
        hybrid,
        delivered,
        context,
        truncated or len(delivered) < len(hybrid),
    )


def render(context: str, item: dict[str, Any]) -> str:
    data = (
        json.dumps(item, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    return context + "<lore-data>" + data + "</lore-data>\n"
