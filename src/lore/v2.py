"""Hybrid selection over distinct, eligible Markdown sections."""

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from lore.recall import Ranking, pack
from lore.records import Records, read_bytes
from lore.retrieval import CONTEXT, TOKEN_BUDGET
from lore.rewrite import (
    comparison_supported,
    focus_queries,
    subject,
    supported_titles,
    title_hit,
)
from lore.snapshot import snapshot
from lore.storage import Conflict
from lore.vectors import Provider

CODE = re.compile(r"(?<![\w-])[a-z]{2,}-[0-9]+(?![\w-])", re.IGNORECASE)
DEPTH = 128


@dataclass(frozen=True)
class Passage:
    uid: str
    ordinal: int
    revision: str
    body: str
    title: str
    path: str

    @property
    def text(self) -> str:
        return self.body if self.title == "—" else f"{self.title}\n{self.body}"


def rerank(lexical: list[int], dense: list[int], pool: dict[int, Passage]) -> list[int]:
    # Reciprocal rank fusion followed by maximal marginal relevance.
    scores: dict[int, float] = {}
    for ranking in (lexical, dense):
        for pos, key in enumerate(ranking, 1):
            scores[key] = scores.get(key, 0) + 1 / (60 + pos)
    seeds = sorted(scores, key=lambda i: (-scores[i], pool[i].uid, pool[i].ordinal))[
        :DEPTH
    ]
    words = {i: set(re.findall(r"\w+", pool[i].text.casefold())) for i in seeds}
    relevance = {k: 1 - i / len(seeds) for i, k in enumerate(seeds)}
    overlap = dict.fromkeys(seeds, 0.0)
    results: list[int] = []
    while overlap and len(results) < 32:
        chosen = max(overlap, key=lambda i: 0.75 * relevance[i] - 0.25 * overlap[i])
        del overlap[chosen]
        results.append(chosen)
        a = words[chosen]
        for i in overlap:
            b = words[i]
            overlap[i] = max(overlap[i], len(a & b) / max(1, len(a | b)))
    return results


def eligible(
    db: sqlite3.Connection, total: int, instant: datetime, shared: bool
) -> dict[int, Passage]:
    rows = db.execute(
        "SELECT c.memory,c.ordinal,f.revision,s.content,s.title,f.path,f.status,f.visibility,f.start,f.end "
        "FROM chunks c JOIN files f ON f.id=c.memory JOIN search s ON s.rowid=c.rowid ORDER BY c.rowid"
    )
    ts = instant.timestamp()
    seen: set[tuple[str, str]] = set()
    pool: dict[int, Passage] = {}
    count = 0
    for row in rows:
        i = count
        count += 1
        if (
            row[6] != "active"
            or (shared and row[7] != "shared")
            or row[8] > ts
            or (row[9] is not None and row[9] <= ts)
        ):
            continue
        key = (row[4], row[3])
        if key not in seen:
            pool[i] = Passage(*row[:6])
            seen.add(key)
    if count != total:
        raise Conflict("Snapshot inconsistent.")
    return pool


def focused_matches(
    db: sqlite3.Connection,
    query: str,
    expressions: list[str],
    pool: dict[int, Passage],
    scores: dict[int, float],
) -> list[int]:
    """Require unique, corroborated evidence for each requested aspect."""
    matches: dict[str, int] = {}
    peak = max(scores.values())
    for expression in expressions:
        rows = [
            i
            for (i,) in db.execute(
                "SELECT rowid FROM docs WHERE docs MATCH ? LIMIT 9", (expression,)
            )
        ]
        if len(rows) > 8 or len({pool[i].uid for i in rows}) != 1:
            return []
        key = max(rows, key=scores.__getitem__)
        score = scores[key]
        if expression.startswith("title :") and score < 0.46:
            return []
        if score < 0.40 or score < peak - 0.14:
            # Relax only for a clear winner on a single question.
            other = max(
                (s for i, s in scores.items() if pool[i].uid != pool[key].uid),
                default=0,
            )
            if len(expressions) != 1 or score < 0.32:
                return []
            if score - other < 0.15 and not (
                score > other and comparison_supported(query, pool[key].body)
            ):
                return []
        matches[pool[key].uid] = key
    return list(matches.values()) if len(matches) == len(expressions) else []


