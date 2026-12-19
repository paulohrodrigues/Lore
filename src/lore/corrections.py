"""Explicit private replacements bound to a reviewed queue entry and revision."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from filelock import FileLock
from pydantic import BaseModel, ConfigDict, Field

from lore import codex, evolution
from lore.memory import Memory
from lore.records import Records
from lore.storage import Conflict


class Target(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")
    pending: str = Field(pattern=r"^[a-f0-9]{64}$")


def candidate(known: list[Memory], title: str, text: str, source: str) -> Memory | None:
    """Only one live private decision with a matching heading may be retired."""
    now = datetime.now(UTC)
    # Persisted metadata strips whitespace, including on legacy queued sources.
    source = source.strip()
    if not source:
        return None
    heading = "# " + title
    related: list[Memory] = []
    for doc in known:
        if source in doc.metadata.sources:
            return None
        first, _, body = doc.body.strip().partition("\n\n")
        if first.casefold() == heading.casefold() or body == text.strip():
            related.append(doc)
    matches = codex.effective_matches(related, now)
    if len(matches) != 1:
        return None
    old = matches[0]
    meta = old.metadata
    if (
        not meta.current(now)
        or meta.valid_until is not None
        or meta.visibility != "private"
        or meta.type != "decisional"
        or meta.claim_kind != "decision"
        or not meta.sources
        or not old.body.startswith(heading + "\n\n")
        or old.body.partition("\n\n")[2].strip() == text.strip()
    ):
        return None
    return old


def review(records: Records, key: str, notes: list[codex.Note]) -> list[dict[str, Any]]:
    """Caller holds session.lock. Do not expose any other thread's queue."""
    with FileLock(str(records.private.parent / "records.lock"), timeout=5):
        known = [doc for _, doc in records.validated_files()]
        rows: list[dict[str, Any]] = []
        for note in notes:
            row: dict[str, Any] = {"note": note.model_dump()}
            rows.append(row)
            if any(
                other is not note
                and (
                    note.title.casefold() == other.title.casefold()
                    or note.source.strip() == other.source.strip()
                    or note.text.strip() == other.text.strip()
                )
                for other in notes
            ):
                continue
            prior = candidate(known, note.title, note.text, note.source)
            if prior:
                row["previous"] = prior.body
                row["sources"] = list(prior.metadata.sources)
                row["target"] = Target(
                    id=prior.metadata.id,
                    revision=prior.revision,
                    pending=evolution.checksum(
                        [str(records.private), key, note.model_dump()]
                    ),
                ).model_dump(mode="json")
        return rows


def apply(
    records: Records, key: str, notes: list[codex.Note], data: bytes
) -> dict[str, Any]:
    """The caller holds the same session lock as staging and revocation."""
    if len(data) > 65536:
        raise ValueError
    target = Target.model_validate_json(data)
    for note, row in zip(notes, review(records, key, notes), strict=True):
        if row.get("target") != target.model_dump(mode="json"):
            continue
        proposal = evolution.Proposal(
            project=records.project,
            operation="correct",
            base={target.id: target.revision},
            retire=(target.id,),
            title=note.title,
            text=note.text.strip(),
            reason=note.source.strip(),
        )
        result = evolution.consolidate(records, proposal, confirmed_correction=True)
        if result["status"] != "applied":
            raise Conflict("Recheck the active decision before retrying.")
        notes.remove(note)
        return result
    raise Conflict("No unique pending correction matches this review.")
