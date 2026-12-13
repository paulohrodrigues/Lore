import pytest

from benchmarks.adaptive import evaluate, policies, validate
from benchmarks.fts5 import Case


@pytest.mark.parametrize(
    ("other", "limit"), [("xyz", 10), ("ayz", 5), ("abz", 3), ("bca", 3)]
)
def test_budget_preserves_split_leaders(other: str, limit: int) -> None:
    rows = policies(list("abcdefghij"), list(other + "klmnopq"), list("aXbc"))
    for key in ("adaptive_split", "adaptive", "adaptive_hybrid"):
        ids = rows[key]
        assert ids[:3] == list("abc")
        assert len(ids) == len(set(ids)) == limit
    assert rows["hybrid10"].index("X") == (4 if other == "xyz" else 3)


def test_cost_and_complete_coverage() -> None:
    case = Case(split="dev", project="loja", query="A? B?", expected=["a", "z"])
    costs = {key: 2 for key in "abcdefghijklmnopqrstz"}
    result = evaluate(
        [case], costs, [list("abcdefghij")], [list("klmnopqrst")], [["z"]]
    )
    assert result["adaptive"]["complete"] == 0
    assert result["adaptive_hybrid"]["complete"] == 1
    assert result["adaptive_hybrid"]["extra"] == 8
    assert result["adaptive_hybrid"]["bytes"] == 20


def test_reject_stale_or_ineligible_ids() -> None:
    for rows in ([], [list("abcdefghix")], [list("aaaaaaaaaa")]):
        with pytest.raises(ValueError, match="replay"):
            validate(rows, 1, set("abcdefghij"))
