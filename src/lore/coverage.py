"""Reconcile an explicit inventory without inferring intent from similarity."""

from collections import Counter
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from filelock import FileLock
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from lore.codex import Queue, effective_matches, private_access, session_lock
from lore.memory import Memory, Text
from lore.records import Records, read_bytes


class Topic(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: Text
    source: Text
    text: str | None = Field(default=None, min_length=1, max_length=32000)
    state: Literal["confirmed", "open", "skipped"] = "confirmed"


def audit(records: Records, session: str | None, data: bytes) -> dict[str, Any]:
    if len(data) > 65536:
        raise ValueError
    topics = TypeAdapter(list[Topic]).validate_json(data)
    if len({(t.title.casefold(), t.text) for t in topics}) != len(topics):
        raise ValueError("Supply each decision once.")
    if len(topics) > 200 or len(
        {(t.title.casefold(), t.source) for t in topics}
    ) != len(topics):
        raise ValueError
    with (
        session_lock(records),
        FileLock(str(records.private.parent / "records.lock"), timeout=5),
    ):
        private_access(records)
        path = records.private.parent / "auto-capture.json"
        pending: set[tuple[str, str, str]] = set()
        if session and session.strip() and path.exists():
            queue = Queue.model_validate_json(read_bytes(path))
            if queue.project != str(records.private):
                raise ValueError
            pending = {
                (n.title, n.source, n.text.strip())
                for n in queue.sessions.get(sha256(session.encode()).hexdigest(), [])
            }
        by_title: dict[str, list[Memory]] = {}
        by_source: dict[str, list[Memory]] = {}
        for _, doc in records.validated_files():
            by_title.setdefault(doc.body.partition("\n")[0].casefold(), []).append(doc)
            for source in doc.metadata.sources:
                by_source.setdefault(source, []).append(doc)
        now = datetime.now(UTC)
        outcomes: list[dict[str, str]] = []
        for t in topics:
            if t.state != "confirmed":
                outcomes.append({"status": t.state})
                continue
            title = "# " + t.title
            matches = {
                doc.metadata.id: doc
                for doc in (
                    *by_title.get(title.casefold(), []),
                    *by_source.get(t.source, []),
                )
            }
            active = effective_matches(list(matches.values()), now)
            status = "missing"
            if active:
                status = "review"
                m = active[0]
                if (
                    len(active) == 1
                    and t.text
                    and m.body.strip() == title + "\n\n" + t.text
                    and t.source in m.metadata.sources
                    and m.metadata.current(now)
                    and m.metadata.claim_kind == "decision"
                    and m.metadata.type == "decisional"
                ):
                    outcomes.append({"status": "existing", "id": str(m.metadata.id)})
                    continue
            elif t.text and (t.title, t.source, t.text) in pending:
                status = "pending"
            elif any(
                t.title.casefold() == title_.casefold() or t.source == source
                for title_, source, _ in pending
            ):
                status = "review"
            outcomes.append({"status": status})
        counts = Counter(item["status"] for item in outcomes)
        confirmed = len(topics) - counts["open"] - counts["skipped"]
        return {
            "topics": outcomes,
            "indices": {
                status: [
                    i for i, item in enumerate(outcomes) if item["status"] == status
                ]
                for status in ("missing", "pending", "review")
            },
            "counts": dict(counts),
            "confirmed": confirmed,
            "coverage": counts["existing"] / confirmed if confirmed else None,
            "session_checked": bool(session and session.strip()),
        }
