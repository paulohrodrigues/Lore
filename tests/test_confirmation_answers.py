import json
import re
from typing import Any

import pytest

from benchmarks.confirmation_answers import assess, prompts, sample
from benchmarks.evidence import generate


def test_sampling_and_scoring() -> None:
    project = generate(reserved=True)
    chosen = sample(project)
    rows: list[dict[str, Any]] = [
        {"case": i, "cycle": "initial", "evidence": []} for i in range(300)
    ]
    jobs = prompts(project, rows)
    assert len(jobs) == 90
    assert all(jobs[f"{i}-without"] == jobs[f"{i}-with"] for i in chosen)
    notes = {n.key: n.text for n in project.notes}
    for i in chosen:
        q = project.questions[i]
        if not q.keys:
            assert assess(project, i, "[]", [])
            assert not assess(project, i, "{}", [])
            continue
        expected = [
            {
                "source": project.uid(k),
                "value": int(re.findall(r"\b[0-9]+\b", notes[k])[-1]),
            }
            for k in q.keys
        ]
        assert assess(project, i, json.dumps(expected), list(q.keys))
        assert not assess(project, i, json.dumps(expected), [])
        assert not assess(project, i, "[]", list(q.keys))
        expected[0]["value"] = 0
        assert not assess(project, i, json.dumps(expected), list(q.keys))
    with pytest.raises(ValueError):
        prompts(project, rows[:-1])
