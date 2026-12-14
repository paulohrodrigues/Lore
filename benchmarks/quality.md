# Quality of selected evidence on software delivery questions

**Decision.** Retain v1. The previous inline strategy missed the negative-return goal. The exploratory subject filter worked on the regularly phrased project but lost nearly half the answers on paraphrases. Codex recovered the missing evidence from wider lists on the paired stress test. That result needs confirmation on fresh questions before considering a user-facing policy.

## Retrieval without the deadline

| Delivery project | Complete / 200 | Any context on negatives / 100 | Required sources recovered | Precision over all items |
|---|---:|---:|---:|---:|
| C12 inline | 188 (94%) | 39 | 228/240 (95%) | 228/683 (33.4%) |
| Subject filter | 200 (100%) | 0 | 240/240 (100%) | 240/240 (100%) |

The inline strategy missed four questions with codes, four with multiple clauses, two with inline names and two multiline questions. It also returned extra sources on 40 positive questions. Its 683 passages include 31 partial ones. Of the 39 negative returns, 19 involved ambiguous names, ten missing names, six expired-only facts and four private-only facts. The passages returned were authorized but unhelpful. The new policy declined all of these requests.

A local native binding check stalled before the first untimed inline response. Interrupting that check selected a different CPU backend. We stopped that attempt after four rows, discarded it and repeated the entire run with the original backend. The table uses all 300 rows from the complete run. The two untimed jobs overlapped and provide no latency comparison.

## Hook delivery

| Policy | Complete / 200 | Descriptive 95% Wilson | Negative returns / 100 | Valid abstentions / 100 | Errors / 300 | p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| Inline initial | 114 | 50.1–63.7% | 21 | 34 | 122 | 1,179 |
| Subject filter initial | 198 | 96.4–99.7% | 0 | 99 | 3 | 1,002 |
| Inline warm | 187 | 89.2–96.2% | 39 | 61 | 1 | 1,227 |
| Subject filter warm | 200 | 98.1–100% | 0 | 100 | 0 | 1,023 |

Every successful call delivered the same complete source keys as its untimed counterpart. Initial errors were consecutive at startup, including 77 positives for inline and two for the new filter. An error on a negative earns no abstention credit. The subject filter had no unauthorized deliveries. An isolated smoke test also checked revocation, reauthorization and removal. Repeated clauses and shared templates violate independence, so intervals describe this fixture only.

On this Linux CPU run, snapshot plus vector cache occupied approximately 75.8 MiB for inline and 36.2 MiB for the filter. The repeated masked patterns explain most of this saving. Sampling daemon and worker resident memory at five-second intervals observed about 1,032 and 1,061 MiB respectively. Sampling started partway through inline startup, can miss peaks and may double count shared pages. The 500 ms warm p95 target remains open. No latency optimization was attempted.

**Next quality check.** Use a new independently worded set of coding tasks with many distinct clauses, partially supported multi-part requests, competing active versions, implicit subjects and technical identifiers where numbers change the meaning. Compare the wide verification strategy against a local baseline on the same candidate pool. Preserve source-level precision and the count of fully answered requests. Do not promote either experimental policy using the spent delivery or mixed data.

## Frozen protocol

The [C12 inline parser](gemma.md) is the confirmation candidate. Its code, model, scope, rank cutoff and query format are unchanged. The second policy is exploratory. Both use the same synthetic texts and 300 questions, with independent installations and indexes. Freeze the implementation hashes and labels before querying either delivery installation. Leave production v1 unchanged.

**Measure quality without a deadline first.** The installed recall function still checks the original source, enforces shared visibility, and uses the same ten-item and 1,750-byte limits. Require all the requested evidence in full. Count every returned passage, including partial passages, in the precision denominator. Count only relevant complete passages in its numerator. Compute source recall against 240 required passages. The 200 answerable questions each have one vote for completeness. Any passage on one of the 100 unsupported prompts counts as a negative return. Preserve the existing quality goals of 181 or more complete positives, at most ten negative returns and no unauthorized evidence.

Separately, [run the actual Codex hook](hook_trial.py) once with a stopped daemon and again warm for each installation. Retain the real 1.2 s internal deadline. Errors get no credit for either retrieval or abstention. The initial cycle determines hook acceptance under the [existing gates](../docs/retrieval-90.md). Report latency only to explain operational losses. Neither stage measures the quality of a generated answer.

## Sources and hypotheses

