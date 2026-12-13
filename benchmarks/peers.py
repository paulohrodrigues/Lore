"""Replay engine rankings through the same source checks and byte budget."""

import argparse
import json
import re
from pathlib import Path

from benchmarks.attribute import parts
from benchmarks.confirmation_answers import sample
from benchmarks.evidence import Project, generate
from benchmarks.hook_trial import verify
from benchmarks.prepare import memory
from benchmarks.windows import rrf
from lore.recall import pack
from lore.retrieval import CONTEXT

RESULTS = Path(__file__).with_name("peer-results.jsonl")
ENGINES = ("lore", "ai", "ai-entity", "qmd-raw", "qmd-entity", "qmd-dense", "qmd-mixed")
FULL = "qmd-full"


def eligible(project: Project) -> list[str]:
    return [project.uid(n.key) for n in project.notes if n.state == "shared"]


def export(project: Project, folder: Path) -> None:
    notes = folder / "notes"
    notes.mkdir()
    for n in project.notes:
        if n.state == "shared":
            (notes / f"{project.uid(n.key)}.md").write_text(
                memory(project, n).body, encoding="utf8"
            )
    (folder / "data.json").write_text(
        json.dumps(
            {
                "questions": [q.prompt for q in project.questions],
                "sample": sample(project),
            }
        ),
        encoding="utf8",
    )


def check(row: list[str], allowed: set[str], limit: int = 50) -> None:
    if len(row) > limit or len(row) != len(set(row)) or not allowed.issuperset(row):
        raise ValueError("Invalid engine ranking")


def collect(project: Project, folder: Path, target: Path) -> None:
    data = json.loads((folder / "data.json").read_text(encoding="utf8"))
    if data["questions"] != [q.prompt for q in project.questions] or data[
        "sample"
    ] != sample(project):
        raise ValueError("Question order mismatch")
    positions = {k: i for i, k in enumerate(eligible(project))}
    allowed = set(positions)
    rows: list[dict[str, list[int]]] = [{} for _ in project.questions]
    for name in (*ENGINES, FULL):
        ranks: list[list[str]] = json.loads((folder / f"{name}.json").read_text())
        indices = sample(project) if name == FULL else range(len(rows))
        for i, row in zip(indices, ranks, strict=True):
            check(row, allowed)
            rows[i][name] = [positions[k] for k in row]
    peaks = json.loads((folder / "peaks.json").read_text())
    clauses: dict[str, list[tuple[str, float]]] = json.loads(
        (folder / "clauses.json").read_text()
    )
    with target.open("x") as file:
        print(
            json.dumps({"digest": project.digest(), "clauses": len(clauses)}), file=file
        )
        for text, hits in clauses.items():
            print(
                json.dumps(
                    [text, [[positions[k], v] for k, v in hits]], separators=(",", ":")
                ),
                file=file,
            )
        for row, pair in zip(rows, peaks, strict=True):
            print(
                json.dumps({**row, "cosines": pair}, separators=(",", ":")), file=file
            )


def scoped(
    project: Project,
    rows: list[dict[str, list[str]]],
    clauses: dict[str, list[tuple[str, float]]],
) -> None:
    texts = {project.uid(n.key): n.text for n in project.notes if n.state == "shared"}
    for q, row in zip(project.questions, rows, strict=True):
        split = parts(q.prompt)
        if not split:
            raise ValueError("Missing explicit subject")
        subject, questions = split
        pattern = re.compile(r"\b" + re.escape(subject) + r"\b", re.IGNORECASE)
        for depth in (20, 30, 50, 100):
            for gated in (False, True):
                keys: list[str] = []
                for question in questions:
                    hits = clauses[question]
                    for key, score in hits[:depth]:
                        if gated and (score < 0.40 or hits[0][1] - score > 0.115):
                            break
                        if pattern.search(texts[key]):
                            if key not in keys:
                                keys.append(key)
                            break
                row[f"clauses-{depth}" + ("-gated" if gated else "")] = keys
                if not gated and depth >= 30:
                    for width in (5, 10, 20, 50):
                        row[f"clauses-{depth}-in-{width}"] = [
                            k for k in keys if k in row["qmd-dense"][:width]
                        ]


