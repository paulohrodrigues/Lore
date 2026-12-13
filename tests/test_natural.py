import json
from typing import Any

import pytest

from benchmarks.answer_prompts import prompts
from benchmarks.fts5 import ROOT
from benchmarks.natural import corpus


def ranking() -> dict[str, Any]:
    return json.loads((ROOT / "natural-cpu.json").read_text(encoding="utf-8"))


def test_natural_prompts_hide_labels_and_preserve_order() -> None:
    cases, pool = corpus()
    assert len(pool) == len({d.id for d in pool}) == 2111
    assert all(d.project == "loja" and d.status == "active" for d in pool)
    assert [len(c.expected) for c in cases] == [2, 2, 2, 0, 2, 2, 2, 0]
    assert all(c.query.count("?") <= 1 for c in cases)
    notes = {d.id: d.text for d in pool}
    data = ranking()
    for k in (0, 3, 10):
        for case, row, prompt in zip(
            cases, data["hits"], prompts(k, data), strict=True
        ):
            assert prompt.endswith(case.query)
            assert "expected" not in prompt
            section = prompt.split("\nNotas:\n")[1].split("\n\nPedido:")[0]
            assert section == (
                "\n".join(f"[{i}] {notes[key]}" for i, key in enumerate(row[:k], 1))
                or "(nenhuma)"
            )


def test_reject_stale_or_invalid_retrieval() -> None:
    for key in ("revision", "sha256"):
        with pytest.raises(ValueError, match="replay"):
            list(prompts(3, {**ranking(), key: "stale"}))
    for key in ("a66", "b1"):
        data = ranking()
        data["hits"][0][0] = key
        with pytest.raises(ValueError, match="ranking"):
            list(prompts(10, data))
    with pytest.raises(ValueError):
        list(prompts(5, ranking()))
