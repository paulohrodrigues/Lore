# Phase 6 — Development protocol

[Plan and decision rules](../docs/retrieval-90.md) · [Source-ID diagnosis](diagnosis.md)

## Dataset

The [generator](evidence.py) creates two projects with 10,000 distinct texts each. The seeds are 6211 for commerce (development) and 7411 for infrastructure (reserved). [Tests](../tests/test_evidence.py) pin SHA-256 digests for all passages, questions, labels, order and configuration. The reserved project is checked structurally without building its index or retrieving any answers.

Each project includes 200 answerable questions and 100 negatives. Of the positives, 40 use an exact identifier, 40 request a current policy with a superseded alternative, 40 require two notes, 40 use direct wording and 40 use indirect wording. Half of each group uses Portuguese and the other half English. The 240 expected IDs per project each refer to a single active shared passage. The negatives cover facts absent from the project (50), available only privately (25) or expired (25). Operational distractors discuss the same entities and topics without supplying the requested values.

Earlier drafts exposed answerability through punctuation, question templates and code patterns. The reviewed generator uses matching forms, languages and family distributions for both classes. The two projects have separate entity lists, policy families, note IDs and wording. Independent review checked all 600 labels in memory. Within each project the generator reuses ten policy families and repeated sentence structures. The resulting scores describe a controlled stress test. Shared templates and repeated entities limit statistical independence even where the facts differ. Do not infer a population guarantee from the Wilson intervals.

## Running the development benchmark

Provision the [native environment and model](../README.md#v1-fallback-and-local-benchmark) on Linux. Run from the repository root. Use a fresh output path for each run. Expect substantial CPU time for 10,000 embeddings and 600 sequential hook invocations.

```sh
uv sync --locked --group native --no-editable --reinstall-package lore
systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
  -p RestrictAddressFamilies=AF_UNIX "$PWD/.venv/bin/python" \
  -m benchmarks.hook_trial "$MODELS" "$PWD/dev-run.jsonl"
```

[Provisioning](prepare.py) initializes an isolated temporary local project and XDG data directory, builds the snapshot and grants shared-only access. No hook is installed in your Codex profile. The [trial](hook_trial.py) starts with a stopped daemon, runs the 300 questions in a fixed order, then repeats them with the same daemon. The first cycle is the acceptance run. Cold initialization and timeouts count. Each invocation uses the installed hook in a new Python process. A wrapper observes the daemon response without changing it. An empty hook response counts as a valid abstention only if the daemon returned an empty result. Errors and timeouts receive no credit. Timings include worker startup and exclude offline index preparation.

Only complete passage text with the expected UUID, revision and section earns evidence credit. Partial text earns no credit even if the key fact survived. Receiving a private, expired, superseded or unknown source fails verification. The output stores synthetic identifiers, coverage flags, timing and status without raw prompts or note bodies. This measures the hook boundary. Model answers require a separate Codex trial.

## C7 — Frozen v1 on development

[All 600 observations](hook-dev.jsonl) were gathered on Linux with the same Ryzen 5 1600, CPU model and artifact settings as the [scale experiment](escala.md). A fresh temporary project was built from the final pinned generator. The local cache reused verified synthetic vectors by text from an earlier draft. Changed texts were embedded again. No draft results were scored. IP sockets were blocked.

| Cycle | Complete positives | Positive errors | Negatives with context | Negative errors | Valid abstentions | p50 / p95 / p99 ms |
|---|---:|---:|---:|---:|---:|---:|
| Initial | 82/200 | 114 | 38/100 | 62 | 0/100 | 1,387 / 1,498 / 1,549 |
| Warm | 128/200 | 64 | 71/100 | 29 | 0/100 | 1,461 / 1,503 / 1,619 |

The first 137 requests failed consecutively. This is a burst of back-to-back prompts, not the timing of a typical interactive session. Model loading, validation and queue saturation are possible causes. The status signal cannot identify the exact cause of each error. The warm cycle still had 93 errors. Only 7/40 and 10/40 multi-source questions received both passages respectively. The 95% Wilson intervals for complete positives are 34.4–47.9% and 57.1–70.3%. For negatives with context they are 29.1–47.8% and 61.5–79.0%. Valid abstention has an interval of 0–3.7% in both runs. Interpret these descriptively due to shared templates.

The 41% initial coverage and zero valid abstentions miss both goals. Keep v1 as a reference. Next isolate candidate selection from hook timeouts, then test delivery within the original deadline. The independent confirmation project remains sealed.