def read(
    project: Project, target: Path
) -> tuple[list[dict[str, list[str]]], list[tuple[float, float]]]:
    header, *lines = target.read_text().splitlines()
    clause_lines, lines = lines[:40], lines[40:]
    if json.loads(header) != {"digest": project.digest(), "clauses": 40} or len(
        lines
    ) != len(project.questions):
        raise ValueError("Development project mismatch")
    ids = eligible(project)
    allowed = set(ids)
    clauses: dict[str, list[tuple[str, float]]] = {}
    for line in clause_lines:
        text, hits = json.loads(line)
        if (
            text in clauses
            or len(hits) != 100
            or any(
                type(j) is not int or not 0 <= j < len(ids) or not -1 <= v <= 1
                for j, v in hits
            )
        ):
            raise ValueError("Invalid clause results")
        clauses[text] = [(ids[j], v) for j, v in hits]
        check([k for k, _ in clauses[text]], allowed, 100)
        values = [v for _, v in clauses[text]]
        if values != sorted(values, reverse=True):
            raise ValueError("Unordered clause scores")
    subset = set(sample(project))
    output: list[dict[str, list[str]]] = []
    peaks: list[tuple[float, float]] = []
    for i, line in enumerate(lines):
        record = json.loads(line)
        a, b = record.pop("cosines")
        if not -1 <= b <= a <= 1:
            raise ValueError("Unexpected vector scores")
        peaks.append((a, b))
        row: dict[str, list[int]] = record
        if set(row) != set(ENGINES) | ({FULL} if i in subset else set()):
            raise ValueError("Missing or unexpected ranking")
        if any(
            type(j) is not int or not 0 <= j < len(ids)
            for ranks in row.values()
            for j in ranks
        ):
            raise ValueError("Invalid source position")
        decoded = {name: [ids[j] for j in positions] for name, positions in row.items()}
        if len(decoded.get(FULL, [])) > 10:
            raise ValueError("Unexpected hybrid search depth")
        for ranking in decoded.values():
            check(ranking, allowed)
        output.append(decoded)
    scoped(project, output, clauses)
    return output, peaks


def evaluate(
    project: Project, rows: list[dict[str, list[str]]]
) -> dict[str, list[set[int]]]:
    # Unlike arbitrary Markdown, these single-section notes all have an identical
    # framing cost. A partial passage leaves no room for a later complete one.
    frames: dict[str, str] = {}
    widths: set[int] = set()
    sources: dict[str, tuple[str, str, str]] = {}
    for n in project.notes:
        if n.state != "shared":
            continue
        k = project.uid(n.key)
        item = memory(project, n)
        revision = item.revision
        sources[k] = (n.key, n.text, revision)
        selected = {k: (None, k, 0, revision, n.text)}
        frame = pack([k], [], [], selected, {k: item}.__getitem__, 1750).context
        if verify(frame, sources) != [n.key] or n.text not in frame:
            raise ValueError("Expected a complete unescaped note")
        widths.add(len(frame.encode()) - len(n.text.encode()))
        frames[k] = frame
    if len(widths) != 1 or min(widths) < 4:
        raise ValueError("Expected fixed-width frames")
    scores: dict[str, list[set[int]]] = {}
    for i, (q, row) in enumerate(zip(project.questions, rows, strict=True)):
        required = {project.uid(k) for k in q.keys}
        for name, ranking in row.items():
            candidates, top, success, negatives = scores.setdefault(
                name, [set() for _ in range(4)]
            )
            context = ""
            for k in ranking[:CONTEXT]:
                if len((context + frames[k]).encode()) > 1750:
                    break
                context += frames[k]
            complete = verify(context, sources)
            if q.keys:
                if required.issubset(ranking):
                    candidates.add(i)
                if required.issubset(ranking[:10]):
                    top.add(i)
                if set(q.keys).issubset(complete):
                    success.add(i)
            elif ranking:
                negatives.add(i)
    return scores


def report(
    scores: dict[str, list[set[int]]], indices: set[int], subset: bool = False
) -> None:
    baseline = scores["lore"][2] & indices
    print(
        "engine | all returned | top 10 | packed | negatives returning context | gained | lost"
    )
    for name, counts in scores.items():
        if name == FULL and not subset:
            continue
        candidates, top, success, negatives = [group & indices for group in counts]
        print(
            name,
            len(candidates),
            len(top),
            len(success),
            len(negatives),
            len(success - baseline),
            len(baseline - success),
            sep=" | ",
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", type=Path)
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args()
    project = generate()
    if args.export:
        export(project, args.export)
        return
    if args.collect:
        collect(project, args.collect, args.results)
    rows, peaks = read(project, args.results)
    for row in rows:
        for engine in ("ai", "qmd-dense"):
            row[f"lore+{engine}"] = rrf([row["lore"], row[engine]], 50)
            row[f"2lore+{engine}"] = rrf([row["lore"], row["lore"], row[engine]], 50)
    # Optimistic development bound only. Keep at most ten negatives.
    for name, values in (
        ("peak", [a for a, _ in peaks]),
        ("gap", [a - b for a, b in peaks]),
    ):
        cutoff = sorted(
            (v for v, q in zip(values, project.questions, strict=True) if not q.keys),
            reverse=True,
        )[10]
        print(name, "strictly above", cutoff)
        for row, v in zip(rows, values, strict=True):
            row[name] = row["qmd-dense"] if v > cutoff else []
    scores = evaluate(project, rows)
    report(scores, set(range(len(rows))))
    report(scores, set(sample(project)), True)
    groups = ("code", "direct", "indirect", "current", "multi")
    print("engine |", " | ".join(groups))
    for name, (_, _, success, _) in scores.items():
        if name != FULL:
            counts = [
                sum(project.questions[i].category == g for i in success) for g in groups
            ]
            print(name, *counts, sep=" | ")


if __name__ == "__main__":
    main()
