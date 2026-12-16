import re
from collections import Counter
from pathlib import Path

import pytest

from benchmarks import delivery, evidence
from benchmarks.quality import MIXED, measure
from benchmarks.quality_report import direct
from benchmarks.quality_stress import generate_mixed
from benchmarks.quality_trial import DIGEST, check
from benchmarks.subject_install import patch
from benchmarks.subjects import Request, group, parse, projection, select


def test_projects() -> None:
    project = delivery.generate()
    mixed = generate_mixed()
    assert project.digest() == DIGEST and mixed.digest() == MIXED
    assert project.questions == mixed.questions
    assert len({q.prompt for q in project.questions}) == 300
    for p in (project, mixed):
        assert len({n.key for n in p.notes}) == len({n.text for n in p.notes}) == 10000
        assert Counter(n.state for n in p.notes) == {
            "shared": 9920,
            "private": 20,
            "expired": 20,
            "superseded": 40,
        }
        allowed = {n.key: n.text for n in p.notes if n.state == "shared"}
        assert all(set(q.keys) <= allowed.keys() for q in p.questions)
        assert sum(len(q.keys) for q in p.questions) == 240
    for old, new in zip(project.notes, mixed.notes, strict=True):
        if old.key.startswith("DEV-") and old.state == "shared":
            assert old.key == new.key and old.text != new.text
            assert re.findall(r"\d+", old.text) == re.findall(r"\d+", new.text)


def test_single_subject_is_required() -> None:
    catalog = {"xy-123", "red valley", "green lake"}
    assert parse("[XY-123] How many?", catalog) == Request("xy-123", ("How many?",))
    assert parse("red valley\nWhen? Why?", catalog) == Request(
        "red valley", ("When?", "Why?")
    )
    assert parse("Quando em Green Lake?", catalog) == Request(
        "green lake", ("Quando?",)
    )
    for question in (
        "Red: Which?",
        "XY-1234: When?",
        "Red Valley vs Green Lake?",
        "Which?",
        "Green Lake?",
    ):
        assert parse(question, catalog) is None


def test_masking_keeps_original_ids_and_checks_relevance() -> None:
    texts = {
        "a": "Red Valley: wait 10 hours.",
        "b": "Red Valley: wait 15 hours.",
        "c": "Green Lake: wait 12 hours.",
    }
    view = projection(texts["a"])
    assert view == projection(texts["b"]) == projection(texts["c"])
    index = group(texts)
    req = Request("red valley", ("When?",))
    ranks = {"When?": [("other", 0.9), (view, 0.86)]}
    assert select(req, index, ranks, 0.05) == ["a", "b"]
    assert select(req, index, ranks, 0.01) == []


def test_partial_returns_do_not_count_as_evidence() -> None:
    p = evidence.Project(
        "demo",
        5,
        [evidence.Note("a", "text"), evidence.Note("b", "text2")],
        [evidence.Question("why?", ("a", "b"), "multi")],
    )
    result = direct(p, [{"case": 0, "evidence": ["a"], "delivered": ["a", "b"]}])
    assert (
        result["complete"] == 0 and result["partial"] == 1 and result["relevant"] == 1
    )
    with pytest.raises(ValueError):
        measure(p, [["unauthorized"]])
    with pytest.raises(ValueError):
        direct(p, [{"case": 0, "evidence": ["a"], "delivered": []}])


def test_frozen_install(tmp_path: Path) -> None:
    venv = tmp_path / ".venv"
    target = venv / "lib/python3.13/site-packages/lore"
    target.mkdir(parents=True)
    (venv / "pyvenv.cfg").touch()
    for name in ("daemon.py", "vectors.py"):
        (target / name).write_bytes(
            (
                Path(__file__).parents[1]
                / (
                    "benchmarks/frozen/daemon.py.txt"
                    if name == "daemon.py"
                    else "src/lore/vectors.py"
                )
            ).read_bytes()
        )
    patch(tmp_path)
    check(target, True)


def test_judge_requires_exact_input_and_unique_indices() -> None:
    import hashlib

    from benchmarks.quality_judge import accepted, prompt

    texts = ["first", "second"]
    digest = hashlib.sha256(prompt("Why?", texts).encode()).hexdigest()
    assert accepted("Why?", texts, "[1]", digest) == ["second"]
    with pytest.raises(ValueError):
        accepted("Why?", list(reversed(texts)), "[1]", digest)
    for invalid in ("[1,1]", "[-1]", "[true]", "[2]"):
        with pytest.raises(ValueError):
            accepted("Why?", texts, invalid, digest)


def test_recorded_quality_evidence() -> None:
    from benchmarks.quality_report import report
    from benchmarks.quality_rerank import replay

    folder = Path(__file__).parents[1] / "benchmarks/quality-results"
    report(folder)
    replay(folder)
