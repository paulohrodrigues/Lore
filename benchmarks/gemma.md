# EmbeddingGemma and subject filtering in the Codex hook

**Keep v1.** The primary candidate failed on travel. The exploratory parser reached **184/200 (92%)** on the initial cycle with **92/100 valid abstentions**, eight negative returns and no unauthorized evidence. It qualifies for a new confirmation experiment. It was designed with knowledge of the question forms. Travel is now spent. Warm p95 still exceeds the 500 ms target.

## Measured delivery

[Replay the 2,400 observations](gemma-results/) with `.venv/bin/python -m benchmarks.gemma_report benchmarks/gemma-results`. The scorer checks the project digest, order, status, eligible evidence IDs and labels. The original run additionally verified source revisions and passage text before recording complete passages. The results measure retrieval by the Codex hook. They do not measure generated answers.

| Project and policy | Complete / 200 | Rate | Negative returns / 100 | Valid abstentions / 100 | Errors / 300 | p50 / p95 / p99 ms |
|---|---:|---:|---:|---:|---:|---:|
| Commerce primary, initial | 186 | 93% | 6 | 93 | 2 | 773 / 903 / 1,225 |
| Commerce primary, warm | 187 | 93.5% | 6 | 94 | 0 | 773 / 872 / 963 |
| Travel v1, initial | 116 | 58% | 56 | 0 | 116 | 1,202 / 1,445 / 1,518 |
| Travel primary, initial | 127 | 63.5% | 16 | 42 | 108 | 805 / 1,374 / 1,478 |
| Travel exploratory, initial | 184 | 92% | 8 | 92 | 3 | 813 / 899 / 1,055 |
| Travel v1, warm | 176 | 88% | 95 | 0 | 13 | 1,251 / 1,420 / 1,497 |
| Travel primary, warm | 165 | 82.5% | 25 | 61 | 39 | 877 / 1,715 / 2,023 |
| Travel exploratory, warm | 187 | 93.5% | 8 | 92 | 0 | 812 / 907 / 971 |

Wall time includes process startup and failures. Some calls exceed the internal deadline. The primary candidate had 66 positive and 42 negative errors initially. For the exploratory run the first three calls failed, all positives. Its eight unsupported returns used eligible notes that did not answer the question. None of the 25 private, 25 expired or 40 superseded notes were delivered. Separate small hook checks for both candidate installations verified revocation, reauthorization and removal.

| Travel initial, descriptive 95% Wilson intervals | Complete positives | Negative returns | Valid abstentions |
|---|---:|---:|---:|
| v1 | 51.1–64.6% | 46.2–65.3% | 0–3.7% |
| Primary | 56.6–69.9% | 10.1–24.4% | 32.8–51.8% |
| Exploratory | 87.4–95.0% | 4.1–15.0% | 85.0–95.9% |

The observed 92% does not establish a population rate above 90%. All private-only negatives are in English and all expired-only negatives are in Portuguese, so differences between those groups confound language with status.

## Findings and next test

- The primary parser recognized 240/300 prompts. The first unrecognized form was case 3 (zero-based). That call started a sequence of 106 operational failures. The fallback loads metadata for all records on first use. This timing is consistent with a slow fallback blocking subsequent requests. The logs do not identify the exact cost of each internal stage.
- The exploratory parser also matched the other 60 prompts. It gained 72 positives and lost four against v1 initially. Warm, it gained 19 and lost eight. Improvements combine operational availability and ranking. Initial successes by category were 39 codes, 38 current versions, 34 two-part questions, 35 aliases and 38 subjects within a sentence, each out of 40.
- In the separate commerce formatting control, raw clauses gave 191 complete source selections and five unsupported returns. QMD-prefixed clauses gave 187 and six. We kept the registered prefix for both travel candidates. Do not extrapolate from one development project.
- On travel, the snapshot and vector cache used 91.1 MiB for v1 and 75.8 MiB for EmbeddingGemma, excluding source notes, weights and runtime dependencies. Sampling summed resident memory for the daemon and its model worker every five seconds gave observed maxima of 1,684 MiB for v1, 1,170 MiB for the primary and 1,026 MiB for the exploratory run. These samples can miss peaks and double count shared pages. No production memory guarantee follows.
- Freeze the exploratory policy as the next candidate. Test against a fresh project with an independently designed grammar, ambiguous names, missing entities, multiline requests and negative subtypes balanced across languages. Instrument fallback metadata loading and worker timeouts separately. Keep the original quality thresholds, privacy checks and latency limits.

## Frozen experiment

[C11](peers.md) suggested that filtering the first 30 vector hits per question clause by explicit subject could preserve coverage while suppressing unrelated context. This experiment moves that policy into disposable installations of Lore. There is no new runtime dependency, command or default policy.

