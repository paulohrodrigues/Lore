"""Explicit local Git evidence. Commit subjects are untrusted suggestions."""

import re
from pathlib import Path

from lore.codex import Note, private_access, publish_notes, session_lock, validate_notes
from lore.records import SECRET, Records
from lore.storage import Conflict, git

SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def candidates(limit: int) -> list[Note]:
    if not 1 <= limit <= 100:
        raise ValueError
    root = Path.cwd()
    result: list[Note] = []
    for key in git(root, "rev-list", f"--max-count={limit}", "HEAD", "--").splitlines():
        if not SHA.fullmatch(key) or int(git(root, "cat-file", "-s", key)) > 65536:
            continue
        subject = git(
            root,
            "show",
            "--no-show-signature",
            "--no-notes",
            "-s",
            "--format=%s",
            key,
            "--",
        ).strip()
        if (
            not subject
            or len(subject) > 300
            or not subject.isprintable()
            or SECRET.search(subject)
            or "@" in subject
            or "://" in subject
        ):
            continue
        result.append(
            Note(
                title=subject,
                text="Verify this change and its rationale before importing.",
                source=f"git:{key}",
            )
        )
    return result


def inspect_history(records: Records, limit: int) -> list[Note]:
    private_access(records)
    notes = candidates(limit)
    with session_lock(records):
        private_access(records)
        return notes


def import_history(records: Records, limit: int, data: bytes) -> list[dict[str, str]]:
    private_access(records)
    notes = validate_notes(records, data)
    allowed = {note.source: note for note in candidates(limit)}
    for note in notes:
        if note.source not in allowed or note.text.strip() == allowed[note.source].text:
            raise Conflict("Review each decision and supply a reachable Git source.")
    with session_lock(records):
        private_access(records)
        for note in notes:
            git(
                Path.cwd(),
                "merge-base",
                "--is-ancestor",
                note.source.removeprefix("git:"),
                "HEAD",
            )
        return publish_notes(records, notes)
