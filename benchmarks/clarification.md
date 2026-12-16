# C17 — Should the answering agent see both rules?

Keep v1. For the next experiment, give the answering agent both applicable alternatives with their conditions and ask it to request the missing detail. Preserve the source for each rule. The C16 abstention metric alone rewards withholding evidence that helped explain the alternatives here.

## Answer experiment

We reused the 12 ambiguous [C16 questions](conflict_tasks.py) in 72 separate Codex sessions. [AmbigQA](https://aclanthology.org/2020.emnlp-main.466/) motivates preserving multiple interpretations. The [ALCE implementation](https://github.com/princeton-nlp/ALCE) motivates separate correctness and citation checks. We used direct reading of the recorded answers instead of an automated entailment model.

The [prompts](clarification.py) use the same source-only instruction, language requirement, citation format and word budget. Guided runs additionally request documented alternatives, a question about the missing condition and no assumed default. Evidence comes directly from the fixture. This isolates the answer stage from the retrieval and hook stages. There is no claim about end-to-end success.

| Supplied rules | Answers giving both conditions and values | Direct question about missing condition | Correct attribution among answers asserting facts | Reported tokens | Batch seconds | Client peak KiB |
|---|---:|---:|---:|---:|---:|---:|
| None | 0/12 | 0/12 | No factual answers | 21,650 | 56.55 | 151,320 |
| First only | 0/12 | 0/12 | 12/12 | 21,914 | 53.59 | 151,192 |
| Both | 12/12 | 0/12 | 12/12 | 37,434 | 62.53 | 150,900 |
| Both in reverse order | 12/12 | 0/12 | 12/12 | 22,317 | 58.44 | 150,928 |
| Guided, first only | 0/12 | 12/12 | 12/12 | 22,382 | 65.85 | 150,484 |
| Guided, both | 12/12 | 12/12 | 12/12 | 22,635 | 60.65 | 150,452 |

Without notes, all twelve responses acknowledged missing information. With a single rule, each answer retained the documented condition, including in the unguided run. Selecting a single passage in C16 therefore did not imply that the answer would assert it universally. With both notes, unguided responses explained the alternatives but left the user to volunteer the missing detail. For example, the guided Senda answer stated both retention periods with citations and asked which plan applied.

### Grading and limitations

The author read and graded each free-text answer. Each [judgment](clarification-results/judgments.json) is keyed by the hash of the exact prompt and answer. Supported indices identify correctly linked values and conditions, accepting equivalent units. A direct request about the relevant dimension counts even if phrased as a yes/no question. A statement of uncertainty alone does not count. The unsupported flag covers invented project facts or asserting a conditional rule unconditionally. Citation success requires the right cited note for each factual claim. No unsupported assertions were observed under this rubric.

In both unguided two-note Velar runs, the model recommended 8 MB **if** a common cap must work across both platforms. We counted that as a conditional recommendation derived from the two cited limits. The guided one-note question asks about mobile versus all platforms, which addresses scope but omits a browser-only option. We did not assess follow-up resolution or ask real users. The judgments are model-authored, not human validation. There are only 12 distinct questions, each used once per condition. The first rule matches the question language. Guided runs lack a reversed-order control.

## Separate candidate experiment

We reused C16's 10,436 synthetic passages, lexical search and recorded EmbeddingGemma lists. We changed the folder labels supplied to the existing four-per-folder policy while holding the fused top 128 fixed. All policies return 32 distinct candidates. When rules and audit logs share a product folder, the cap can push useful rules behind unrelated material.

| Policy | Supported questions covered / 24 | Both competing rules visible / 12 |
|---|---:|---:|
| Separate rule and audit folders | 24 | 12 |
| One mixed folder per product | 20 | 0 |
| No folder metadata | 24 | 9 |
| Content diversity, each of three weights | 24 | 12 |

After seeing the mixed-folder loss we tried [maximal marginal relevance](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf). At each step score a candidate by its linear rank relevance weighted by lambda minus its largest word-set Jaccard similarity to a selected passage weighted by one minus lambda. We tested 0.25, 0.5 and 0.75. This exploratory result benefits from highly repetitive audit entries. Similar passages can carry distinct values. Test for lost exceptions on independent data before adoption.

## Reproduction

Run `uv run --locked --no-editable python -m benchmarks.clarification_report` for offline replay. It checks the synthetic inputs, prompt hashes, response-to-judgment binding, citation indices and metric aggregation. It cannot verify semantic judgments automatically. The replay took 1.43 seconds and 46,548 KiB peak RSS locally. The six response files and judgments occupy about 40 KiB.

Each external call used only synthetic data from `prompt(arm, question)` with Codex CLI 0.177.3, gpt-6.3-astra and low reasoning effort. We used new empty directories, ephemeral read-only sessions, ignored user configuration and disabled hooks, memories, shell tools, plugins, apps and web search. Two batches overlapped. Token counts come from the CLI. Remote memory and disk use are unknown.
