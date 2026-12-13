from benchmarks.distractors import distractors
from benchmarks.fts5 import ROOT, Case, Document
from benchmarks.multi import coverage, interleave, parts


def test_nested_challenge() -> None:
    docs = [
        Document.model_validate_json(line)
        for line in (ROOT / "memories.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    ids = {d.id for d in docs if d.status == "active" and d.project == "loja"}
    cases = [
        Case.model_validate_json(line)
        for line in (ROOT / "multi.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(ids) == 63
    assert len(cases) == 12
    for case in cases:
        assert case.split == "dev" and case.project == "loja"
        assert len(set(case.expected)) == len(parts(case.query)) == len(case.expected)
        assert 2 <= len(case.expected) <= 3
        assert set(case.expected) <= ids
    noise = distractors()
    assert noise == distractors()
    assert len({d.text for d in noise}) == len(noise) == 2048
    assert len({d.id for d in noise} | ids) == 2111


def test_split_and_interleave() -> None:
    assert parts("One? Two?") == ["One?", "Two?"]
    assert interleave([["a", "b", "d"], ["a", "c"]]) == ["a", "b", "c", "d"]


def test_complete_and_partial_coverage() -> None:
    cases = [
        Case(split="dev", project="loja", query="?", expected=e)
        for e in [["a", "b"], ["a", "b", "c"]]
    ]
    assert coverage(cases, [["a", "b"], ["c", "d", "b"]], 2) == {
        "complete": 1,
        "macro_recall": (1 + 1 / 3) / 2,
        "extra": 1,
    }
