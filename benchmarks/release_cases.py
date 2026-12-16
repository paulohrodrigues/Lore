"""Independent deployment workload with explicit and natural service names."""

from itertools import product
from random import Random

from benchmarks.evidence import Note, Project, Question

TOPICS = (
    ("retry limit", "limite de tentativas", "attempts"),
    ("cache lifetime", "tempo de vida do cache", "seconds"),
    ("request timeout", "tempo limite da requisição", "seconds"),
    ("upload limit", "limite de envio", "MB"),
    ("batch size", "tamanho do lote", "items"),
    ("log retention", "retenção de logs", "days"),
    ("worker count", "número de workers", "workers"),
    ("alert threshold", "limite de alerta", "errors"),
    ("backup interval", "intervalo de backup", "hours"),
    ("queue capacity", "capacidade da fila", "jobs"),
)


def generate() -> Project:
    rng = Random(761085)
    names = [
        " ".join(p)
        for p in product(
            [
                "Blue",
                "North",
                "Crystal",
                "Quiet",
                "Stone",
                "Amber",
                "Cedar",
                "Green",
                "Copper",
                "Snow",
                "Jade",
                "Black",
                "Gold",
                "Silver",
            ],
            [
                "Road",
                "Mail",
                "Grove",
                "Bridge",
                "Logic",
                "Field",
                "Garden",
                "Cove",
                "River",
                "Lake",
            ],
        )
    ]
    rng.shuffle(names)
    codes = [f"{s}-{n}" for n in range(520, 620) for s in ("SYS", "API", "OPS")]
    rng.shuffle(codes)
    notes: list[Note] = []
    cases: list[Question] = []
    for i in range(300):
        topic, pt, unit = TOPICS[i % 10]
        kind = (
            ("single", "natural", "translated", "compare", "pair")[i // 40]
            if i < 200
            else ("private", "expired", "superseded", "unknown", "other")[
                (i - 200) // 20
            ]
        )
        subject = names.pop() if kind in ("natural", "translated") else codes.pop()
        target = "production"
        keys: list[str] = []
        if kind == "compare":
            prompt = f"Compare the staging and production {topic} for {subject}."
            modes = [(subject, "staging"), (subject, target)]
        elif kind == "pair":
            second = codes.pop()
            prompt = f"Give the production {topic} for {subject} and {second}, in that order."
            modes = [(subject, target), (second, target)]
        else:
            prompt = (
                f"Em produção, qual valor usamos para {pt} no serviço {subject}?"
                if kind == "translated"
                else f"What is the production {topic} for {subject}?"
            )
            modes = [(subject, target)]
        for service, env in modes:
            if kind == "unknown":
                continue
            key = f"{service}-{env}"
            state = kind if kind in {"private", "expired", "superseded"} else "shared"
            attr, _, measure = (
                TOPICS[(i + 3) % 10] if kind == "other" else (topic, pt, unit)
            )
            notes.append(
                Note(
                    key,
                    f"{service} sets the {env} {attr} to {rng.randrange(3, 99)} {measure}.",
                    state,
                )
            )
            if i < 200:
                keys.append(key)
            if state == "shared":
                for verb in ("reviewed", "requested", "discussed"):
                    notes.append(
                        Note(
                            key + "-" + verb,
                            f"Operations {verb} a change to the {env} {attr} for {service}.",
                        )
                    )
        cases.append(Question(prompt, tuple(keys), kind))
    for j in range(10000 - len(notes)):
        notes.append(
            Note(
                f"log-{j}",
                f"Build {j + 1000} reported a change to the {TOPICS[j % 10][0]} on the integration cluster.",
            )
        )
    rng.shuffle(notes)
    rng.shuffle(cases)
    return Project("deployment", 761085, notes, cases)
