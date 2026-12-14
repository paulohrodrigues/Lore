"""Fresh synthetic travel policy project for one independent hook comparison."""

from random import Random

from benchmarks.evidence import Note, Project, Question

FAMILIES = [
    (
        "bags",
        "Each checked suitcase may weigh up to {} kg.",
        "What is the maximum weight of a checked bag",
        "Qual o peso máximo da bagagem despachada",
    ),
    (
        "bicycles",
        "Each train carries up to {} bicycles.",
        "How many bikes fit on a train",
        "Quantas bicicletas o trem pode levar",
    ),
    (
        "tickets",
        "Unused tickets remain valid for {} days.",
        "How long can I keep an unused ticket",
        "Por quantos dias vale o bilhete não utilizado",
    ),
    (
        "boarding",
        "Boarding closes {} minutes before departure.",
        "How early does boarding close",
        "Quantos minutos antes da partida termina o embarque",
    ),
    (
        "parking",
        "Overnight parking costs {} euros per night.",
        "How much does a night of parking cost",
        "Quanto custa uma noite no estacionamento",
    ),
    (
        "meals",
        "Meals must be ordered at least {} hours ahead.",
        "How far ahead must meals be booked",
        "Com quantas horas de antecedência devo reservar refeições",
    ),
    (
        "wifi",
        "Each passenger receives {} MB of free Wi-Fi data.",
        "How much complimentary wireless data do I get",
        "Qual é a franquia gratuita de internet por passageiro",
    ),
    (
        "groups",
        "Group discounts start at {} travelers.",
        "What is the minimum party size for a group discount",
        "Qual o tamanho mínimo do grupo para obter desconto",
    ),
    (
        "lockers",
        "Station lockers hold luggage for up to {} hours.",
        "How long can I leave luggage in a station locker",
        "Por quantas horas posso deixar malas no armário da estação",
    ),
    (
        "shuttles",
        "Airport shuttles depart every {} minutes.",
        "How often does the airport transfer run",
        "Qual o intervalo entre os ônibus para o aeroporto",
    ),
]
COUNTS = (8, 10, 12, 16, 18, 22, 24, 28, 30, 32)


def generate() -> Project:
    rng = Random(85329)
    cities = [
        "Adler",
        "Bergen",
        "Coral",
        "Delta",
        "Evora",
        "Faro",
        "Garda",
        "Hilton",
        "Inlet",
        "Jordan",
    ]
    routes = [
        "Bay",
        "Castle",
        "Creek",
        "Dune",
        "East",
        "Fields",
        "Garden",
        "Heights",
        "Inn",
        "Junction",
        "Key",
        "Landing",
        "Marina",
        "North",
        "Orchard",
        "Park",
        "Quay",
        "Ridge",
        "South",
        "West",
    ]
    entities = [f"{a} {b}" for a in cities for b in routes]
    rng.shuffle(entities)
    codes = rng.sample(range(1000, 10000), 200)
    topics = [j for j, size in enumerate(COUNTS) for _ in range(size)]
    rng.shuffle(topics)
    notes: list[Note] = []
    questions: list[Question] = []
    for i, entity in enumerate(entities):
        topic = topics[i]
        key = f"TR-{codes[i]}"
        alias = (
            f"{'Linha' if i % 10 >= 5 else 'Line'} {routes[i // 10]} {cities[i % 10]}"
        )
        label = f"{entity} ({key}, {alias})"
        mode = i % 5
        lang = 2 + i // 5 % 2
        subject = (key, entity, entity, alias, entity)[mode]

        def prompt(
            t: int,
            lang: int = lang,
            mode: int = mode,
            subject: str = subject,
            entity: str = entity,
        ) -> str:
            body = FAMILIES[t][lang]
            if mode == 2:
                body += "? " + FAMILIES[(t + 1) % 10][lang]
            if mode == 4:
                return f"{body} {'on' if lang == 2 else 'em'} {entity}?"
            return f"{subject}: {body}?"

        def add(t: int, k: str, state: str = "shared", label: str = label) -> None:
            sentence = FAMILIES[t][1].format(
                rng.randrange(5, 95) if state == "shared" else rng.randrange(120, 210)
            )
            notes.append(Note(k, f"{label}. {sentence}", state))

        add(topic, key)
        keys = (key,)
        if mode == 2:
            add((topic + 1) % 10, key + "b")
            keys += (key + "b",)
        if mode == 1:
            add(topic, key + "old", "superseded")
        questions.append(
            Question(
                prompt(topic),
                keys,
                ("code", "current", "multi", "alias", "inline")[mode],
            )
        )
        if i < 100:
            state = ("private", "expired", "absent", "absent")[i // 5 % 4]
            other = (topic + 4) % 10
            if state != "absent":
                add(other, key + "hidden", state)
            questions.append(Question(prompt(other), (), state))
    logs = [
        (e, a, f[0])
        for e in entities
        for a in (
            "checked",
            "inspected",
            "discussed",
            "reviewed",
            "reported",
            "tracked",
            "documented",
            "flagged",
        )
        for f in FAMILIES
    ]
    rng.shuffle(logs)
    for i, (entity, action, topic) in enumerate(logs[: 10000 - len(notes)]):
        notes.append(
            Note(
                f"log-{i}",
                f"Staff at {entity} {action} {topic} during a station visit.",
            )
        )
    rng.shuffle(notes)
    rng.shuffle(questions)
    return Project("travel", 85329, notes, questions)
