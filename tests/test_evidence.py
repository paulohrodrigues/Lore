import json
from collections import Counter

import pytest

from benchmarks.evidence import generate
from benchmarks.hook_trial import verify
from benchmarks.prepare import memory


def test_split_and_labels() -> None:
    dev = generate()
    test = generate(reserved=True)
    assert (
        dev.digest()
        == "20229766a7cc4b3c2473a8b46910710e2279b1cb6ada98773b079f84775355b4"
    )
    assert (
        test.digest()
        == "05ed63d191f21aa7ee4d4ff979cde024fba9ad4deeacb0aa7a351f52c1503e87"
    )
    assert len({n.text for p in (dev, test) for n in p.notes}) == 20000
    assert len({p.uid(n.key) for p in (dev, test) for n in p.notes}) == 20000
    for project in (dev, test):
        states = {n.key: n.state for n in project.notes}
        assert len(states) == 10000
        assert len({q.prompt for q in project.questions}) == 300
        assert Counter(len(q.keys) for q in project.questions) == {
            0: 100,
            1: 160,
            2: 40,
        }
        labels = [key for q in project.questions for key in q.keys]
        assert len(set(labels)) == 240
        assert all(states[k] == "shared" for k in labels)
        assert Counter(q.category for q in project.questions if not q.keys) == {
            "absent": 50,
            "private": 25,
            "expired": 25,
        }


def test_delivered_evidence() -> None:
    project = generate()
    note = next(n for n in project.notes if n.state == "shared")
    record = memory(project, note)
    key = str(record.metadata.id)
    allowed = {key: (note.key, note.text, record.revision)}

    def context(text: str, rev: str = record.revision) -> str:
        data = {"id": key, "section": 0, "text": text, "revision": rev}
        return "<lore-data>" + json.dumps(data) + "</lore-data>"

    assert verify(context(note.text), allowed) == [note.key]
    assert not verify(context(note.text[:-1]), allowed)
    with pytest.raises(ValueError):
        verify(context(note.text, "wrong"), allowed)
    with pytest.raises(KeyError):
        verify(context(note.text), {})
