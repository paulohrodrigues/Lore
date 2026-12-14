"""Post-hoc analysis of Qwen3 reranking on the paired wording stress test."""

import json
import sys
from math import isfinite
from pathlib import Path

from benchmarks import subjects
from benchmarks.hook_trial import verify
from benchmarks.prepare import memory
from benchmarks.quality import MIXED, measure
from benchmarks.quality_judge import accepted
from benchmarks.quality_stress import generate_mixed
from lore.recall import pack


def replay(folder: Path) -> None:
    project = generate_mixed()
    if project.digest() != MIXED:
        raise ValueError("Unexpected project")
    scores: dict[str, list[tuple[str, float]]] = json.loads(
        (folder / "rerank.json").read_text()
    )
    lists: dict[str, list[str]] = json.loads((folder / "shortlist.json").read_text())
    notes = {n.key: n for n in project.notes if n.state == "shared"}
    groups = subjects.group({k: n.text for k, n in notes.items()})
    cases = [subjects.parse(q.prompt, set(groups)) for q in project.questions]
    if set(scores) != set(lists) or set(scores) != {
        q for case in cases if case for q in case.clauses
    }:
        raise ValueError("Inconsistent queries")
    for query, ranked in scores.items():
        if (
            sorted(view for view, _ in ranked) != lists[query]
            or not 10 <= len(ranked) <= 20
        ):
            raise ValueError("Inconsistent candidates")
        values = [score for _, score in ranked]
        if any(not isfinite(v) for v in values) or values != sorted(
            values, reverse=True
        ):
            raise ValueError("Invalid reranking")
    views = {v for group in groups.values() for v in group}
    policies: list[tuple[str, float | None, dict[str, list[tuple[str, float]]]]] = [
        (f"Qwen {t}", t, scores) for t in (0, 0.1, 0.5, 0.9)
    ]
    for name, width in (("shortlist", 10), ("wide", 30)):
        candidates: dict[str, list[str]] = json.loads(
            (folder / f"{name}.json").read_text()
        )
        responses = json.loads(
            (folder / ("judge.json" if width == 10 else "wide-judge.json")).read_text()
        )
        if set(responses) != set(lists) or set(candidates) != set(lists):
            raise ValueError("Incomplete judge results")
        for q, patterns in candidates.items():
            if (
                not width <= len(patterns) <= 2 * width
                or patterns != sorted(set(patterns))
                or not set(lists[q]) <= set(patterns) <= views
            ):
                raise ValueError("Candidate mismatch")
        judged = {
            q: [
                (view, 1.0)
                for view in accepted(
                    q, patterns, responses[q]["answer"], responses[q]["prompt_hash"]
                )
            ]
            for q, patterns in candidates.items()
        }
        print(name, "reported tokens", sum(responses[q]["tokens"] for q in lists))
        policies.append((f"Codex {width}", None, judged))
        covered = 0
        for case, question in zip(cases, project.questions, strict=True):
            if case and question.keys:
                pool = {
                    k
                    for clause in case.clauses
                    for view in candidates[clause]
                    for k in groups[case.subject].get(view, [])
                }
                covered += set(question.keys).issubset(pool)
        print(name, "candidate ceiling", covered)
    for label, threshold, ranking in policies:
        answers: list[list[str]] = []
        for case in cases:
            ids: dict[str, str] = {}
            if case:
                for clause in case.clauses:
                    for view, score in ranking[clause]:
                        if threshold is not None and score < threshold:
                            break
                        matches = groups[case.subject].get(view)
                        if matches:
                            for key in sorted(matches):
                                ids[project.uid(key)] = key
                            if threshold is not None:
                                break
            items = {uid: memory(project, notes[k]) for uid, k in ids.items()}
            sources = {
                uid: (k, notes[k].text, items[uid].revision) for uid, k in ids.items()
            }
            selected = {
                uid: (None, uid, 0, rev, text)
                for uid, (_, text, rev) in sources.items()
            }
            packed = pack(list(ids), [], [], selected, items.__getitem__, 1750)
            hits = verify(packed.context, sources)
            if len(hits) != len(packed.delivered):
                raise ValueError("Unexpected partial passage")
            answers.append(hits)
        print(label, measure(project, answers))


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
