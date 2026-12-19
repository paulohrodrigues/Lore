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


# Keep unknown aspects as mandatory terms. Never insert raw query syntax into FTS.
FRAME = frozenset(
    [
        "a",
        "o",
        "as",
        "os",
        "um",
        "uma",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "em",
        "na",
        "nas",
        "nos",
        "por",
        "posso",
        "podemos",
        "can",
        "could",
        "i",
        "we",
        "the",
        "an",
        "in",
        "on",
        "of",
        "does",
    ]
)
ALIASES = (
    ("editar", "editaram", "editam", "edicao", "edicoes"),
    ("simultaneo", "simultanea", "simultaneos", "simultaneas", "simultaneamente"),
)


def focus_queries(query: str) -> list[str]:
    """Build at most two conjunctive FTS expressions for short questions."""
    query = re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", " ", query)
    tokens = words(query)
    if (
        not 2 <= len(tokens) <= 16
        or re.search(r"[^\w\s?.,!]|_", query)
        or not all(t.isalpha() for t in tokens)
        or set(tokens).intersection(
            ("nao", "sem", "nunca", "not", "never", "without", "or", "ou")
        )
    ):
        return []
    text = re.sub(r" e agora$", "", " ".join(tokens))
    text = re.sub(
        r"^(?:como funcionam|qual e a regra|quais sao as regras|what are the rules for|what is the rule for) ",
        "",
        text,
    )
    text = re.sub(r"\bao mesmo tempo\b", "simultaneamente", text)
    parts = re.split(r"\b(?:e|and)\b", text)
    if len(parts) > 2:
        return []
    expressions: list[str] = []
    for part in parts:
        terms = [
            t
            for t in part.split()
            if t not in FRAME and not (t == "no" and tokens[0] == "posso")
        ]
        if len(parts) == 2 and len(terms) == 1 and len(terms[0]) >= 6:
            expressions.append(f'title : "{terms[0]}"')
            continue
        if len(terms) == 3 and terms[1] in ("diferencia", "distinguishes"):
            del terms[1]
        if (
            len(terms) == 3
            and terms[0] in ("colocar", "put")
            and tokens[0] in ("posso", "can")
        ):
            del terms[0]
        if (
            not 2 <= len(set(terms)) <= 5
            or min(map(len, terms)) < 3
            or max(map(len, terms)) < 4
        ):
            return []
        clauses: list[str] = []
        for term in dict.fromkeys(terms):
            variants = next((group for group in ALIASES if term in group), (term,))
            clauses.append("(" + " OR ".join(f'"{v}"' for v in variants) + ")")
        expressions.append(" AND ".join(clauses))
    if all(expr.startswith("title :") for expr in expressions):
        return []
    return expressions


def comparison_supported(query: str, body: str) -> bool:
    """Check a direct comparison predicate between the requested terms."""
    terms = [t for t in words(query) if t not in FRAME]
    if len(terms) != 3 or terms[1] not in ("diferencia", "distinguishes"):
        return False
    first, _, last = terms
    for sentence in re.split(r"[.?!;\n]", body):
        tokens = words(sentence)
        for i, term in enumerate(tokens[:-2]):
            if (
                term == first
                and tokens[i + 1]
                in ("ignora", "diferencia", "ignores", "distinguishes")
                and tokens[i + 2] == last
            ):
                return True
    return False
