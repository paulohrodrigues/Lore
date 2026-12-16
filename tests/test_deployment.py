"""Guard the release evidence against fixture drift and invalid answers."""

import json

from benchmarks.deployment import DIGEST, ROOT, generate, records, replay
from benchmarks.deployment_checks import verify
from benchmarks.field_answers import context
from benchmarks.field_report import Observation, score


def test_frozen_hook_delivery() -> None:
    p = generate()
    assert p.digest() == DIGEST
    for arm, expected in (("v1", (104, 194)), ("v2", (192, 194))):
        rows: list[Observation] = [
            json.loads(line)
            for line in (ROOT / f"{arm}.jsonl").read_text().splitlines()
        ]
        assert len(rows) == 600
        for cycle, batch, total in zip(
            ("initial", "warm"), (rows[:300], rows[300:]), expected, strict=True
        ):
            counts = score(p, batch, cycle)
            assert counts["complete"] == total
            if arm == "v2":
                assert counts["negative_returns"] == 2
                assert counts["abstained"] >= 97


def test_paired_answers_and_apps() -> None:
    control = replay("control")
    treatment = replay("context")
    assert treatment["supported"] > control["supported"]
    assert treatment["abstained"] == 15
    assert treatment["nonempty_miss"] == 0
    verify(ROOT)


def test_context_reconstruction() -> None:
    project = generate()
    rows = records("context")
    assert rows is not None
    for row in rows:
        if row["delivered"] and row["delivered"] != row["evidence"]:
            assert context(project, row)
