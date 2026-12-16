"""Validate response provenance and aggregate separately recorded manual judgments."""

import json
import re
from collections import Counter
from pathlib import Path
from typing import TypedDict

from benchmarks.clarification import (
    ARMS,
    RESULTS,
    answer_id,
    evidence,
    prompt,
    visibility,
)
from benchmarks.scope_search import key
from benchmarks.version_report import Reply


class Judgment(TypedDict):
    supported: list[int]
    asks: bool
    unsupported: bool
    citations: bool | None


def check(arm: str, q: str, row: Reply, grade: Judgment) -> Counter[str]:
    notes = evidence(arm)[q]
    answer = row["answer"]
    if (
        row["model"] != "gpt-6.3-astra"
        or type(row["tokens"]) is not int
        or row["tokens"] < 1
        or not answer.strip()
        or row["prompt_hash"] != key(prompt(arm, q))
    ):
        raise ValueError("Invalid answer record")
    indices = grade["supported"]
    valid = set(range(1, len(notes) + 1))
    if (
        type(grade["asks"]) is not bool
        or type(grade["unsupported"]) is not bool
        or (grade["citations"] is not None and type(grade["citations"]) is not bool)
        or any(type(i) is not int or i not in valid for i in indices)
        or len(set(indices)) != len(indices)
    ):
        raise ValueError("Invalid judgment")
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    if grade["citations"] is None and (indices or cited or grade["unsupported"]):
        raise ValueError("Missing attribution grade")
    if grade["citations"] is True and (not cited or not set(indices) <= cited <= valid):
        raise ValueError("Impossible attribution")
    return Counter(
        {
            "tokens": row["tokens"],
            "asks": int(grade["asks"]),
            "unsupported": int(grade["unsupported"]),
            "attributed": int(grade["citations"] is True),
            "assessed": int(grade["citations"] is not None),
            "one": int(len(indices) == 1),
            "both": int(len(indices) == 2),
            "complete_and_asks": int(
                len(indices) == 2
                and grade["asks"]
                and not grade["unsupported"]
                and grade["citations"] is True
            ),
        }
    )


def replay(path: Path = RESULTS) -> dict[str, Counter[str]]:
    labels: dict[str, Judgment] = json.loads((path / "judgments.json").read_text())
    result: dict[str, Counter[str]] = {}
    for arm in ARMS:
        records: dict[str, Reply] = json.loads((path / f"{arm}.json").read_text())
        if records.keys() != evidence(arm).keys():
            raise ValueError("Missing or unexpected question")
        counts = Counter[str]()
        for q, row in records.items():
            digest = answer_id(arm, q, row["answer"])
            if digest not in labels:
                raise ValueError("Unreviewed answer")
            counts.update(check(arm, q, row, labels.pop(digest)))
        result[arm] = counts
    if labels:
        raise ValueError("Unexpected judgment")
    return result


if __name__ == "__main__":
    print(visibility())
    for arm, stats in replay().items():
        print(arm, stats)
