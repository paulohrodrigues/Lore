# C16 — Conflicting rules outside the shortlist

Keep v1. The experiment measures which sources an agent sees and selects. It does not show whether an agent would answer incorrectly, ask for clarification or use all supplied evidence. No product hook or final answer was evaluated.

## Design

The [fixture](conflict_tasks.py) combines 9,920 eligible C13 passages with 12 synthetic products. Each has two conflicting rules, one shared rule and 40 near-duplicate audit entries, for a total of 10,436 passages. An independent reviewer checked the labels before inference. The 36 independently phrased requests span English and Portuguese. Twelve ask for one value without specifying a relevant condition. Twelve specify the profile described in the alternate passage. Twelve ask for a shared rule. All positive requests need exactly one source.

Following [AmbigQA](https://aclanthology.org/2020.emnlp-main.466/), we track competing interpretations. For this test, a request for a single value with missing scope should result in abstention. We also report when both rules are selected because they could help an agent explain the alternatives.

We tested whether adding siblings from the same folder would surface missing rules. [Elasticsearch field collapsing and group expansion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results) motivated the grouping experiments. Only eligible synthetic passages were grouped. The simulated metadata puts the three rules together in one folder per product and all audit entries in another. The C13 background has no folder metadata. This favorable organization and the repeated audit wording limit transfer to real projects.

## What reached the selector

Each method returns 32 distinct candidates. BM25 and EmbeddingGemma use the [C15 fusion setup](ambiguous-scopes.md). The table counts supported requests with the required source and ambiguous requests with zero, one or both competing rules.

| Search | Supported / 24 | Neither | One | Both |
|---|---:|---:|---:|---:|
| Fusion of two top 32 lists | 24 | 2 | 1 | 9 |
| Insert up to four siblings per hit | 24 | 2 | 0 | 10 |
| Fusion of two top 128 lists, keep first 32 | 24 | 2 | 1 | 9 |
| Same wider fusion with folder diversity | 24 | 0 | 0 | 12 |

Expansion uses hash order and stops at 32. It recovered the second Velar rule. Cadence and Sable lacked a suitable seed. After observing those gaps we tried keeping up to four entries per folder within the fused top 128, filling any remaining slots with deferred hits. Entries without metadata count as distinct groups. Increasing depth alone left both gaps. The diversity result is exploratory.

## Codex selection

The baseline is the shorter C14 instruction. The new instruction requires abstention when a requested value depends on an unspecified condition, including when only one restricted example is visible. It allows universal rules. Both instructions were specified before inference on the expanded lists. The combined run on diverse lists followed inspection of early results.

| Search and instruction | Exact positives / 24 | Abstained / 12 | Both rules selected / 12 | Required / selected sources |
|---|---:|---:|---:|---:|
| Original fusion, baseline | 24 | 3 | 9 | 24 / 42 |
| Expanded, baseline | 24 | 3 | 9 | 24 / 42 |
| Expanded, scoped | 24 | 12 | 0 | 24 / 24 |
| Diverse, baseline | 24 | 1 | 11 | 24 / 46 |
| Diverse, scoped | 24 | 12 | 0 | 24 / 24 |

None of these runs selected just one side of an ambiguous question. The scoped instruction improved abstention under our chosen metric. The expanded and diverse versions tied on source selection despite unequal conflict visibility. These twelve products are too few to claim general performance above 90%.

## Controlled omission

We only observed one natural case with a single visible side. For a separate post-hoc diagnostic, we used labels to place the first rule at position one for each ambiguous question. We retained 30 other candidates from the original list, excluding both conflicting rules. The paired run replaced only position two with the competing rule. These 31-item lists are diagnostic inputs and cannot estimate natural omission rates. Independent Codex sessions introduce additional variation.

With one rule visible, the baseline selected that rule on 10/12 and abstained on two. With both visible it selected both on 11/12 and abstained on one. The scoped instruction on the identical one-rule lists abstained on 12/12. The one-sided failure occurred under forced omission. It did not occur in the unmodified baseline in this run.

Next compare final answers from an agent given both conflicting sources with answers from an agent given no sources. Score whether the agent asks for the missing condition, describes alternatives with correct attribution or silently chooses one. Also test mixed folders and absent grouping metadata.

## Replay and cost

Run `uv run --locked --no-editable python -m benchmarks.conflict_report` for offline replay of the [recordings](conflict-results/). It recomputes lexical search and fusion, checks dense list membership and uniqueness, reconstructs prompts, verifies their hashes and validates response indices. In the isolated [C14 model environment](version-evidence.md), `python -m benchmarks.conflict_search "$work/delivery" "$models" > dense.json` regenerates the dense lists. The first 32 entries matched the initial narrow run for all requests. Existing embedding weights and snapshot vectors occupy 333,590,944 and 30,720,000 bytes respectively.

The external experiment used 216 separate Codex CLI 0.177.3 sessions with gpt-6.3-astra, low reasoning effort and the [C15 isolation settings](ambiguous-scopes.md). Only synthetic requests and passages were supplied. The batch times below overlap. Peak RSS covers local client processes. Server memory and storage are unknown.

| Recording | Sessions | Reported tokens | Seconds | Peak client KiB |
|---|---:|---:|---:|---:|
| baseline | 36 | 98,560 | 324.78 | 152,372 |
| expanded | 36 | 93,930 | 390.21 | 150,536 |
| scoped | 36 | 92,023 | 316.99 | 151,384 |
| diverse | 36 | 90,114 | 371.46 | 152,204 |
| combined | 36 | 90,930 | 264.51 | 151,772 |
| single | 12 | 30,157 | 125.40 | 150,092 |
| both | 12 | 33,421 | 179.85 | 150,572 |
| guarded | 12 | 30,034 | 79.96 | 150,776 |
