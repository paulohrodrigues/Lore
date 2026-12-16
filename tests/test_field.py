import json
from collections import Counter

import pytest

from benchmarks.field_hook import select
from benchmarks.field_report import RESULTS, Observation, ranking, report, score
from benchmarks.field_service import generate
from benchmarks.field_trial import DIGEST
from benchmarks.hook_trial import delivery_details
from benchmarks.prepare import memory


def test_field_labels():
    p = generate()
    assert p.digest() == DIGEST
    assert len({n.key for n in p.notes}) == len({n.text for n in p.notes}) == 10000
    assert len({q.prompt for q in p.questions}) == 300
    assert Counter(len(q.keys) for q in p.questions) == {0: 100, 1: 100, 2: 100}
    notes = {n.key: n for n in p.notes}
    for q in p.questions:
        for k in q.keys:
            assert notes[k].state == "shared" and k.rsplit("-", 1)[0] in q.prompt
    assert sum(n.state == "shared" for n in p.notes) == 9880


def test_identifier_gate():
    texts = {
        "a": "GPS-12 rule",
        "b": "GPS-123 rule",
        "c": "FLD-1 and GPS-12",
        "d": "a-gps-12-b",
    }
    assert select("gps-12?", list(texts), texts) == ["a"]
    assert select("GPS-12 and FLD-1", list(texts), texts) == []
    assert select("without code", list(texts), texts) == []


def test_details():
    p = generate()
    note = p.notes[0]
    uid = p.uid(note.key)
    sources = {uid: (note.key, note.text, memory(p, note).revision)}
    item = "<lore-data>" + json.dumps({"id": uid}) + "</lore-data>\n"
    assert delivery_details("header\n" + item, sources) == (
        [note.key],
        len(item.encode()),
    )
    for bad in ("header", "header\n" + item + item, "header\n" + "á" * 900):
        with pytest.raises(ValueError):
            delivery_details(bad, sources)


def test_error_is_not_abstention():
    p = generate()
    rows: list[Observation] = [
        {
            "cycle": "initial",
            "case": i,
            "category": q.category,
            "ms": 1200.0,
            "complete": False,
            "status": "error",
            "delivered": [],
            "evidence": [],
            "bytes": 0,
        }
        for i, q in enumerate(p.questions)
    ]
    stats = score(p, rows, "initial")
    assert stats["abstained"] == stats["complete"] == 0
    assert stats["negative_errors"] == 100
    rows[0].update(
        status="returned",
        delivered=[next(n.key for n in p.notes if n.state == "private")],
        bytes=100,
    )
    with pytest.raises(ValueError):
        score(p, rows, "initial")


def test_field_runs():
    project = generate()
    for name, expected in (
        ("base", [(64, 0, 63, 0.3525), (96, 0, 77, 0.535)]),
        ("candidate", [(197, 81, 17, 0.985), (200, 81, 19, 1.0)]),
    ):
        path = RESULTS / f"{name}.jsonl"
        report(path)
        data = [json.loads(line) for line in path.read_text().splitlines()]
        for i, cycle in enumerate(("initial", "warm")):
            rows = data[i * 300 : (i + 1) * 300]
            stats = score(project, rows, cycle)
            assert (
                stats["complete"],
                stats["abstained"],
                stats["negative_returns"],
                ranking(project, rows)[0],
            ) == expected[i]


def test_paired_controls():
    from benchmarks.field_answers import correct, sample

    p = generate()
    chosen = sample(p)
    assert len(chosen) == 45 and sum(bool(p.questions[i].keys) for i in chosen) == 30
    i = next(i for i in chosen if len(p.questions[i].keys) == 1)
    k = p.questions[i].keys[0]
    n = next(n for n in p.notes if n.key == k)
    value = int(n.text.split(" to ")[1].split()[0])
    item = {"value": value, "source": p.uid(k)}
    assert correct(p, i, json.dumps([item]), [k])
    assert not correct(p, i, json.dumps([item]), [])
    assert not correct(p, i, json.dumps([dict(item, value=value + 1)]), [k])
    assert not correct(p, i, json.dumps([dict(item, source="invented")]), [k])


def test_paired_sessions():
    from benchmarks.field_answers import replay

    replay()
