# R05 — Independent confirmation and release decision

**Decision: retain v1.** The experimental policy scored 154/200 (77%) complete positives and 81/100 valid abstentions on the initial run. It needed at least 181 and 90 respectively. The [94% development score](attribute.md) did not transfer to the new project. The candidate remains a benchmark, with no runtime change. The independent test has been used. Do not tune on it or reuse it to confirm another policy.

## Results at the hook

The [frozen protocol](attribute.md#confirmation-contract) ran [v1](confirmation-results/v1.jsonl) and then the [candidate](confirmation-results/candidate.jsonl) against the same 10,000 distinct infrastructure notes. Each started with a built snapshot and stopped daemon, then repeated the same 300 questions warm. Both used the same CPU model, project grant, order, 1.2 s internal deadline and 1,750-byte allowance. Time includes process startup. Each cycle contains 200 positives and 100 negatives. An error earns no credit.

| Policy and cycle | Complete positives | Negatives with context | Valid abstentions | Operational errors | p50 / p95 / p99 ms |
|---|---:|---:|---:|---:|---:|
| v1 initial | 85/200 | 46/100 | 0/100 | 159 | 1,371 / 1,477 / 1,518 |
| Candidate initial | 154/200 | 19/100 | 81/100 | 3 | 913 / 1,035 / 1,317 |
| v1 warm | 157/200 | 91/100 | 0/100 | 34 | 1,407 / 1,479 / 1,524 |
| Candidate warm | 156/200 | 19/100 | 81/100 | 0 | 912 / 1,018 / 1,106 |

| Policy and cycle | Complete positives, 95% Wilson | Negative returns, 95% Wilson | Valid abstentions, 95% Wilson |
|---|---:|---:|---:|
| v1 initial | 35.9–49.4% | 36.6–55.7% | 0–3.7% |
| Candidate initial | 70.7–82.3% | 12.5–27.8% | 72.2–87.5% |
| v1 warm | 72.3–83.6% | 83.8–95.2% | 0–3.7% |
| Candidate warm | 71.8–83.2% | 12.5–27.8% | 72.2–87.5% |

The initial run determines acceptance. Treat the intervals as descriptive because synthetic templates and entities recur. These bursts do not reproduce typical pauses between interactive questions. The original P03/M03 reserved split remains untouched.

## Where coverage changed

- V1 failed operationally on the first 137 calls. The candidate failed on the first three. On the initial positives it recovered 80 questions missed by v1 and lost 11 that v1 completed. This mixes availability and ranking changes.
- With both services warm, 135 positives succeeded under both policies. The candidate gained 21 and lost 22. It still missed 44 positives without a single operational failure. Faster startup alone cannot meet the coverage target.
- Of 46 initial candidate misses, 23 returned nothing, 20 supplied insufficient evidence and three failed operationally. The candidate completed 34/40 code questions, 33/40 direct, 33/40 current, 29/40 indirect and 25/40 multi-source questions.
- Its 19 negative returns included 13 absent facts, four expired facts and two private-only facts. These are irrelevant authorized passages. The verifier rejected unauthorized IDs or revisions and none were observed. The p95 goal of 500 ms remains open.
- All prompts used the structured grammar. Performance on free-form conversations remains unknown. A new study should isolate the read-path improvement from semantic filtering, preserve v1-only hits, and test multi-source coverage on independently labeled development questions before any new confirmation.

## Reproduction and audit

The [runner](confirmation.py) requires the original installation and a disposable candidate build following [R04](attribute.md#reproduction). The recorded confirmation used Linux with IP sockets blocked. The runner creates a fresh output directory, checks candidate and corpus hashes, reuses the built snapshot and stops each daemon. The explicit command below describes the completed one-time evaluation. Retesting the same data is a replay and cannot count as new confirmation.

```sh
systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
  -p RestrictAddressFamilies=AF_UNIX "$PWD/.venv/bin/python" \
  -m benchmarks.confirmation "$MODELS" "$CANDIDATE_PYTHON" "$RESULTS" --confirm-infrastructure
```

## Paired Codex sessions

The [45 preselected questions](attribute.md#confirmation-contract) each received two ephemeral read-only sessions with Codex CLI 0.177.3, reporting model `gpt-6.3-astra`. Disable search, shell tools, hooks, memories, apps and plugins. Use low reasoning effort. Only synthetic questions and approved, complete synthetic passages were sent. All 45 no-context sessions ran first. All 45 context sessions used evidence reconstructed by UUID from the candidate's initial run. Sessions did not share state. No API or session errors occurred.

| Condition | All numeric facts and exact citations | Correct abstentions | Reported tokens |
|---|---:|---:|---:|
| No context | 0/30 | 15/15 | 83,493 |
| Recorded candidate evidence | 17/30 | 15/15 | 92,818 |

The hook supplied all required passages on 18 of the 30 positives. Codex answered 17 of those completely. It abstained on case 20 despite a matching backup snapshot note. The prompt explicitly required abstention when any part lacked support. This small sample measures grounded extraction with a strict schema. It does not estimate general answer quality or establish a token saving. The 77% retrieval result uses the full positive set and has a different denominator.

[Recorded answers](confirmation-results/answers.json) contain only synthetic outputs, token counts and model names. Run the scorer offline. Omitting the answers flag prints the synthetic prompts without contacting the model.

```sh
.venv/bin/python -m benchmarks.confirmation_answers \
  benchmarks/confirmation-results/candidate.jsonl \
  --answers benchmarks/confirmation-results/answers.json
```