def choose(
    pool: dict[int, Passage],
    index: Any,
    queries: Provider,
    query: str,
    terms: list[str],
    trace: dict[str, Any] | None = None,
) -> tuple[list[int], list[int], list[int]]:
    codes = set(CODE.findall(query.casefold()))
    scoped = CODE.sub(" ", query).strip()
    masked = bool(
        codes
        and re.search(r"[^\W_]{3,}", scoped)
        and scoped.casefold() not in {"and", "versus", "compare"}
    )
    # Scope before the depth cut so unrelated IDs cannot crowd out matches.
    matches = (
        {
            i: codes.intersection(CODE.findall(p.text.casefold()))
            for i, p in pool.items()
        }
        if codes
        else {}
    )
    candidates = {i: p for i, p in pool.items() if matches[i]} if codes else pool
    if trace is not None:
        trace.update(
            eligible=len(pool),
            scoped=len(candidates),
            candidates=[],
            rewrite="not_needed",
        )
    if not candidates:
        return [], [], []
    scores, ranks = index.search(
        queries.normalized([query, scoped] if masked else [query]), index.ntotal
    )
    full = [int(i) for i in ranks[0] if i in candidates]
    dense = full[:DEPTH]
    aspect = 1 if masked else 0
    similarity = {
        int(i): float(s)
        for i, s in zip(ranks[aspect], scores[aspect], strict=True)
        if i in pool
    }
    peak = max(similarity.values())
    # Preserve a fallback per code before either global ranking cutoff.
    minimum = max(0.36, peak - 0.23) if masked else -1.0
    fallback: list[int] = []
    if len(codes) > 1:
        uncovered = codes.copy()
        for i in full:
            if similarity[i] >= minimum and uncovered.intersection(matches[i]):
                fallback.append(i)
                uncovered.difference_update(matches[i])
                if not uncovered:
                    break
    with closing(sqlite3.connect(":memory:")) as temp:
        temp.execute("CREATE VIRTUAL TABLE docs USING fts5(title,body)")
        temp.executemany(
            "INSERT INTO docs(rowid,title,body) VALUES (?,?,?)",
            ((i, p.title, p.body) for i, p in candidates.items()),
        )
        expression = " OR ".join(f'"{term}"' for term in terms)
        lexical = [
            i
            for (i,) in temp.execute(
                "SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY rank,rowid LIMIT ?",
                (expression, DEPTH),
            )
        ]
        ranked = rerank(lexical, dense, candidates)
        selected: list[int] = []
        reasons: dict[int, str] = {}
        floor = minimum if codes else max(0.50, peak - 0.14)

        for i in ranked:
            text = pool[i].text.casefold()
            if similarity[i] >= floor or (codes and not masked):
                reasons[i] = "identifier" if codes and not masked else "semantic"
            elif not codes and query.casefold() in text:
                reasons[i] = "literal"
            else:
                reasons[i] = "below_threshold"
                continue
            selected.append(i)
        if not selected and not codes:
            topic = subject(query)
            hit = title_hit(topic, ((i, p.uid, p.title) for i, p in candidates.items()))
            if hit:
                key, reason = hit
                selected.append(key)
                reasons[key] = reason
            if trace is not None:
                trace["rewrite"] = (
                    hit[1]
                    if hit
                    else ("no_unique_title" if topic else "not_applicable")
                )

        if not codes:
            for key in supported_titles(
                query, ((i, p.uid, p.title) for i, p in pool.items()), similarity
            ):
                if key not in selected:
                    selected.append(key)
                    reasons[key] = "supported_title"

        if not codes:
            expressions = focus_queries(query)
            if expressions and (not selected or len(expressions) == 2):
                extra = focused_matches(
                    temp, query, expressions, candidates, similarity
                )
                seen = {pool[i].uid for i in selected}
                for i in extra:
                    if pool[i].uid not in seen:
                        selected.append(i)
                        reasons[i] = "focused_terms"
                        if trace is not None:
                            trace["rewrite"] = "focused_terms"
    if len(codes) > 1:
        # Reserve the first relevant passage per requested identifier.
        missing = codes.copy()
        first: list[int] = []
        for i in selected + fallback:
            if missing.intersection(matches[i]):
                missing.difference_update(matches[i])
                first.append(i)
        selected = first + [i for i in selected if i not in first]
    if trace is not None:
        trace.update(
            lexical=len(lexical),
            dense=len(dense),
            threshold=round(floor, 6) if masked or not codes else None,
            score_query="without_codes" if masked else "original",
            candidates=[
                {
                    "position": n,
                    "score": round(similarity[i], 6),
                    "lexical": i in lexical,
                    "decision": reasons.get(i, "identifier_fallback"),
                }
                for n, i in enumerate(dict.fromkeys([*ranked, *selected]), 1)
            ],
        )
    return lexical, dense, selected


