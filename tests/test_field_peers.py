import json
from pathlib import Path

import pytest

from benchmarks.evidence import Note
from benchmarks.field_peers import (
    ENGINES,
    HERE,
    answers,
    decode,
    replay,
    scale,
)
from benchmarks.field_report import score
from benchmarks.field_service import generate
from benchmarks.field_volume import volume


@pytest.mark.parametrize("bad", [[-1], [9880], [True], [0, 0], list(range(51)), {}])
def test_invalid_peer_row(tmp_path: Path, bad: object):
    lines = (HERE / "ai.txt").read_text().splitlines()
    lines[-1] = json.dumps(bad)
    path = tmp_path / "changed.txt"
    path.write_text("\n".join(lines))
    with pytest.raises(ValueError):
        decode(generate(), path)


def test_changed_project(tmp_path: Path):
    path = tmp_path / "changed.txt"
    path.write_text("unrelated\n" + "[]\n" * 300)
    with pytest.raises(ValueError):
        decode(generate(), path)


def test_volume_preserves_facts():
    p = generate()
    for size in (1000, 100000):
        variant = volume(size)
        assert len(variant.notes) == len({n.key for n in variant.notes}) == size
        assert variant.questions == p.questions
        assert set(p.notes) - set(variant.notes) == {
            n
            for n in p.notes
            if size == 1000
            and (
                n.key.startswith("station-")
                or n.key.endswith(("-log-2", "-log-3", "-log-4", "-log-5"))
            )
        }
    # This construction deliberately appends copies. First-occurrence
    # deduplication before indexing exactly recovers the eligible C20 input.
    first: dict[str, Note] = {}
    for n in volume(100000).notes:
        if n.state == "shared":
            first.setdefault(n.text, n)
    assert list(first.values()) == [n for n in p.notes if n.state == "shared"]


def test_scales():
    assert scale(1000) == [(196, 100), (196, 100), (200, 17)]
    assert scale(10000) == [(160, 100), (160, 100), (200, 19)]
    assert scale(100000) == [(96, 100), (96, 100), (101, 19)]
    assert scale(100000, collapse=True) == [(101, 19), (131, 19)]


@pytest.mark.parametrize("engine", ENGINES)
def test_peer_recordings(engine: str):
    rows = replay(engine)
    stats = score(generate(), rows, "initial")
    expected = {
        "ai": 100,
        "chroma": 159,
        "mem0": 160,
        "mem0-bm25": 161,
        "graphiti": 160,
        "qmd-dense": 160,
    }
    assert stats["complete"] == expected[engine]
    assert stats["negative_returns"] == 100
    supported, negative, tokens = answers(engine, rows)
    assert (supported, negative) == (15 if engine == "ai" else 23, 15)
    assert tokens > 0


def test_packer_prefix_matches_full_list():
    from benchmarks.field_peers import deliver
    from benchmarks.prepare import memory
    from lore.recall import pack

    project = generate()
    ranks = decode(project, HERE / "ai.txt")
    subset = type(project)(
        project.name, project.seed, project.notes, project.questions[:2]
    )
    actual = deliver(subset, ranks[:2])
    notes = {project.uid(n.key): n for n in project.notes if n.state == "shared"}
    for row, observed in zip(ranks[:2], actual, strict=True):
        items = {k: memory(project, notes[k]) for k in row}
        selected = {k: (None, k, 0, items[k].revision, notes[k].text) for k in row}
        result = pack(row, [], [], selected, items.__getitem__, 1750)
        assert [notes[k].key for k in result.delivered] == observed["delivered"]
        assert len(result.context.encode()) == observed["bytes"]
