"""Generate independent synthetic projects without querying either index."""

import hashlib
import json
from dataclasses import asdict, dataclass
from random import Random
from uuid import NAMESPACE_URL, uuid5


@dataclass(frozen=True)
class Note:
    key: str
    text: str
    state: str = "shared"


@dataclass(frozen=True)
class Question:
    prompt: str
    keys: tuple[str, ...]
    category: str


@dataclass(frozen=True)
class Project:
    name: str
    seed: int
    notes: list[Note]
    questions: list[Question]

    def digest(self) -> str:
        raw = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode()).hexdigest()

    def uid(self, key: str) -> str:
        return str(uuid5(NAMESPACE_URL, f"lore/phase6/{self.name}/{key}"))


# Each family describes a different policy. English and Portuguese questions
# use different entities, never two votes for translations of one fact.
DEV = [
    (
        "Audit archives expire after {v} days.",
        "When are audit archives deleted",
        "Quando os registros de auditoria são apagados",
    ),
    (
        "Invoice uploads are limited to {v} MB.",
        "How large can an invoice upload be",
        "Qual o tamanho máximo de uma fatura enviada",
    ),
    (
        "A batch holds at most {v} refunds.",
        "How many refunds fit in one batch",
        "Quantos reembolsos cabem em um lote",
    ),
    (
        "A locked account reopens in {v} minutes.",
        "How long until a locked account reopens",
        "Quando uma conta bloqueada volta a funcionar",
    ),
    (
        "Each catalog page lists {v} products.",
        "How many products appear per catalog page",
        "Quantos itens aparecem por página do catálogo",
    ),
    (
        "Reconciliation runs every {v} hours.",
        "How often does reconciliation run",
        "Qual a frequência da conciliação",
    ),
    (
        "A cart accepts {v} distinct items.",
        "What is the item limit in a cart",
        "Quantos itens diferentes posso pôr no carrinho",
    ),
    (
        "Delivery estimates include a buffer of {v} hours.",
        "What slack is included in shipping estimates",
        "Qual a margem de tempo da previsão de entrega",
    ),
    (
        "A voucher stays valid for {v} days.",
        "How long does a voucher last",
        "Em quanto tempo vence o vale",
    ),
    (
        "The low stock warning starts at {v} units.",
        "What stock level triggers a warning",
        "Quando o estoque baixo dispara um alerta",
    ),
]

TEST = [
    (
        "Telemetry uses a sampling period of {v} seconds.",
        "Give the interval between telemetry samples",
        "Informe o intervalo entre amostras de telemetria",
    ),
    (
        "The build farm allows {v} parallel jobs.",
        "State the concurrency limit for builds",
        "Informe quantos trabalhos de compilação rodam em paralelo",
    ),
    (
        "A trace spans at most {v} services.",
        "Find the maximum services covered by one trace",
        "Descubra o total máximo de serviços em um rastreamento",
    ),
    (
        "Log rotation begins at {v} GB.",
        "At what size do logs rotate",
        "Com qual volume os logs são rotacionados",
    ),
    (
        "Failover requires {v} missed heartbeats.",
        "How many missing heartbeats trigger failover",
        "Quantos sinais perdidos ativam a contingência",
    ),
    (
        "Each shard has {v} replicas.",
        "Report the replica count per shard",
        "Diga quantas réplicas existem por partição",
    ),
    (
        "The container pool reserves {v} CPU cores.",
        "Find the reserved CPU cores for the container pool",
        "Indique os núcleos reservados para o conjunto de contêineres",
    ),
    (
        "Deployments pause for {v} seconds between waves.",
        "Give the delay between rollout waves",
        "Diga quanto dura a pausa entre ondas de implantação",
    ),
    (
        "A backup snapshot uses {v} GB.",
        "Report storage per backup snapshot",
        "Indique o espaço ocupado por uma cópia de segurança",
    ),
    (
        "The gateway accepts {v} concurrent connections.",
        "State the gateway connection ceiling",
        "Diga o limite de conexões simultâneas do gateway",
    ),
]


PARAPHRASES = [
    (
        "How long do we keep archived audit data",
        "Por quanto tempo mantemos os arquivos de auditoria",
    ),
    (
        "What is the maximum file size when submitting an invoice",
        "Qual o tamanho máximo do arquivo ao enviar uma fatura",
    ),
    (
        "How many refunds can I submit together in a batch",
        "Quantos reembolsos posso mandar de uma só vez",
    ),
    (
        "When can I sign in again after a lockout",
        "Quanto preciso esperar para entrar depois de um bloqueio",
    ),
    (
        "How many listings fit before I need the next page",
        "Quantos produtos vejo antes de passar à próxima página",
    ),
    (
        "How much time separates reconciliation runs",
        "Quanto tempo separa duas conciliações",
    ),
    (
        "How many distinct items will fit in my shopping basket",
        "Quantos produtos diferentes cabem no meu carrinho",
    ),
    (
        "How much extra time do we promise for shipping",
        "Quanto tempo extra prevemos no prazo de envio",
    ),
    ("When does my voucher become unusable", "Depois de quantos dias perco meu vale"),
    (
        "When will I be warned to replenish inventory",
        "Com quantas unidades restantes recebo aviso de reposição",
    ),
]
OTHER_PARAPHRASES = [
    (
        "How often do we collect monitoring readings",
        "De quanto em quanto tempo coletamos as métricas",
    ),
    (
        "How many compilations can run at once",
        "Qual a capacidade simultânea de compilação",
    ),
    (
        "What is the service cap for a distributed request trace",
        "Por quantos serviços podemos acompanhar uma requisição",
    ),
    (
        "When does the current log file roll over",
        "A partir de que tamanho trocamos o arquivo de registros",
    ),
    (
        "How many lost health signals before we switch nodes",
        "Quantos sinais de vida podem falhar até trocar o nó",
    ),
    (
        "How many copies are configured for each data partition",
        "Quantas cópias há para cada fragmento de dados",
    ),
    (
        "How much compute is set aside for containers",
        "Quanta capacidade de processamento fica reservada aos contêineres",
    ),
    (
        "How long to wait before deploying the next group",
        "Quanto esperamos antes de publicar o próximo grupo",
    ),
    (
        "How much space do I need for one point-in-time backup",
        "Quanto espaço devo separar para uma imagem de recuperação",
    ),
    (
        "How many clients can connect to the gateway at once",
        "Quantos clientes podem se conectar ao gateway ao mesmo tempo",
    ),
]


