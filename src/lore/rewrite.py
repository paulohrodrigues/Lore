"""A conservative title query for informal requests about a topic."""

import re
import unicodedata
from collections.abc import Iterable

# Strip only a leading request for context. Keep the entire remaining subject.
INTRO = re.compile(
    r"^(?:(?:vc|voce|tu|e) )?"
    r"(?:(?:tem |lembra |recorda |sabe )?(?:o |a |da |do )?(?:contexto|questao|decisao)|"
    r"lembra|recorda|(?:oq|o que) (?:a gente decidiu|decidimos)|"
    r"(?:do you )?remember(?: the decision)?|what did we decide|remind me|context)"
    r" (?:sobre |about |on )?(?:(?:a |o )?(?:questao|decisao) )?"
    r"(?:(?:do|da|dos|das|de|a|o|the) )?(.+)$"
)


def words(text: str) -> list[str]:
    folded = unicodedata.normalize("NFD", text.casefold())
    return re.findall(
        r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c))
    )


def subject(query: str) -> list[str]:
    if re.search(r"[^\w\s?.,!]", query):
        return []
    match = INTRO.fullmatch(" ".join(words(query)))
    if not match:
        return []
    terms = match[1].split()
    if not 1 <= len(terms) <= 5 or not any(len(t) >= 4 for t in terms):
        return []
    return terms


def missing_letter(term: str, token: str) -> bool:
    return (
        len(token) == len(term) + 1
        and 6 <= len(token) <= 40
        and token.isalpha()
        and any(token[:i] + token[i + 1 :] == term for i in range(1, len(token) - 1))
    )


def title_hit(
    terms: list[str], titles: Iterable[tuple[int, str, str]]
) -> tuple[int, str] | None:
    """Require a unique note and prefer exact matches over single deletions."""
    if not terms:
        return None
    exact: dict[str, int] = {}
    fuzzy: dict[str, int] = {}
    for i, uid, title in titles:
        tokens = words(title)
        if any(tokens[k : k + len(terms)] == terms for k in range(len(tokens))):
            exact.setdefault(uid, i)
        elif len(terms) == 1 and any(missing_letter(terms[0], t) for t in tokens):
            fuzzy.setdefault(uid, i)
    hits = exact or fuzzy
    if len(hits) != 1:
        return None
    return next(iter(hits.values())), "title" if exact else "title_typo"
