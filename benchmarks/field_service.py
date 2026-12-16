"""Fresh C20 synthetic project. No reserved portal material is used."""

from random import Random

from benchmarks.evidence import Note, Project, Question

FIELDS = (
    ("inspection radius", "raio de inspeção", "metres"),
    ("sensor polling interval", "intervalo de leitura do sensor", "seconds"),
    ("route history window", "prazo do histórico de rotas", "days"),
    ("offline map allowance", "limite de mapas offline", "MB"),
    ("dispatch capacity", "capacidade de despacho", "vehicles"),
    ("charge warning threshold", "limite do alerta de carga", "percent"),
    ("location precision", "precisão da localização", "metres"),
    ("photo quota", "cota de fotos", "images"),
    ("reporting interval", "intervalo de envio do relatório", "minutes"),
    ("checkpoint count", "número de pontos de controle", "stops"),
)


def generate() -> Project:
    rng = Random(61220)
    notes: list[Note] = []
    questions: list[Question] = []
    codes = [
        f"{prefix}-{i}" for prefix in ("FLD", "GPS", "MAP") for i in range(300, 400)
    ]
    rng.shuffle(codes)
    for i, code in enumerate(codes):
        en, pt, unit = FIELDS[i % 10]
        compare = (i // 10) % 2 == 1
        portuguese = (i % 2 == 0) ^ bool((i // 20) % 2)
        prompt = (
            (
                f"Compare {pt} de {code} nos modos urbano e rural."
                if portuguese
                else f"Compare the urban and rural {en} for {code}."
            )
            if compare
            else (
                f"Quanto vale {pt} no modo rural de {code}?"
                if portuguese
                else f"What is the rural {en} on {code}?"
            )
        )
        keys: list[str] = []
        kind = "compare" if compare else "single"
        state = "shared"
        if i >= 200:
            kind = ("private", "expired", "superseded", "unknown", "other")[
                i // 20 - 10
            ]
            if kind == "unknown":
                questions.append(Question(prompt, (), kind))
                continue
            if kind == "other":
                en, pt, unit = FIELDS[(i + 3) % 10]
            else:
                state = kind
        for mode in ("urban", "rural"):
            fact = code + "-" + mode
            value = rng.randrange(2, 45) + (45 if mode == "rural" else 0)
            notes.append(
                Note(fact, f"{code} sets the {mode} {en} to {value} {unit}.", state)
            )
            if i < 200 and (compare or mode == "rural"):
                keys.append(fact)
        if state == "shared":
            for j, verb in enumerate(
                ("discussed", "reviewed", "checked", "audited", "revisited", "listed")
            ):
                notes.append(
                    Note(
                        f"{code}-log-{j}",
                        f"Operations {verb} the {en} for {code} in urban and rural modes.",
                    )
                )
        questions.append(Question(prompt, tuple(keys), kind))
    for j in range(10000 - len(notes)):
        name = f"Station {j // 10 + 1}"
        topic = FIELDS[j % 10][0]
        notes.append(
            Note(
                f"station-{j}",
                f"{name} logged a maintenance request concerning the {topic}.",
            )
        )
    rng.shuffle(notes)
    rng.shuffle(questions)
    return Project("field-service", 61220, notes, questions)
