import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from benchmarks import evidence, travel
from benchmarks.gemma_install import HERE, install
from benchmarks.gemma_report import report, summarize
from benchmarks.gemma_trial import TRAVEL, verify


def test_frozen_project_and_labels() -> None:
    project = travel.generate()
    assert project.digest() == TRAVEL
    assert (
        len({note.text for note in project.notes})
        == len({note.key for note in project.notes})
        == 10000
    )
    assert Counter(note.state for note in project.notes) == {
        "shared": 9910,
        "expired": 25,
        "private": 25,
        "superseded": 40,
    }
    allowed = {n.key for n in project.notes if n.state == "shared"}
    assert len({q.prompt for q in project.questions}) == 300
    assert sum(bool(q.keys) for q in project.questions) == 200
    assert sum(len(q.keys) == 2 for q in project.questions) == 40
    assert all(allowed.issuperset(q.keys) for q in project.questions)


@pytest.mark.parametrize("inline", [False, True])
def test_installer_does_not_modify_linked_sources(tmp_path: Path, inline: bool) -> None:
    venv = tmp_path / ".venv"
    target = venv / "lib/python3.13/site-packages/lore"
    target.mkdir(parents=True)
    (venv / "pyvenv.cfg").touch()
    for name in ("vectors.py", "daemon.py"):
        (tmp_path / name).write_bytes(
            (
                Path(__file__).parents[1]
                / (
                    "benchmarks/frozen/daemon.py.txt"
                    if name == "daemon.py"
                    else "src/lore/vectors.py"
                )
            ).read_bytes()
        )
        os.link(tmp_path / name, target / name)
    install(tmp_path, inline)
    verify(tmp_path, False)
    verify(target, True, inline)
    with pytest.raises(ValueError):
        install(tmp_path)


def test_errors_are_not_abstentions() -> None:
    p = evidence.Project(
        "demo",
        1,
        [evidence.Note("a", "text"), evidence.Note("b", "private", "private")],
        [evidence.Question("why?", (), "absent")],
    )
    row: dict[str, Any] = {
        "case": 0,
        "status": "error",
        "cycle": "initial",
        "evidence": [],
        "category": "absent",
        "ms": 800,
        "complete": False,
    }
    result = summarize(p, [row], "initial")
    assert result["abstentions"] == 0 and result["errors"] == 1
    with pytest.raises(ValueError):
        summarize(p, [dict(row, complete=True)], "initial")
    with pytest.raises(ValueError):
        summarize(p, [dict(row, status="returned", evidence=["b"])], "initial")


def test_inline_rewrite_keeps_ambiguous_questions_unchanged() -> None:
    from benchmarks.gemma_inline import rewrite

    assert rewrite("How long at Red Hill?") == "Red Hill: How long?"
    assert rewrite("Quais os preços em Vale Verde?") == "Vale Verde: Quais os preços?"
    for q in (
        "Red Hill: what time?",
        "Compare Blue Lake and Red Hill",
        "What time?",
        "Blue Lake?",
    ):
        assert rewrite(q) == q


def test_recorded_hook_observations() -> None:
    report(HERE / "gemma-results")
