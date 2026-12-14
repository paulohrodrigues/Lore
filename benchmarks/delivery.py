"""Independent software delivery project for the frozen C12 policies."""

from random import Random

from benchmarks.evidence import Note, Project, Question

FACTS = [
    (
        "artifacts",
        "Build artifacts are deleted after {} days.",
        "How long do we keep build artifacts?",
        "Quanto tempo guardamos os artefatos de build?",
    ),
    (
        "reviews",
        "A change needs {} reviewer approvals before merging.",
        "How many reviewers must approve a merge?",
        "Quantas aprovações liberam o merge?",
    ),
    (
        "tests",
        "The minimum test coverage is {} percent.",
        "What percentage of test coverage is required?",
        "Qual o percentual mínimo de cobertura de testes?",
    ),
    (
        "rollouts",
        "Each rollout exposes {} percent of users to the new release.",
        "What share of users gets the release per rollout?",
        "Que porcentagem de usuários recebe a versão em cada etapa?",
    ),
    (
        "rollback",
        "A rollback is allowed for {} hours after deployment.",
        "How long is the rollback window?",
        "Por quanto tempo podemos reverter o deploy?",
    ),
    (
        "runners",
        "We allow {} concurrent build jobs per runner.",
        "How many builds can run in parallel per runner?",
        "Quantos builds simultâneos são permitidos por executor?",
    ),
    (
        "images",
        "Container images cannot exceed {} MB.",
        "What size limit applies to container images?",
        "Qual o tamanho máximo da imagem de contêiner?",
    ),
    (
        "branches",
        "We prune branches after {} days of inactivity.",
        "When do we remove inactive branches?",
        "Quando removemos branches inativas?",
    ),
    (
        "deploys",
        "The deployment timeout is {} minutes.",
        "How much time can a deployment take before timing out?",
        "Qual o limite de tempo de uma implantação?",
    ),
    (
        "incidents",
        "Incidents must be acknowledged within {} minutes.",
        "How quickly must we acknowledge an incident?",
        "Qual o prazo para confirmar o recebimento de um incidente?",
    ),
]


def generate() -> Project:
    rng = Random(64823)
    first = [
        "Atlas",
        "Breeze",
        "Canyon",
        "Drift",
        "Echo",
        "Finch",
        "Galaxy",
        "Horizon",
        "Indigo",
        "Jet",
    ]
    second = [
        "Agent",
        "Bridge",
        "Console",
        "Desk",
        "Engine",
        "Factory",
        "Gate",
        "Hub",
        "Index",
        "Jobs",
        "Kit",
        "Lab",
        "Monitor",
        "Node",
        "Orbit",
        "Portal",
        "Queue",
        "Relay",
        "Studio",
        "Vault",
    ]
    names = [f"{a} {b}" for a in first for b in second]
    rng.shuffle(names)
    codes = rng.sample(range(1000, 10000), 200)
    topics = [i for i in range(10) for _ in range(20)]
    rng.shuffle(topics)
    notes: list[Note] = []
    questions: list[Question] = []
    for i, name in enumerate(names):
        code = f"DEV-{codes[i]}"
        topic = topics[i]
        mode = i % 5
        lang = 2 + (i // 5) % 2
        subject = (name, code, name.lower(), name, name)[mode]
        prefix = f"{name} [{code}]"
        keys = [code]
        if mode == 4:
            keys.append(code + "-extra")
        for j, key in enumerate(keys):
            t = (topic + 3 * j) % 10
            notes.append(
                Note(key, f"{prefix}. " + FACTS[t][1].format(rng.randrange(2, 90)))
            )
        if mode == 1:
            notes.append(
                Note(
                    code + "-old",
                    f"{prefix}. " + FACTS[topic][1].format(91),
                    "superseded",
                )
            )
        for negative in range(2 if i < 100 else 1):
            idx = (topic + negative) % 10
            category = ("inline", "code", "lowercase", "multiline", "multi")[mode]
            if negative:
                category = ("private", "expired", "unknown", "missing", "ambiguous")[
                    i // 10 % 5
                ]
                if category in ("private", "expired"):
                    notes.append(
                        Note(
                            code + "-hidden",
                            f"{prefix}. " + FACTS[idx][1].format(93),
                            category,
                        )
                    )
                if category == "unknown":
                    subject = f"Orchid {second[i % 20]}"
                if category == "missing":
                    idx = i % 5 + 5 * (i // 50)
                    subject = ""
                if category == "ambiguous":
                    subject = name.split()[0]
            body = FACTS[idx][lang]
            if mode == 4:
                body += " " + FACTS[(idx + 3) % 10][lang]
            if not subject:
                prompt = body
            elif mode == 0:
                prompt = (
                    body[:-1] + (" for " if lang == 2 else " para ") + subject + "?"
                )
            elif mode == 1:
                prompt = f"[{subject}] {body}"
            elif mode == 2:
                prompt = f"{subject}: {body}"
            elif mode == 3:
                prompt = f"{subject}\n{body}"
            else:
                prompt = f"{subject} — {body}"
            questions.append(
                Question(prompt, () if negative else tuple(keys), category)
            )
    events = [
        (n, verb, topic)
        for n in names
        for verb in (
            "examined",
            "discussed",
            "listed",
            "reviewed",
            "documented",
            "tracked",
            "revisited",
            "checked",
        )
        for topic, *_ in FACTS
    ]
    rng.shuffle(events)
    for i, (name, verb, topic) in enumerate(events[: 10000 - len(notes)]):
        notes.append(
            Note(f"event-{i}", f"The {name} team {verb} {topic} in a planning session.")
        )
    rng.shuffle(notes)
    rng.shuffle(questions)
    return Project("delivery", 64823, notes, questions)