def generate(*, reserved: bool = False) -> Project:
    name, seed = ("infra", 7411) if reserved else ("commerce", 6211)
    rng = Random(seed)
    families = TEST if reserved else DEV
    prefixes = (
        "Cobalt Flint Glacier Harbor Juniper Kestrel Lagoon Nimbus Quartz Summit"
        if reserved
        else "Amber Birch Cedar Dahlia Elm Fern Grove Hazel Ivy Jasmine"
    ).split()
    suffixes = (
        "Basin Cape Delta Forest Hill Isle Lake Meadow Peak Reef Ridge River Rock Shore Sky Snow Spring Vale Valley Wood"
        if reserved
        else "Apple Bean Berry Cherry Cocoa Corn Fig Grape Lemon Lime Mango Mint Olive Peach Pear Plum Rice Sage Tea Wheat"
    ).split()
    entities = [f"{a} {b}" for a in prefixes for b in suffixes]
    rng.shuffle(entities)
    codes = Random(seed + 1).sample(range(1000, 10000), len(entities))
    subjects = [
        20 * f + j for f in range(10) for j in Random(seed + f).sample(range(20), 10)
    ]
    rows: list[Note] = []
    questions: list[Question] = []
    for i, entity in enumerate(entities):
        key = f"{name[:3].upper()}-{codes[i]}"
        lang = 1 + i % 2
        family = families[i // 20]
        sentence = family[0].format(v=rng.randrange(12, 99))
        rows.append(Note(key, f"{entity} ({key}). {sentence}"))
        mode = (i % 20) // 4
        subject = key if mode == 0 else entity
        prompt = family[lang]
        keys = (key,)
        if mode == 4:
            prompt = (OTHER_PARAPHRASES if reserved else PARAPHRASES)[i // 20][lang - 1]
        if mode == 2:
            alt = families[(i // 20 + 3) % 10]
            rows.append(
                Note(key + "b", f"{entity}. {alt[0].format(v=rng.randrange(10, 91))}")
            )
            prompt += "? " + alt[lang]
            keys += (key + "b",)
        if mode == 3:
            rows.append(
                Note(
                    key + "old",
                    f"{entity} ({key}). {family[0].format(v=101)}",
                    "superseded",
                )
            )
        if reserved:
            prompt = f"{subject} — {prompt}?"
        else:
            prompt = f"{subject}: {prompt}?"
        questions.append(
            Question(
                prompt, keys, ("code", "direct", "multi", "current", "indirect")[mode]
            )
        )
    for i in range(100):
        # Reuse the positive question forms with other, unsupported policies.
        index = subjects[i]
        entity = entities[index]
        family_id = (index // 20 + 1) % 10
        family = families[family_id]
        key = f"restricted-{i}"
        state = ("private", "expired", "absent", "absent")[i // 5 % 4]
        code = f"{name[:3].upper()}-{codes[index]}"
        if state != "absent":
            sentence = family[0].format(v=110 + i)
            rows.append(Note(key, f"{entity} ({code}). {sentence}", state))
        mode = i % 5
        lang = 1 + i % 2
        subject = code if mode == 0 else entity
        prompt = family[lang]
        if mode == 4:
            prompt = (OTHER_PARAPHRASES if reserved else PARAPHRASES)[family_id][
                lang - 1
            ]
        if mode == 2:
            prompt += "? " + families[(family_id + 3) % 10][lang]
        question = f"{subject} — {prompt}?" if reserved else f"{subject}: {prompt}?"
        questions.append(Question(question, (), state))
    # Operational records compete with policy facts but never specify their values.
    actions = (
        [
            "profiled",
            "patched",
            "instrumented",
            "cloned",
            "sampled",
            "archived",
            "disabled",
            "restarted",
            "drained",
            "traced",
        ]
        if reserved
        else [
            "reviewed",
            "exported",
            "imported",
            "checked",
            "indexed",
            "documented",
            "updated",
            "inspected",
            "drafted",
            "approved",
        ]
    )
    topics = (
        [
            "telemetry",
            "builds",
            "traces",
            "logs",
            "failover",
            "shards",
            "containers",
            "deployments",
            "snapshots",
            "gateways",
        ]
        if reserved
        else [
            "audits",
            "invoices",
            "refunds",
            "accounts",
            "catalogs",
            "reconciliation",
            "carts",
            "deliveries",
            "vouchers",
            "stock",
        ]
    )
    work = [(e, a, t) for e in entities for a in actions for t in topics]
    rng.shuffle(work)
    for i, (e, a, t) in enumerate(work[: 10000 - len(rows)]):
        rows.append(
            Note(
                f"log-{i}",
                f"{e} team {a} {t}." if reserved else f"{e}: {a} {t} during review.",
            )
        )
    rng.shuffle(rows)
    rng.shuffle(questions)
    return Project(name, seed, rows, questions)
