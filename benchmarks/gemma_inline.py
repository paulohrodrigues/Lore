"""Exploratory R03 entity extraction for questions outside the R04 grammar."""

import re

ENTITY = re.compile(r"\b(?:[A-Z]{2,}-\d+|[A-Z][a-z]+(?: [A-Z][a-z]+)+)\b")


def rewrite(query: str) -> str:
    matches = list(ENTITY.finditer(query))
    if len(matches) != 1 or ":" in query or "—" in query:
        return query
    match = matches[0]
    left = query[: match.start()].rstrip()
    right = query[match.end() :].lstrip()
    left = re.sub(
        r"\s+(?:at|for|in|of|on|from|em|de|do|da|no|na|para)$",
        "",
        left,
        flags=re.IGNORECASE,
    )
    question = (left + " " + right).strip()
    question = re.sub(r" +([?.!,])", r"\1", question)
    if not re.search(r"\w", question):
        return query
    return f"{match[0]}: {question}"