- [Entity-centric retrieval](https://aclanthology.org/D19-5816/) and [phrase matching against a terminology list](https://spacy.io/usage/rule-based-matching) motivate identifying an unambiguous subject before selecting facts. The experimental catalog uses only current authorized names and codes found in the passages. It ignores capitalization in the question. Zero or multiple recognized mentions cause abstention. This is a narrow English title-case and code recognizer. Ambiguous single words and missing names are deliberately unsupported.
- [QMD's query and document formatting](https://github.com/tobi/qmd/blob/v2.9.0/src/llm.ts) and the [C11 ranking comparison](peers.md) suggested retaining the EmbeddingGemma encoder. Here we mask names, identifiers and numbers **only for document embeddings**. Similar facts about other subjects can then share a ranking score without occupying separate candidate slots. For each clause, take the highest-scoring text pattern that occurs for the requested subject within a cosine gap of 0.05 of the best eligible pattern overall. Keep distinct source IDs when values differ. Reopen the exact original Markdown, verify its revision and return its unmodified passage. This combination is our experiment. It is not a feature of QMD.
- Masking can erase meaningful distinctions such as API versions. An absolute score floor is absent. A single weakly related pattern can win when no passage answers the question. The policy can also abstain on useful open-ended questions. Only the controlled benchmark supports this trade-off.

## Data and calibration

The [delivery generator](delivery.py) creates 10,000 distinct notes, including 20 private, 20 expired and 40 superseded. The 200 positive questions comprise 40 each with inline names, bracketed codes, lowercase subjects, multiline requests and two required facts. The 100 negatives are balanced across private-only, expired-only, unknown, missing and ambiguous subjects with ten English and ten Portuguese prompts per category. A common first name is insufficient to identify one of several services. The same templates and subjects recur, limiting statistical interpretation.

The old commerce and travel sets are development data. The [offline comparison](quality.py) tried raw and QMD-formatted clauses with maximum gaps 0, 0.01, 0.025, 0.05 and 0.1. Both formats delivered all 240 required passages and no extras on both sets through 0.05. At 0.1 both returned four unsupported results on commerce. Keep the original QMD format and the widest tested gap without development failures. This calibration is optimistic. Commerce had just 110 distinct patterns and travel 90.

The [paired stress test](quality_stress.py) preserves the delivery questions, logical fact keys and required values, regenerates project-specific UUIDs, rewrites the 240 authorized facts in English or Portuguese and swaps 240 generic logs for numeric, topically related distractors. It is a sensitivity analysis on the same questions. Score the two query formats at the frozen gap without using the result for selection. This is an offline replay on authorized documents only. The actual hook and eligibility tests run on the original delivery project.

## Paired stress results and exploratory verification

The regular project had only 90 distinct masked texts. The mixed version had 110. A correct subject is insufficient when a policy competes with an event about the same topic. The original gap transferred poorly. The following interventions after the first two rows were selected **after seeing these failures**. They are offline diagnostics on the same 300 questions. No Codex calls are installed in the retrieval path.

| Method on mixed wording | Complete / 200 | Negative returns / 100 | Relevant / delivered | Required recovered / 240 |
|---|---:|---:|---:|---:|
| Formatted, gap 0.05 | 110 | 6 | 147/154 | 147 |
| Raw, gap 0.05 | 117 | 6 | 154/161 | 154 |
| Qwen3, score ≥ 0 | 189 | 39 | 229/283 | 229 |
| Qwen3, score ≥ 0.1 | 174 | 23 | 214/240 | 214 |
| Qwen3, score ≥ 0.5 | 174 | 11 | 214/226 | 214 |
| Qwen3, score ≥ 0.9 | 166 | 7 | 206/213 | 206 |
| Codex, top ten per list | 189 | 0 | 229/229 | 229 |
| Codex, top thirty per list | 200 | 0 | 240/240 | 240 |

For each distinct clause take the union of the raw and formatted vector top ten, sorted alphabetically. This yields 10–13 patterns per clause and 223 pairs across 20 clauses. Inspired by [passage reranking](https://arxiv.org/abs/1901.04085), use [Qwen3 Reranker 0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) through QMD, then take the highest-ranked pattern available for the specified subject above the chosen cutoff. A reranker score is not a calibrated probability.

As a separate comparison, [ask Codex](quality_judge.py) which patterns explicitly answer the question. It sees the synthetic clause and masked alternatives without answer labels, entity names or concrete policy values. Keep all accepted patterns that have eligible sources for the requested subject, then pack the actual sources. No partial passage occurred. Ineligible evidence is removed before matching. The shortlists had a ceiling of 189 complete answers, even with perfect selection. Widening both lists to 30 after this diagnosis yielded 32–37 alternatives per clause, 670 pairs and a ceiling of 200.

These are 40 real ephemeral Codex sessions with model `gpt-6.3-astra`, 20 per width. The CLI reported 47,492 and 46,121 tokens respectively. These totals cover the classification sessions, not user answers. The system reused decisions for identical synthetic clauses. Token counts are not per-request estimates for live traffic. The wider test had a different candidate pool from Qwen3. It cannot isolate the classifier's contribution. Repeated templates make an apparently perfect score possible with only 20 decisions. Do not enable remote processing of real project data based on this experiment.

## Reproduction

Use the Linux environment, local weights, SDK and network isolation from [C12](gemma.md#reproduction), with no access to user projects. Start with two new disposable installations at runtime commit `2d2cad8`. From the benchmark checkout apply the original inline installer to one and the subject installer to the other. Only the isolated environments change.

```sh
python -m benchmarks.gemma_install "$original" --inline
python -m benchmarks.subject_install "$experiment"
a="$original/.venv/bin/python"
b="$experiment/.venv/bin/python"
for phase in build untimed trial; do
  "$a" -m benchmarks.quality_trial "$phase" "$work/delivery" "$models"
  "$b" -m benchmarks.quality_trial "$phase" "$work/subject-delivery" "$models"
done
for project in commerce travel mixed; do
  "$a" -m benchmarks.quality "$project" "$models" "$work/$project.json"
done
```

For synthetic reranking, `benchmarks.quality.compare(generate_mixed(), root, [0.05], path, width)` writes the union of both lists to a new path at width 10 or 30. Use `bun benchmarks/quality_rerank.mjs "$weights" "$shortlist" "$output"` on the narrower list with the Qwen3 file from [C11](peers.md#reproduction). The optional external classification used Codex CLI 0.177.3, a fresh empty working directory per prompt, ephemeral read-only sessions, ignored user configuration, low reasoning effort and disabled web search, hooks, memories, apps, plugins and shell. Send only the synthetic output of `quality_judge.prompt`. The [recorded results](quality-results/) permit offline replay including prompt hashes, model responses and token counts. Source keys refer to the corresponding synthetic generator and revisions were checked at retrieval time.

```sh
.venv/bin/python -m benchmarks.quality_report benchmarks/quality-results
.venv/bin/python -m benchmarks.quality_rerank benchmarks/quality-results
```
