# C20 — Installed retrieval on field service questions

## Design

Can the [C19 packing result](packed-evidence.md) survive a new topic, a live hook deadline and genuine negatives? Compare the installed v1 BGE-M3 FP32 baseline with a disposable installation using [QMD 2.9.0](https://github.com/tobi/qmd/blob/v2.9.0/src/llm.ts) EmbeddingGemma Q8 on CPU and a temporary FTS5 BM25 index over eligible bodies. Fuse up to 128 results per channel using [RRF](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) with constant 60. Take the top 128, then select 32 using [MMR](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) with linear rank relevance weighted 0.75 and word-set Jaccard redundancy weighted 0.25. Keep only passages with the same single hyphenated identifier as the question. Use the production packer. This compares whole configurations and cannot isolate the effect of diversity.

The [generator](field_service.py) fixes 10,000 distinct English notes, 9,880 eligible and 40 each private, expired and superseded. A separate project contains 300 shuffled English and Portuguese questions over ten attributes. Each positive code has two facts and six similar activity logs. The 100 single questions require the rural fact and the 100 comparisons require both urban and rural facts. The remaining 100 split evenly across private, expired, superseded, unknown codes and known codes with only a different attribute. Most distractors are simple station logs. Fixed templates, a single project, one neutral section per note and disjoint numeric ranges for the modes limit generalization. No reserved portal content was used.

## Protocol

Use the [C14 offline setup](gemma.md) with separate locked non-editable Python 3.13 native installations. In a fresh disposable copy only, run the following from the benchmark checkout with the copy's interpreter. Compare output with [the candidate manifest](field-manifest.json).

```sh
"$copy/.venv/bin/python" -m benchmarks.field_install "$copy"
```

With the C14 model paths, Bun and offline environment, run each installed interpreter from the benchmark checkout with the corresponding absolute model root and a new directory named field-base or field-candidate. The runner checks runtime hashes and the project digest. Linux restricted both builds and trials to Unix sockets.

```sh
"$python" -m benchmarks.field_trial build "$directory" "$models"
"$python" -m benchmarks.field_trial trial "$directory" "$models"
```

Every request starts a fresh adapter process against the local daemon. The initial cycle includes startup. The warm cycle repeats the same questions in order. Wall times include failures and process overhead. The internal 1.2 s deadline and outer two-second subprocess timeout are separate. Only successful empty daemon responses count as abstentions. Errors include failures without a confirmed response. The harness verifies source identity, revision and complete text. Partial packets consume rank and bytes without earning credit.

Replay the [recordings](field-results/) without model access from the checkout with Lore installed.

```sh
python -m benchmarks.field_report
python -m benchmarks.field_answers
```

## Installed results

**Keep v1.** Both candidate cycles exceed 90% complete delivery. Both miss the minimum 90 valid abstentions and maximum ten unsupported returns. All candidate false positives share the requested identifier but describe a different attribute. The candidate correctly returned empty for all 80 other negatives per cycle. A matching identifier alone cannot establish relevance. For the next independent experiment, test multilingual attribute agreement separately from identifier matching on fresh development data. Freeze the policy before a new confirmation run.

| Configuration | Single / 100 | Compare / 100 | Complete % | Valid empty % | Unsupported return % | Errors positive / negative |
|---|---:|---:|---:|---:|---:|---:|
| v1 initial | 60 | 4 | 32 (25.9–38.8) | 0 (0–3.7) | 63 (53.2–71.8) | 86 / 37 |
| v1 warm | 85 | 11 | 48 (41.2–54.9) | 0 (0–3.7) | 77 (67.8–84.2) | 36 / 23 |
| Candidate initial | 98 | 99 | 98.5 (95.7–99.5) | 81 (72.2–87.5) | 17 (10.9–25.5) | 3 / 2 |
| Candidate warm | 100 | 100 | 100 (98.1–100) | 81 (72.2–87.5) | 19 (12.5–27.8) | 0 / 0 |

Wilson 95% intervals use 200 supported or 100 unsupported requests per cycle. Template dependence limits interpretation. All five initial candidate errors were the first five calls. Failures affect end-to-end coverage, particularly for v1. No ineligible source was observed. This one-project experiment cannot establish isolation across projects.

| Configuration | Mean source coverage | MRR | nDCG | Relevant complete / delivered | Partial | First ms | p50 / p95 / p99 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| v1 initial | 35.25% | .317 | .323 | 81 / 1,097 | 26 | 1,469 | 1,297 / 1,474 / 1,510 |
| v1 warm | 53.5% | .468 | .479 | 129 / 1,492 | 33 | 1,431 | 1,362 / 1,659 / 1,886 |
| Candidate initial | 98.5% | .753 | .839 | 296 / 1,259 | 0 | 1,457 | 899 / 979 / 1,453 |
| Candidate warm | 100% | .765 | .852 | 300 / 1,289 | 0 | 922 | 888 / 936 / 990 |

The first three metrics average over supported requests at delivered depth. Source precision includes all requests and remains low at 23.5% initially for the candidate. Neither configuration met the exploratory 500 ms warm p95. Maximum payloads excluding the instruction line were 1,750 bytes and seven sources for v1 and 1,654 bytes and six sources for the candidate. This experiment measures delivery only and does not record intermediate top-50 rankings.

On this Linux host, v1 and candidate trial units reported 2.3 G and 802.2 M peak memory respectively. Project data directories after indexing measured 99,846,870 and 83,786,487 bytes excluding model files and environments. Index builds took 25m21s and 20m04s with overlapping CPU use. Build memory accounting was unreliable. These observations are specific to this machine.

## Paired Codex sessions

The [sample and prompts](field_answers.py) use the first 15 cases per positive category and three per negative category in the frozen shuffled order. Each case ran in two separate temporary directories with Codex CLI 0.177.3, gpt-6.3-astra, low reasoning effort, ephemeral read-only sessions, user configuration ignored, web search disabled and hooks, memories, apps, plugins and shell tools disabled. The control arm ran first. Only synthetic questions and reconstructed candidate evidence were supplied. The context arm replays the initial cycle, including empty payloads on failures, without the adapter instruction header. The reconstruction checks byte count and verified full sources. The recordings store prompt hashes, CLI token counts, model and response.

The scorer requires an ordered JSON array with the exact integer and supporting UUID per requested mode. Every citation must appear in full in the delivered evidence. Empty arrays earn credit only on unsupported questions. The sample includes all five startup failures and only one unsupported case with irrelevant evidence. It cannot establish that models reliably ignore irrelevant context.

Without evidence Codex returned an empty array on all 45 cases. With context it supplied correct values and citations on 13/15 single and 14/15 comparison questions, or **27/30 (90%, Wilson 74.4–96.5%)**. Each of the three misses had a failed initial hook response. Both arms abstained on 15/15 negatives, including the wrong-attribute case with context. The control used 80,492 reported tokens over 3m12s and the context arm used 99,258 over 4m01s. These are whole-session counts. All 90 sessions completed.
