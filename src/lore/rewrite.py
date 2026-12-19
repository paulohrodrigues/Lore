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


# Permission to act needs evidence for the operation as well as the topic.
OPERATIONS = (
    frozenset(
        [
            "cancel",
            "cancelar",
            "cancelamento",
            "cancelacion",
            "cancellation",
            "remove",
            "remover",
            "remocao",
            "delete",
            "excluir",
            "exclusao",
            "anular",
        ]
    ),
    frozenset(
        [
            "create",
            "creation",
            "criar",
            "criacao",
            "cadastrar",
            "cadastro",
            "register",
            "registro",
            "crear",
        ]
    ),
    frozenset(
        [
            "update",
            "change",
            "edit",
            "editar",
            "edicao",
            "atualizar",
            "atualizacao",
            "alterar",
            "alteracao",
            "modificar",
        ]
    ),
)


def supported_titles(
    query: str, titles: Iterable[tuple[int, str, str]], scores: dict[int, float]
) -> list[int]:
    """Rescue narrow requests only with exact title and independent vector support."""
    tokens = words(query)
    if not tokens or re.search(r"[^\w\s?.,!]", query):
        return []
    operations: list[frozenset[str]] = []
    pair = len(tokens) == 3 and tokens[1] in ("e", "and", "y")
    if pair:
        terms = tokens[::2]
        if len(set(terms)) != 2 or min(map(len, terms)) < 4:
            return []
    elif (
        tokens[0] in ("posso", "podemos", "can", "could", "puedo")
        and 3 <= len(tokens) <= 10
        and not {"and", "e", "y"}.intersection(tokens)
    ):
        operations = [group for group in OPERATIONS if group.intersection(tokens[1:])]
        if len(operations) != 1:
            return []
        terms = [t for t in tokens[1:] if len(t) >= 5 and t not in operations[0]]
    else:
        return []
    rows = list(titles)
    found: list[int] = []
    for term in terms:
        hit = title_hit([term], rows)
        if hit and hit[1] == "title":
            found.append(hit[0])
    ids = {i: uid for i, uid, _ in rows}
    if pair:
        return (
            found
            if len(found) == 2
            and ids[found[0]] != ids[found[1]]
            and all(scores[i] >= 0.40 for i in found)
            else []
        )
    if len(found) != 1:
        return []
    i = found[0]
    heading = next(title for key, _, title in rows if key == i)
    if not operations[0].intersection(words(heading)):
        return []
    other = max((score for j, score in scores.items() if ids[j] != ids[i]), default=0)
    return [i] if scores[i] >= 0.46 and scores[i] - other >= 0.15 else []