1. **Control** uses v1 with BGE-M3 FP32 and the original lexical and semantic fusion.
2. **Primary candidate** uses the [QMD 2.9.0 implementation](https://github.com/tobi/qmd/blob/v2.9.0/src/llm.ts) and its Q8 EmbeddingGemma 300M model locally, with 768 normalized dimensions and Lore's exact FAISS search. Documents use the neutral title and Markdown from C11. The [model card](https://huggingface.co/google/embeddinggemma-300m) specifies distinct search and document formats. Use [R04](attribute.md) with depth 30, dropping both BGE score cutoffs. Filter visibility and validity before cutoff. Require exact subject boundaries and take the first match per clause. The original fusion algorithm with the new vectors handles unrecognized forms. Its 0.52 floor was calibrated for BGE, so this path is a risk.
3. **Exploratory candidate** also tries the [R03](windows.md) capitalized phrase or code pattern when there is no colon or em dash. A single match becomes the subject. Remove a preceding common English or Portuguese preposition. Leave ambiguous forms on the fallback path. This adapts the [entity-centric approach](https://aclanthology.org/D19-5816/) to one narrow grammar. It can mistake a title for an entity. It does not resolve unseen aliases. This variant is exploratory because we know the generator's question grammar. It cannot replace the primary candidate retrospectively.

The [travel project](travel.py) uses a separate vocabulary and seed. It has 10,000 distinct notes, 25 private, 25 expired, 40 superseded and 9,910 active shared. Ten topics have 8 to 32 primary facts each before secondary facts. Each of the five positive categories contributes 40 questions. Codes, superseded versions, two-clause questions, aliases explicitly recorded in a note, and subjects inside a sentence exercise different failure modes. The 100 negative questions use the same forms with unsupported attributes. Logging activity about a topic never establishes a policy value. All prompts still name a subject somewhere. Repeated templates and shared entities limit statistical independence.

Use [the original trial](hook_trial.py) in isolated Linux processes with shared authorization. Build all indexes before timing. Exercise commerce in the primary installation first, then travel once per policy in the order above. Reuse the travel index between candidates but stop the daemon between runs. Each trial starts with the daemon stopped and repeats the same 300 prompts warm. The initial cycle determines acceptance. Count only complete verified evidence from all required sources within 1,750 bytes, ten sources and the hook's 1.2 s internal deadline. Errors cannot count as correct abstentions. Require at least 181/200 positives, at least 90/100 valid abstentions, at most 10/100 negative returns and no unauthorized evidence. Investigate warm p95 above 500 ms. Do not tune on travel. This tests evidence delivered by the installed Codex hook, without calling a generative agent or claiming answer accuracy.

## Reproduction

Use the runtime at `acddde8`, CPython 3.13, Linux x86-64 and independent scratch copies of the source tree including these benchmarks. For each, run `uv sync --locked --group native --no-editable --link-mode copy --python 3.13`. From the original checkout run `python -m benchmarks.gemma_install "$primary"` and separately `python -m benchmarks.gemma_install "$inline" --inline` against **disposable** installs only. Leave the control unmodified. Use a separate temporary HOME, block external networking during execution and set PYTHONPATH to this checkout. Keep all synthetic projects and weights outside the checkout.

Use the [C11 weights and SDK](peers.md#reproduction). Set LORE_BUN to the absolute Bun 1.3.8 executable, LORE_QMD_LLM to the pinned package's absolute `dist/llm.js` path, QMD_LLAMA_GPU=false and QMD_EMBED_PARALLELISM=1. Only the model checksum and benchmark runtime hashes are enforced by the harness. Treat the supplied SDK and executable as trusted local code. The model directory contains `embeddinggemma-300M-Q8_0.gguf`. Supply the verified BGE root separately. The harness expects the indicated folder basenames.

```sh
a="$primary/.venv/bin/python"
b="$control/.venv/bin/python"
c="$inline/.venv/bin/python"
"$a" -m benchmarks.gemma_trial build commerce "$work/candidate-commerce" "$models"
"$a" -m benchmarks.gemma_trial build travel "$work/candidate-travel" "$models"
"$b" -m benchmarks.gemma_trial build travel "$work/base-travel" "$bge"
"$a" -m benchmarks.gemma_formats "$work/candidate-commerce" "$models/embeddinggemma-300M-Q8_0.gguf"
"$a" -m benchmarks.gemma_trial trial commerce "$work/candidate-commerce" "$models"
"$b" -m benchmarks.gemma_trial trial travel "$work/base-travel" "$bge"
"$a" -m benchmarks.gemma_trial trial travel "$work/candidate-travel" "$models"
"$c" -m benchmarks.gemma_trial trial travel "$work/candidate-travel" "$models" --inline
```

The query formatting control compares raw and prefixed clauses against the same commerce document matrix without a deadline. It uses only eligible notes and compares source IDs at the first matching subject per clause. It cannot isolate the document formatting effect. The hook trials also change the read path, model and ranking together. Comparing the two candidates on travel isolates the extra parser rule subject to timing variation.

The experimental worker sends local float32 batches over pipes. During setup, unrestricted JSON output stalled at the pipe boundary and a single-vector reply also stalled with buffered writes. The final worker uses bounded writes. We exercised repeated single and eight-vector batches before the measured trials. A stalled worker could still occupy a disposable daemon beyond the caller deadline. A production integration would need bounded worker recovery.
