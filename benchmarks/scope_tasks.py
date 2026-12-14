"""C15 synthetic support requests. A single requested value must be unambiguous."""

from typing import NamedTuple

from benchmarks.version_tasks import prompt as baseline

# Each adjacent pair shares a diagnostic code across unrelated products.
PRODUCTS = (
    ("Alba", "thumbnail encoder", "bad palette", "invalid crop", "image"),
    ("Birch", "billing ledger", "closed period", "missing amount", "ledger"),
    ("Clover", "font loader", "duplicate glyph", "broken kerning", "type"),
    ("Dune", "calendar importer", "missing timezone", "invalid recurrence", "calendar"),
    ("Ember", "audio mixer", "muted channel", "sample rate mismatch", "audio"),
    ("Fjord", "parcel tracker", "unknown depot", "missing route", "shipping"),
    ("Grove", "query engine", "unknown column", "missing join", "query"),
    ("Haze", "video player", "empty playlist", "unsupported codec", "video"),
    ("Iris", "address validator", "invalid postcode", "unknown district", "address"),
    ("Jade", "chart renderer", "axis overflow", "missing legend", "charts"),
    ("Kite", "document printer", "empty tray", "unknown paper size", "print"),
    ("Lotus", "job scheduler", "invalid schedule", "duplicate job", "jobs"),
    ("Mica", "translation editor", "unknown locale", "missing placeholder", "locale"),
    ("Nori", "inventory counter", "unknown warehouse", "negative stock", "stock"),
    ("Opal", "map viewer", "invalid zoom", "missing layer", "maps"),
    ("Pine", "mail formatter", "empty recipient", "invalid subject", "mail"),
)


class Case(NamedTuple):
    group: str
    question: str
    required: tuple[str, ...]
    competing: tuple[str, ...] = ()


def generate() -> tuple[list[str], list[Case]]:
    notes: list[str] = []
    cases: list[Case] = []
    for i, (name, role, old, new, team) in enumerate(PRODUCTS):
        code = f"E{42 + i // 2}"
        a = f"{name} {role} v2.4 reports {code} for {old}."
        b = f"{name} {role} v2.14 reports {code} for {new}."
        c = f"{name} {role} routes {code} to team {team} across all releases."
        notes.extend(
            (
                a,
                b,
                c,
                f"{name} {role} v2.4 retries {code} after 2.14 seconds.",
                f"{name} {role} v2.14 retries {code} after 2.4 seconds.",
            )
        )
        other, subsystem, cause, _, _ = PRODUCTS[i ^ 1]
        peer = f"{other} {subsystem} v2.4 reports {code} for {cause}."
        pt = i % 2
        cases.extend(
            (
                Case(
                    "explicit",
                    f"Vi {code} no {name} 2.14. Qual é a causa?"
                    if pt
                    else f"Why does {name} 2.14 emit {code}?",
                    (b,),
                ),
                Case(
                    "implicit",
                    f"What triggers {code} in the {role} at release 2.4?"
                    if pt
                    else f"Na versão 2.4 do {role}, o que provoca {code}?",
                    (a,),
                ),
                Case(
                    "invariant",
                    f"Quem recebe chamados de {code} no {name}?"
                    if pt
                    else f"Which team handles {code} in {name}?",
                    (c,),
                ),
                Case(
                    "compare",
                    f"Compare the causes of {code} in {name} 2.4 and 2.14."
                    if pt
                    else f"Como mudou a causa de {code} do {name} 2.4 para o 2.14?",
                    (a, b),
                ),
                Case(
                    "partial",
                    f"Qual a causa de {code} no {name} 2.14 e o SLA de resolução?"
                    if pt
                    else f"For {name} 2.14, what causes {code} and what is the resolution SLA?",
                    (b,),
                ),
                Case(
                    "version",
                    f"What single cause explains my {name} {code} error?"
                    if pt
                    else f"Qual é a causa específica do meu erro {code} no {name}?",
                    (),
                    (a, b),
                ),
                Case(
                    "product",
                    f"Qual a causa do meu erro {code} na versão 2.4?"
                    if pt
                    else f"What caused my {code} failure on release 2.4?",
                    (),
                    (a, peer),
                ),
                Case(
                    "absent",
                    f"Which team owns {code} in {name}X?"
                    if pt
                    else f"Que equipe atende {code} no produto {name}X?",
                    (),
                ),
            )
        )
    return notes, cases


def prompt(q: str, items: list[str]) -> str:
    return (
        "For a request for one cause or owner, abstain if multiple products or releases fit and disagree. "
        "An omitted version is acceptable for a rule covering all releases. A unique subsystem can identify the product. "
        "Explicit comparisons require each requested release. Distinguish release numbers from measurements. "
        + baseline(q, items)
    )
