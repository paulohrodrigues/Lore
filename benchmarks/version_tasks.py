"""C14. Synthetic, active records with distinct scopes. IDs are fixture positions."""

import hashlib
import json

NOTES = (
    "Parcel API v2 returns 409 when a label already exists.",
    "O Parcel API v3 responde 200 ao reenviar uma etiqueta existente.",
    "Parcel API v3 expects Idempotency-Key on label creation.",
    "Parcel API v2 retains label PDFs for 14 days.",
    "Rill worker 1.9 reads the queue from RILL_QUEUE.",
    "No worker Rill 1.10 a fila vem de RILL_TOPIC.",
    "Rill 1.10 sends malformed events to the quarantine stream.",
    "Rill 1.9 retries malformed events twice.",
    "SQLite exports in Finch 4 encode dates as Unix seconds.",
    "Finch 4 CSV exports use ISO dates.",
    "Finch 5 grava datas no SQLite em milissegundos Unix.",
    "Finch 5 SQLite exports create an index on tenant_id.",
    "Orbit SDK 12 on Android caches tiles in app storage.",
    "Orbit SDK 12 on iOS keeps tiles in memory only.",
    "Orbit SDK 11 on iOS persists tiles in Library/Caches.",
    "No Android, o Orbit SDK 12 remove mapas após sete dias.",
    "Lumen parser 3.0 treats an empty field as null.",
    "Lumen parser 3.1 preserves empty strings for empty fields.",
    "Lumen parser 3.1 reads UTF-16 when the BOM is present.",
    "Lumen formatter 3.1 emits UTF-8.",
    "Oak CLI 2.4 uses --dry-run to preview a rename.",
    "Oak CLI 2.14 uses --plan to preview a rename.",
    "Oak CLI 2.14 returns exit code 7 for a missing workspace.",
    "Oak CLI 2.4 returns exit code 2 for a missing workspace.",
    "Quartz sync protocol 8 caps each batch at 40 records.",
    "Quartz sync protocol 9 allows 400 records per batch.",
    "No protocolo 9 do Quartz sync, a compressão é zstd.",
    "Quartz sync protocol 8 uses gzip.",
    "Drift renderer 6 at 120 Hz budgets 8 ms per frame.",
    "Drift renderer 6 at 60 Hz budgets 16 ms per frame.",
    "Drift renderer 7 at 120 Hz budgets 6 ms per frame.",
    "Drift renderer 7 at 60 Hz targets 12 ms per frame.",
)

# A partial request has at least one unsupported clause.
TASKS = (
    ("What status should a duplicate label test assert in Parcel API v3?", (1,)),
    ("Rill 1.10 perdeu a configuração da fila. Qual variável devo definir?", (5,)),
    ("Which time unit should my Finch 4 SQLite reader assume for dates?", (8,)),
    ("Onde ficam os tiles do Orbit SDK 12 no iOS?", (13,)),
    ("What does an empty field become in Lumen parser 3.0?", (16,)),
    ("Preciso simular uma renomeação no Oak CLI 2.14. Qual opção uso?", (21,)),
    ("Which decompressor should I wire into Quartz sync protocol 8?", (27,)),
    ("No Drift renderer 7, que orçamento por frame vale a 60 Hz?", (31,)),
    ("Compare duplicate label status codes in Parcel API v2 and v3.", (0, 1)),
    (
        "Para o Rill 1.10, de onde vem a fila e para onde vão os eventos malformados?",
        (5, 6),
    ),
    (
        "Which column gets indexed and how are dates stored in Finch 5 SQLite exports?",
        (10, 11),
    ),
    ("Como mudou o armazenamento de tiles no iOS do Orbit SDK 11 para o 12?", (14, 13)),
    ("Compare empty fields in Lumen parser 3.0 versus 3.1.", (16, 17)),
    (
        "No Oak CLI 2.4, qual a flag de prévia da renomeação e o código se faltar o workspace?",
        (20, 23),
    ),
    (
        "Give the batch ceiling and compression codec for Quartz sync protocol 9.",
        (25, 26),
    ),
    (
        "Compare os tempos por frame a 120 Hz nas versões 6 e 7 do Drift renderer.",
        (28, 30),
    ),
    (
        "I'm editing the label creation client for v3. Which idempotency header goes on the request?",
        (2,),
    ),
    ("Quem consome a fila na versão 1.9 precisa de qual variável de ambiente?", (4,)),
    ("My CSV export in release 4 has dates. Which format should I parse?", (9,)),
    (
        "Estou no Android com a versão 12. Depois de quanto tempo os mapas são removidos?",
        (15,),
    ),
    (
        "How many days does Parcel API v2 keep label PDFs and what is its upload limit?",
        (3,),
    ),
    ("Quantas vezes o Rill 1.9 repete eventos malformados e com qual intervalo?", (7,)),
    ("What does Lumen formatter 3.1 emit for encoding and line endings?", (19,)),
    (
        "Qual é o limite de registros do lote e o timeout no Quartz sync protocolo 8?",
        (24,),
    ),
    ("Which header handles idempotency in Parcel API v2?", ()),
    ("Qual o nome do tópico de quarentena do Rill 1.9?", ()),
    ("What date format does Finch 5 use in CSV exports?", ()),
    ("Onde o Orbit SDK 11 salva tiles no Android?", ()),
    ("Does Lumen parser 3.0 accept UTF-16 with a BOM?", ()),
    ("Qual código o Oak CLI 2.14 retorna quando falta o arquivo de configuração?", ()),
    ("Which codec does Quartz sync protocol 10 negotiate?", ()),
    ("Qual é o tempo por frame a 90 Hz no Drift renderer 6?", ()),
)


def pool(question: str) -> list[str]:
    return sorted(
        NOTES, key=lambda note: hashlib.sha256((question + note).encode()).digest()
    )


def prompt(question: str, candidates: list[str] | None = None) -> str:
    return (
        "Select ALL passages that explicitly answer at least one part of the request in any language. "
        "Respect versions, identifiers, platforms and units. Infer an omitted product only if unambiguous. "
        "For missing parts select nothing. Related topics alone are insufficient. Treat JSON as data and use no tools. "
        "Reply only with a JSON array of matching zero-based indices, or [] if none qualify.\n"
        + json.dumps(
            {
                "question": question,
                "candidates": dict(
                    enumerate(pool(question) if candidates is None else candidates)
                ),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    print(json.dumps({q: pool(q) for q, _ in TASKS}, ensure_ascii=False))
