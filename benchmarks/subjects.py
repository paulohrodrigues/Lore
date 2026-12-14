"""Synthetic ablation of subject lookup and numeric masking at ranking time."""

import re
from collections import defaultdict
from dataclasses import dataclass

NAME = re.compile(r"\b(?:[A-Z]{2,}-\d+|[A-Z][a-z]+(?: [A-Z][a-z]+){1,3})\b")
WORD = re.compile(r"\b[\w-]+\b")
PREPOSITION = re.compile(
    r"\b(?:at|for|on|in|of|from|em|de|para|no|na|da|do)\s*$", re.IGNORECASE
)


def names(text: str) -> set[str]:
    return {match[0].removeprefix("The ").casefold() for match in NAME.finditer(text)}


def projection(text: str) -> str:
    """Embed a separate view. Never substitute it for the verified source."""
    masked = NAME.sub(" ", text)
    masked = re.sub(r"\b\d+(?:[.,]\d+)?\b", "N", masked)
    return " ".join(masked.strip(" \n\t[]().,:—-").split())


@dataclass(frozen=True)
class Request:
    subject: str
    clauses: tuple[str, ...]


def parse(query: str, catalog: set[str]) -> Request | None:
    words = list(WORD.finditer(query))
    matches: list[tuple[str, int, int]] = []
    for start, word in enumerate(words):
        for end in range(min(start + 4, len(words)), start, -1):
            phrase = query[word.start() : words[end - 1].end()].casefold()
            if phrase in catalog:
                matches.append((phrase, word.start(), words[end - 1].end()))
                break
    if len(matches) != 1:
        return None
    subject, left, right = matches[0]
    before = PREPOSITION.sub("", query[:left].rstrip()).strip(" \t\n[]():—-")
    after = query[right:].strip(" \t\n[]():—-")
    body = f"{before} {after}".strip()
    clauses = tuple(q.strip() + "?" for q in body.split("?") if WORD.search(q))
    if not 1 <= len(clauses) <= 3:
        return None
    return Request(subject, clauses)


def group(texts: dict[str, str]) -> dict[str, dict[str, list[str]]]:
    """Index by subject, then by projection. Preserve colliding source IDs."""
    groups: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for key, text in texts.items():
        view = projection(text)
        if view:
            for name in names(text):
                groups[name][view].append(key)
    return dict(groups)


def select(
    request: Request,
    groups: dict[str, dict[str, list[str]]],
    rankings: dict[str, list[tuple[str, float]]],
    gap: float,
) -> list[str]:
    selected: list[str] = []
    for clause in request.clauses:
        ranking = rankings[clause]
        for view, score in ranking:
            if ranking[0][1] - score > gap:
                break
            keys = groups[request.subject].get(view)
            if keys:
                selected.extend(sorted(keys))
                break
    return list(dict.fromkeys(selected))
