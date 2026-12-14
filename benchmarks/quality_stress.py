"""Paired wording and hard-negative stress test, never an independent sample."""

import re
from random import Random

from benchmarks.delivery import FACTS, generate
from benchmarks.evidence import Note, Project

# Alternate statements preserve the value and unit. The third statement gives
# a different quantity about the same topic, never the requested policy.
VARIANTS = [
    (
        "We retain the outputs of each build for {} days.",
        "Os arquivos gerados pelo build duram {} dias.",
        "The last build produced {} artifacts.",
    ),
    (
        "Merging takes sign-off by {} reviewers.",
        "A equipe exige o aval de {} revisores para integrar a mudança.",
        "There were {} pending code reviews yesterday.",
    ),
    (
        "Tests must exercise at least {}% of the code.",
        "Os testes precisam cobrir no mínimo {}% do código.",
        "Our last coverage report contained {} lines.",
    ),
    (
        "Each stage enables the new version for {}% of users.",
        "Cada etapa libera a nova versão para {}% dos usuários.",
        "The previous rollout started {} minutes late.",
    ),
    (
        "After a release we have {} hours to restore the prior version.",
        "Podemos voltar à versão anterior em até {} horas após a publicação.",
        "The last rollback took {} minutes to finish.",
    ),
    (
        "A runner processes at most {} builds at once.",
        "O executor pode rodar até {} builds ao mesmo tempo.",
        "We retired {} build runners this year.",
    ),
    (
        "The largest permitted container image weighs {} megabytes.",
        "O teto para uma imagem de contêiner é de {} MB.",
        "We scanned {} container images last night.",
    ),
    (
        "After {} idle days a branch is removed.",
        "Uma branch sem atividade é excluída depois de {} dias.",
        "The last cleanup removed {} inactive branches.",
    ),
    (
        "Deploys are cancelled if they exceed {} minutes.",
        "Após {} minutos a implantação é interrompida por tempo excedido.",
        "The last deployment involved {} engineers.",
    ),
    (
        "The on-call team has {} minutes to confirm an incident.",
        "O plantonista deve acusar o recebimento do incidente em até {} minutos.",
        "The support team handled {} incidents last week.",
    ),
]


def generate_mixed() -> Project:
    project = generate()
    rng = Random(2856)
    notes: list[Note] = []
    distractors: list[Note] = []
    for note in project.notes:
        if note.key.startswith("event-") or note.state != "shared":
            notes.append(note)
            continue
        prefix, statement = note.text.split(". ", 1)
        (value,) = re.findall(r"\d+", statement)
        (idx,) = [
            i for i, family in enumerate(FACTS) if family[1].format(value) == statement
        ]
        text = VARIANTS[idx][rng.randrange(2)].format(value)
        notes.append(Note(note.key, f"{prefix}. {text}"))
        other = VARIANTS[(idx + 1) % 10][2].format(rng.randrange(1, 90))
        distractors.append(Note("history-" + note.key, f"{prefix}. {other}"))
    for i, n in enumerate(notes):
        if distractors and n.key.startswith("event-"):
            notes[i] = distractors.pop()
    return Project("mixed", 2856, notes, project.questions)
