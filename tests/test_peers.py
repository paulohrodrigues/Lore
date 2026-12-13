import pytest

from benchmarks.evidence import Note, Project, Question
from benchmarks.hook_trial import verify
from benchmarks.peers import check, eligible, evaluate
from benchmarks.prepare import memory
from lore.recall import pack


def test_external_ranks_require_unique_eligible_ids() -> None:
    for invalid in (["private"], ["a", "a"], list(map(str, range(51)))):
        with pytest.raises(ValueError):
            check(invalid, {"a"} | set(map(str, range(51))))


def test_replay_counts_all_evidence_and_agrees_with_packing() -> None:
    notes = [Note(str(i), f"{i} " + "á" * 215) for i in range(12)]
    project = Project(
        "commerce",
        42,
        [*notes, Note("s", "hidden", "private")],
        [
            Question("first", ("0", "1"), "multi"),
            Question("partial", ("0", "2"), "multi"),
            Question("last", ("11",), "direct"),
            Question("unknown", (), "absent"),
        ],
    )
    ranking = eligible(project)
    assert len(ranking) == 12
    items = {project.uid(n.key): memory(project, n) for n in notes}
    sources = {
        project.uid(n.key): (n.key, n.text, items[project.uid(n.key)].revision)
        for n in notes
    }
    selected = {k: (None, k, 0, rev, text) for k, (_, text, rev) in sources.items()}
    context = pack(ranking, [], [], selected, items.__getitem__, 1750).context
    assert verify(context, sources) == ["0", "1"]
    assert project.uid("2") in context
    rows = [{"engine": ranking, "empty": []} for _ in project.questions]
    scores = evaluate(project, rows)
    assert scores["engine"] == [{0, 1, 2}, {0, 1}, {0}, {3}]
    assert not any(scores["empty"])


def test_recorded_searches_are_bound_to_the_development_project() -> None:
    from benchmarks.confirmation_answers import sample
    from benchmarks.evidence import generate
    from benchmarks.peers import FULL, RESULTS, read

    project = generate()
    rows, peaks = read(project, RESULTS)
    assert len(peaks) == 300
    assert len(rows) == 300
    assert [i for i, row in enumerate(rows) if FULL in row] == sample(project)
    assert all(len(row["lore"]) == 50 for row in rows)


def test_clauses_need_the_right_subject_and_can_reject_a_low_score() -> None:
    from benchmarks.peers import scoped

    project = Project(
        "commerce",
        42,
        [
            Note("bad", "Ivy Teapot: 16 days."),
            Note("good", "Ivy Tea: 12 days."),
            Note("other", "Ivy Tea: 10 items."),
        ],
        [Question("Ivy Tea: How long? How many?", ("good", "other"), "multi")],
    )
    bad, good, other = eligible(project)
    rows = [{"qmd-dense": [good]}]
    scoped(
        project,
        rows,
        {"How long?": [(bad, 0.7), (good, 0.6)], "How many?": [(other, 0.3)]},
    )
    assert rows[0]["clauses-30"] == [good, other]
    assert rows[0]["clauses-30-gated"] == [good]
    assert rows[0]["clauses-30-in-5"] == [good]
