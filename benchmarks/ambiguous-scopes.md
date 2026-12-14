# C15 — When a missing version matters

Keep v1. This experiment measures evidence available to the selector and the sources it chooses. It does not measure answer wording, hook delivery, production packing or the ability to ask a clarifying question.

## Protocol

A missing release can be harmless for a routing rule shared by every release and critical for the cause of an error. [AmbigQA](https://aclanthology.org/2020.emnlp-main.466/) motivates tracking multiple interpretations. For Lore we chose a conservative policy for questions asking for a single cause. Select nothing when matching interpretations disagree. Return both sources for explicit comparisons. For a partially supported request, keep the supported evidence alone.

Before running models an independent reviewer checked the [fixture](scope_tasks.py) and both prompts. We added 80 synthetic passages to the 9,920 shared delivery notes from [C13](quality.md). Each adjacent pair of unrelated products shares a code. Each product has two active releases with different causes and retry intervals. The retry time in seconds matches the other release number. A third rule covers ownership across releases. All 128 prompts are distinct, but they reuse 16 question templates across eight pairs of products. Product and language are linked within each group. This limits conclusions about generalization and language differences.

The 64 full requests consist of explicit causes, causes identified by subsystem, version-independent ownership and version comparisons in equal numbers. They require 80 passages. Another 16 questions ask about a known cause and an undocumented resolution SLA. The 48 unsupported questions split evenly between missing versions, missing products and nonexistent products.

## Candidate coverage

Both prompts used the same 32 passages from [reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) with constant 60. The inputs were the first 32 from SQLite BM25 and QMD EmbeddingGemma as in [C14](version-evidence.md). Content hashes resolve lexical and fusion ties. Dense ties retain snapshot order followed by the new notes in hash order. Each table entry gives fully covered questions out of 64 and ambiguous questions exposing both conflicting causes out of 32. All lists included the known source for each partial request.

| Candidate policy | First 5 | First 10 | First 32 |
|---|---:|---:|---:|
| BM25 | 48 / 16 | 48 / 32 | 48 / 32 |
| EmbeddingGemma | 64 / 22 | 64 / 27 | 64 / 31 |
| Fusion | 48 / 28 | 48 / 30 | 64 / 32 |
| Fusion plus C14 numeric overlap | 48 / 28 | 48 / 30 | 64 / 32 |

For example, the Alba comparison asks about 2.4 and 2.14. Both retry notes contain both numbers. BM25 missed both causes at depth 32, and fusion placed them at 23 and 21. Numerical overlap alone cannot distinguish the roles of these numbers.

We explored smaller fusion constants after seeing the rankings. At depth ten, constants 1, 5 and 10 covered 64, 59 and 50 full requests respectively and exposed 31, 30 and 30 conflicts. All three covered 18/20 on the spent C14 stress set at ten, compared with 16/20 for 60. None improved full coverage at 32. The selector used the original constant throughout.

## Source selection

The baseline uses the C14 instruction. The additional instruction explicitly distinguishes conflicting scopes, comparisons, measurements and shared rules. No labels or real memories enter either prompt. Complete means that all required sources were present, even with extras. Exact requires equality of source sets. Precision counts every selected passage. An empty selection counts as abstention only on unsupported requests.

Both policies selected exactly the expected evidence on 128/128 requests. Each covered 64/64 complete requests, selected only the known part on 16/16 partial requests and abstained on 48/48 unsupported requests. Source precision was 96/96 for both. The added instruction provided no observed gain. Retain the shorter baseline for future experiments. The template reuse and deliberately explicit evidence make this a controlled test, insufficient to establish a general success rate above 90%. Next, vary the wording and hide competing facts beyond the shortlist to measure when a plausible single match is unsafe.

## Reproduction and cost

Run `uv run --locked --no-editable python -m benchmarks.scope_report` to replay the [artifacts](scope-results/). This rebuilds lexical rankings, checks dense membership, recomputes fusion and checks prompt hashes, models, token counts and selected indices. It does not regenerate embeddings or contact Codex. To regenerate dense candidates with the exact C13 inline snapshot in the isolated [C14 setup](version-evidence.md), run `python -m benchmarks.scope_search "$work/delivery" "$models" > dense.json`. We repeated this step and regenerated both C14 rankings after sharing the ranking code. All three files matched byte for byte.

The optional external runs used the synthetic output of `scope_search.pools` with `version_tasks.prompt` and `scope_tasks.prompt` respectively. Both used Codex CLI 0.177.3 with gpt-6.3-astra, low reasoning effort, one fresh ephemeral read-only session per request, an empty working directory, ignored user configuration and disabled web search, hooks, memories, apps, plugins and shell tools. The two runs overlapped. Server storage and RAM are unknown. Existing embedding weights occupy 333,590,944 bytes and the snapshot vectors 30,720,000 bytes.

The baseline used 318,880 reported tokens over 610.27 seconds with peak client RSS of 151,592 KiB. The additional instruction used 325,637 tokens over 597.52 seconds with 152,440 KiB peak client RSS. The difference was 6,757 tokens. Batch elapsed time includes process startup and overlaps other jobs.
