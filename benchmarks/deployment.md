# Deployment trial for Lore 2.0

The installed Linux Codex adapter delivered all necessary evidence in **192/200 initial requests (96%, Wilson 95% interval 92.3–98.0%)**. A question required every labeled passage with complete text, matching UUID, section and revision. All misses, including runtime errors, count against coverage.

## Method

The [generator](release_cases.py) produced 10,000 distinct notes. An independent AI reviewer checked the 300 labels, 280 distinct supporting notes and sample selection before retrieval. The [acceptance rules](../docs/retrieval-90.md) and code were frozen in `09bfc16`. The installed Python sources were compared byte for byte with that commit. The corpus SHA-256 is `6dcb49e041c21c78fde020895749cf9a24be2c0455f796bde1a831839ece97e6`. This split is now consumed. No tuning or repeat selection used its outcomes.

Each engine received its own local project, prepared index and shared-only grant. Linux restricted network access to Unix sockets. V1 ran first, followed by v2. Each started with the daemon stopped. Each ran the shuffled questions twice using a fresh hook process per request. The initial cycle decides acceptance. Warm results describe a repeat on the same data. The hook requests at most 1,750 evidence bytes and ten passages with a 1.2 s internal deadline. Wall time includes process startup. Errors include any failed adapter invocation or missing response marker. We cannot attribute all of them to timeouts.

| Engine and cycle | Complete / 200 | Valid empty / 100 | Extra context on negatives / 100 | Errors positive / negative | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|
| V1 initial | 104 | 0 | 59 | 93 / 41 | 1109 / 1452 |
| V1 warm | 194 | 0 | 100 | 0 / 0 | 1143 / 1268 |
| V2 initial | 192 | 97 | 2 | 2 / 1 | 824 / 930 |
| V2 warm | 194 | 98 | 2 | 0 / 0 | 835 / 946 |

V2 initially passed 40/40 single-code, 39/40 natural names, 39/40 Portuguese, 37/40 environment comparisons and 37/40 two-service questions. Both unrelated returns were for a known code with a different topic. No private, expired, superseded or unknown sources were delivered. All 1,200 responses passed the source and budget checks. The initial valid empty rate had a Wilson interval of 91.5–99.0%, and unrelated returns 0.6–7.0%. A negative error counts toward neither.

V2 delivered 272/280 required facts and 909 total frames initially. Mean per-question source coverage, MRR and nDCG were 0.975, 0.595 and 0.698 against 0.528, 0.483 and 0.481 for v1. Warm coverage tied at 0.985, while v1 ranked relevant passages earlier (MRR 0.890 vs 0.603). V2 missed the 500 ms warm p95 aspiration. No separate pre-packing top-50 trace was captured.

## Cost and limitations

Concurrent index builds on the same machine took 25m28s for v1 and 24m47s for v2. Peak build RSS was 1,857,184 and 785,036 KiB respectively. Project data including Markdown occupied approximately 132 and 116 MiB excluding model weights. Linux reported trial unit peaks of 1.7 GiB and 560.5 MiB. These are single measurements. System load and fixed run order can affect latency. The large v1 cold-to-warm change prevents attributing the full gain to ranking.

The project uses ten repeated topics, 8,740 generic logs and distinct service identities across questions. Natural names and Portuguese occur only on positive requests. Discussion wording differs from factual notes. The intervals are descriptive because template reuse limits independence. Results do not predict performance on arbitrary repositories.

## Paired Codex sessions

The preselected sample took the first six positives per category and first three negatives per category in shuffled order. Each isolated Codex session (gpt-6.3-astra) received only a question, common instructions and either no notes or the reconstructed initial evidence frames, without the adapter warning line. Tools and memories were disabled. Inputs had no expected values, labels or category names. A correct answer required all integer values in order and matching source UUIDs from complete delivered evidence. Missing support required an empty array.

| Condition | Correct with citations | Valid abstentions | Nonempty incorrect answers | Reported tokens |
|---|---:|---:|---:|---:|
| No notes | 0/30 | 15/15 | 0 | 80,437 |
| V2 | 28/30 | 15/15 | 0 | 95,304 |

Both positive misses were empty responses following adapter errors (one natural name and one translated request). The control was instructed to abstain without evidence. This measures use of supplied data and does not compare agents independently searching code. The sample is small and the hook and answer stages were tested separately.

## Application checks

Two isolated synthetic Git projects exercised the installed CLI and hook with actual models. Both switched v2 → v1 → v2, verified access before and after revocation, excluded decoys and left Git status clean. Codex returned JSON configuration from the warm v2 context. [Behavior checks](deployment_checks.py) exercised five delivery distances and eight exponential webhook delays. These small development examples informed tuning before the independent trial. They measure configuration use, not autonomous software development.

## Reproduction

From the evaluated checkout, run `uv sync --locked --no-editable --group native --group v2` with managed Python 3.12 and both [verified models](../docs/guide.md#enable-v2). The trial command creates its own temporary project. Run each command in a fresh process.

```sh
.venv/bin/python -m benchmarks.deployment_trial v1 "$MODELS" /tmp/v1-new.jsonl
.venv/bin/python -m benchmarks.deployment_trial v2 "$MODELS" /tmp/v2-new.jsonl
.venv/bin/python -m benchmarks.deployment_apps "$MODELS"
```

Replay the [recordings](deployment-results) offline with `python -m benchmarks.deployment` and `python -m benchmarks.deployment_checks` in the installed environment. Optional online reproduction uses `python -m scripts.field.deployment control /tmp/control-new.json` and the same command with `context` and another fresh filename. Each invokes Codex 45 times on generated synthetic inputs. The hook trial itself makes no model API calls.

## Stable runtime validation

After the frozen Alpha 2 trial, a disposable local clone of Lore at `015edc6` exposed a decode error with real documentation. The Python binding defaults to a physical batch of 512 tokens. Set it to the existing 2,048-token logical batch size for non-causal embeddings. Ranking and thresholds are unchanged. Eight short example vectors matched exactly across the two settings. One overlong input truncated to the model window and eight longer inputs produced normalized 768-dimensional vectors with the corrected setting. This does not prove equivalence for every input. The figures above apply to Alpha 2. We did not reuse the reserved project to tune or remeasure the change.

For a local smoke test we used the 60 lines starting with a letter and longer than 80 characters in the guide, English README and release notes as separate Markdown notes. Index preparation now succeeded. The shared-only hook delivered the launcher path and grant revocation instructions. The previous-generation rollback command was missing both on cold startup (adapter error) and after warmup (unrelated passages). Thus two of three checks passed in each run. This small check highlights a remaining retrieval gap on longer prose. Use the [operator guide](../docs/guide.md#update-rollback-and-removal) for recovery. No repository content from this check went to an external model.