def deliver(
    records: Records,
    pool: dict[int, Passage],
    order: list[int],
    shared: bool,
    instant: datetime,
    budget: int,
) -> Ranking:
    hybrid: list[str] = []
    delivered: list[str] = []
    paths: list[Path] = []
    context = ""
    truncated = False
    # Preserve every direct hit before spending spare budget on provenance.
    queue = order.copy()
    linked: set[str] = set()
    first: dict[str, int] = {}
    for position, i in enumerate(queue):
        passage = pool[i]
        uid = passage.uid
        if uid not in hybrid:
            hybrid.append(uid)
        if len(delivered) >= CONTEXT or budget <= 0:
            truncated = True
            break
        path = records.private.parent / Path(passage.path)
        if (
            path.parent not in (records.private, records.shared)
            or path.suffix.lower() != ".md"
        ):
            raise Conflict("Invalid evidence path.")
        note = records.from_file(path, read_bytes(path))
        if (
            str(note.metadata.id) != uid
            or not note.metadata.current(instant)
            or (shared and note.metadata.visibility != "shared")
        ):
            raise Conflict("Evidence changed.")
        item = pack(
            [uid],
            [],
            [],
            {uid: (None, uid, passage.ordinal, passage.revision, passage.body)},
            lambda _, n=note: n,
            budget,
        )
        context += item.context
        budget -= len(item.context.encode())
        delivered.extend(item.delivered)
        if item.delivered:
            paths.append(path)
            if position < len(order) and not item.truncated and len(linked) < 2:
                for source in note.metadata.sources:
                    try:
                        ref = str(UUID(source))
                    except ValueError:
                        continue
                    if not first:
                        for number, candidate in pool.items():
                            first.setdefault(candidate.uid, number)
                    if (
                        ref in first
                        and ref not in linked
                        and all(pool[n].uid != ref for n in order)
                    ):
                        queue.append(first[ref])
                        linked.add(ref)
                        if len(linked) == 2:
                            break
        truncated |= item.truncated
        if item.truncated:
            break
    return Ranking([], [], hybrid, delivered, context, truncated, tuple(paths))


def retrieve(
    records: Records,
    documents: Provider,
    queries: Provider,
    query: str,
    *,
    shared_only: bool = False,
    budget: int = TOKEN_BUDGET,
    now: datetime | None = None,
    trace: dict[str, Any] | None = None,
) -> Ranking:
    terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query)))[:64]
    if not 0 < budget <= TOKEN_BUDGET or len(query) > 2048:
        raise ValueError("Invalid retrieval request")
    if trace is not None:
        trace.update(outcome="empty", eligible=0, candidates=[])
    if not terms:
        return Ranking([], [], [], [], "", False)
    with (
        snapshot(records, documents, read_only_hit=True) as view,
        closing(view.connect()) as db,
    ):
        instant = now or datetime.now(UTC)
        pool = eligible(db, view.index.ntotal, instant, shared_only)
        if not pool:
            return Ranking([], [], [], [], "", False)
        lex, dense, order = choose(pool, view.index, queries, query, terms, trace)
        result = deliver(records, pool, order, shared_only, instant, budget)
        if trace is not None:
            trace.update(
                outcome="truncated"
                if result.truncated
                else "delivered"
                if result.delivered
                else "empty",
                delivered=len(result.delivered),
                budget_bytes=budget,
            )
        return replace(
            result,
            lexical=list(dict.fromkeys(pool[i].uid for i in lex)),
            dense=list(dict.fromkeys(pool[i].uid for i in dense)),
        )
