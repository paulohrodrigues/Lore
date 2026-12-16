"""Sensitivity to activity logs and repeated distractors on the same C20 questions."""

from benchmarks.evidence import Note, Project
from benchmarks.field_service import generate


def volume(size: int) -> Project:
    p = generate()
    if size == 1000:
        notes = [
            n
            for n in p.notes
            if n.key.endswith(("-urban", "-rural", "-log-0", "-log-1"))
        ]
    elif size == 100000:
        logs = [n for n in p.notes if n.key.startswith("station-") or "-log-" in n.key]
        notes = p.notes + [
            Note(f"copy-{i}", logs[i % len(logs)].text) for i in range(90000)
        ]
    elif size == 10000:
        notes = p.notes
    else:
        raise ValueError("Unexpected size")
    if len(notes) != size:
        raise ValueError("Unexpected project")
    return Project(p.name, p.seed, notes, p.questions)
