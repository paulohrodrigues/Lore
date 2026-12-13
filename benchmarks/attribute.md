# R04 — Can the hook deliver evidence about the requested attribute?

**Experimental policy.** The default CLI, daemon and hook still use v1. The trial uses a disposable installation built from the same sources with one import switched in the daemon. The experiment addresses a specific problem from [R03](windows.md). A candidate can mention the right project entity and still fail to answer a question about it.

## Hypothesis

Combine [entity-centric retrieval](https://aclanthology.org/D19-5816/) and the [earlier question splitting experiment](cobertura.md). For a question with an explicit subject followed by a colon or em dash, split up to three question clauses and embed each attribute separately in a single batch. Look for the named subject in high-ranking passages about that attribute. This adapts existing ideas to a narrow query form. It does not perform entity linking or infer arbitrary question structure.

The recognizer accepts an uppercase code with a numeric suffix or two to four title-cased ASCII words. For each clause, inspect the first 100 eligible passages, require cosine at least 0.40 and a gap of at most 0.115 from the strongest eligible match, and select the first exact subject match. Return at most one passage per source ID. A note covering two clauses in different sections can lose evidence. Aliases and names outside this grammar need separate evaluation. Queries outside the grammar use v1 unchanged.

All 300 development prompts use the recognized form by design. This is a structured synthetic benchmark. It cannot establish coverage for ordinary conversations. No prompt content or reference answer is embedded in the policy.

## Development calibration

A separate offline diagnostic used development vectors and scored individual clauses without the hook deadline. We varied rank, gap and minimum score using known labels. The gap is a development choice. The threshold was not preregistered.

| Attribute selection | Complete positives / 200 | Negatives with results / 100 |
|---|---:|---:|
| First 30 | 175 | 4 |
| First 50 | 180 | 10 |
| First 100 | 190 | 26 |
| First 100, gap ≤ 0.10, minimum 0.40 | 182 | 6 |
| First 100, gap ≤ 0.115, minimum 0.40 | 190 | 6 |
| First 100, gap ≤ 0.115, minimum 0.52 | 173 | 5 |

This table measures the pool of up to four matching passages per clause. It rounds scores and gaps to four decimal places before thresholding. The actual policy selects only the first matching passage per clause. With that restriction the rows for rank 100 alone, gap 0.10 and gap 0.115 with a 0.40 floor yield 189/26, 181/6 and 189/6 complete positives and negative returns respectively. In zero-based case 69 the first match is log-7639 at rank 44, ahead of COM-1554 at rank 58. The hook uses full precision and the production byte budget. A focused regression showed that a gap alone could accept unrelated notes when every cosine was zero. The minimum score addresses that case. Development pilots with an incompatible packer row shape and then a missing score floor were stopped before the final run.

## Retrieval cost and safety

The warm path checks content fingerprints before and after retrieval under the project lock. It uses the matching immutable snapshot to filter by validity and visibility, then reads the selected Markdown again to verify its project, ID, visibility, dates, revision and passage. A changed source aborts delivery. On a snapshot miss, v1 handles rebuilding and recovery. The aim is to avoid parsing all Markdown on cold start while preserving revocation and source checks. Query embeddings use the same verified CPU model. No external reordering model or larger budget is required. The full index and all file hashes still incur linear work.

## Reproduction

Use a disposable checkout with the committed trial module and the [development protocol](hook-trial.md). On Linux, run from that checkout only.

```bash
cp benchmarks/attribute.py src/lore/attribute.py
sed -i 's/^from lore.recall import recall$/from lore.attribute import recall/' src/lore/daemon.py
uv sync --locked --group native --no-editable --reinstall-package lore
.venv/bin/python -I -c 'from lore.daemon import recall; assert recall.__module__ == "lore.attribute"'
systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
  -p RestrictAddressFamilies=AF_UNIX "$PWD/.venv/bin/python" \
  -m benchmarks.hook_trial "$MODELS" "$PWD/candidate.jsonl"
```

The recorded trial reused the development project and its verified v1 snapshot with the daemon stopped. It ran in a separate virtual environment with the same installed hook, per-project grant, 1.2 s internal deadline and 1,750-byte evidence budget. Use the original checkout for v1.

## Confirmation contract

Pin the base runtime to `b3ce14663826b138d0953792a320796da7ebf66d`. In the disposable candidate copy use only the two installation changes above. The verified BGE-M3 FP32 inputs are defined by that runtime's artifact manifest. Use Linux x86-64 with the Python 3.12 managed environment and the same uv lock. Check the following digests with `sha256sum` before the run.

```text
3f373d5f581678e8f12f826f5a361174aeec03b65ddce8864d057ba23ec88b7f  benchmarks/evidence.py
ccacd9e6655e87da8532b5292c07638fe00b10236e462bdca752ef58cdc75d89  benchmarks/hook_trial.py
e605f9ed05c4a8488ca97c7dabff67138d2148a889e0a510e8e47430ed76b401  benchmarks/attribute.py
a60fbbd670e9488e258103966ad6ec30f743094b5a8ce2a68637e35c10e4f2ec  benchmarks/prepare.py
6cfb1539601c79377f801cfb23a35624d67d9ca9c48a59540be6f811c3dfc8e3  uv.lock
```

After independent approval, evaluate v1 and the candidate once each in that order on the same fresh infrastructure project, each starting with the daemon stopped and the index built. Keep the R02 question order and both cycles. Never select a better cycle retrospectively. No changes based on confirmation results. Require at least 181/200 complete positives and 90/100 valid abstentions with at most 10/100 negative returns, no unauthorized evidence, the original deadline and byte budget. Treat latency over 500 ms as an operational limitation.

For the separate Codex comparison take the first six questions in each positive category and first five in each negative category in the frozen test order. In independent ephemeral sessions, compare no context with complete passages from the candidate's initial cycle, using only synthetic data. Reconstruct passages by verified evidence ID. An error or abstention supplies no passage. Require all requested numeric values and matching source citations on positives, and an explicit abstention on negatives. Report API or session errors separately. The agent experiment measures use of the recorded evidence, not another retrieval run.

## C9 — Development results

[All 600 observations](attribute-dev.jsonl) use the same order as [v1](hook-trial.md). Percentiles include process startup, errors and timeouts. Intervals are descriptive 95% Wilson intervals.

| Cycle | Complete positives | Negative returns | Valid abstentions | Errors | p50 / p95 / p99 ms |
|---|---|---|---|---:|---:|
| Initial | 188/200 (89.8–96.5%) | 6/100 (2.8–12.5%) | 92/100 (85.0–95.9%) | 3 | 918 / 1,022 / 1,367 |
| Warm | 189/200 (90.4–96.9%) | 6/100 (2.8–12.5%) | 94/100 (87.5–97.2%) | 0 | 918 / 1,010 / 1,081 |

Initial coverage rose from 41% to 94%, including 35/40 multi-source questions versus 7/40 previously. One positive and two negatives failed operationally. There were no unauthorized deliveries. These trials combine a different read path and ranking policy. They do not separate the causal effect of each change. Of 190 complete candidate pools, first-match selection reduces coverage to 189. The initial hook cycle missed one more positive during cold start. The warm run delivered all 189 first-match successes.

The observed development criteria permit confirmation. They do not establish a population rate above 90%. Warm p95 exceeds the 500 ms target. Keep the candidate experimental and the original runtime unchanged pending the independent test.
