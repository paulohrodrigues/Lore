"""Advisory semantic candidates. A high score also occurs for opposite claims."""

from datetime import UTC, datetime
from itertools import batched
from typing import Any

from filelock import FileLock

from lore.codex import private_access, session_lock, validate_notes
from lore.records import Records, read_bytes
from lore.storage import Conflict
from lore.vectors import Provider


def eligible(records: Records) -> dict[str, tuple[str, str]]:
    now = datetime.now(UTC)
    docs: dict[str, tuple[str, str]] = {}
    for _, m in records.validated_files():
        meta = m.metadata
        if (
            meta.visibility == "private"
            and meta.type == "decisional"
            and meta.claim_kind == "decision"
            and meta.current(now)
        ):
            docs[str(meta.id)] = (m.revision, m.body.strip()[:1000])
    return docs


def compare(
    records: Records, data: bytes, provider: Provider, minimum: float = 0.8
) -> list[list[dict[str, Any]]]:
    notes = validate_notes(records, data)
    if not 0 <= minimum <= 1:
        raise ValueError
    lock = FileLock(str(records.private.parent / "records.lock"), timeout=5)
    path = records.private.parent / "codex.json"
    with session_lock(records), lock:
        private_access(records)
        grant = read_bytes(path)
        docs = eligible(records)
    candidates: list[list[dict[str, Any]]] = [[] for _ in notes]
    queries = provider.normalized(
        [f"# {n.title}\n\n{n.text.strip()}"[:1000] for n in notes]
    )
    for group in batched(docs, 16):
        matrix = provider.normalized([docs[k][1] for k in group])
        for row, scores in zip(candidates, queries @ matrix.T, strict=True):
            for key, score in zip(group, scores, strict=True):
                if float(score) >= minimum:
                    row.append(
                        {
                            "id": key,
                            "revision": docs[key][0],
                            "score": min(float(score), 1.0),
                            "status": "review",
                        }
                    )
            row.sort(key=lambda x: (-x["score"], x["id"]))
            del row[5:]
    with session_lock(records), lock:
        private_access(records)
        if grant != read_bytes(path) or docs != eligible(records):
            raise Conflict("Access or records changed. Retry comparison.")
        return candidates
