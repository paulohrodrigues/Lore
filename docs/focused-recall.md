# Focused recall validation

## Reproduce the public selector comparison

Use Linux with the local v2 model installed. The runner uses generated data and reads no project memories. It requires no hosted service.

```bash
uv sync --locked --no-editable --group native --group v2
for n in 0 240; do
  .venv/bin/python -m benchmarks.focus --models "$HOME/.cache/lore/models" --distractors "$n"
done
```

To compare an earlier selector in a clean checkout of this revision, keep the runner fixed and import the old package first.

```bash
base=$(mktemp -d)
git archive 70d167d src | tar -x -C "$base"
PYTHONPATH="$base/src" .venv/bin/python -m benchmarks.focus --models "$HOME/.cache/lore/models" --distractors 240
```

The first seven passages are fixtures. The additional passages repeat eight operational themes across units. The six positive prompts require nine references, including three questions with two topics. Six controls ask for unsupported details. Whole-question substring search found zero of nine in both settings. This intentionally strict control includes punctuation.

| Selector | Extra passages | Required hits | Complete | False returns | Median ms | Peak KiB | FAISS bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous | 0 | 6/9 | 3/6 | 2/6 | 75.78 | 723992 | 21549 |
| Focused | 0 | 9/9 | 6/6 | 2/6 | 81.11 | 723940 | 21549 |
| Previous | 240 | 6/9 | 3/6 | 2/6 | 89.90 | 748856 | 758829 |
| Focused | 240 | 9/9 | 6/6 | 2/6 | 82.36 | 748756 | 758829 |

Inspect the zero-based selected passage IDs against CASES and NOTES. The shared scorer treats all fixtures as saved. It counts extras on controls too. Both selectors returned related material about HTML and audit history without supporting export or printing. The benchmark scores the first ten selections before byte packing. It does not measure final answer correctness. Timings cover selection only. Peak RSS includes model loading. One run per cell under varying load gives no reliable speed comparison.

## Separate local Codex replay

The local board has a Git history and 20 active decisions after one replacement. Both builds replayed the same 26 prompts in disposable profiles with the same 240 distractors as the public runner. Sources were scored after hook packing. Neither the local board nor its private notes are needed for the public experiment.

| Build | Required hits | Complete | Extra sources on positives | False returns | Median ms | Peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous | 21/24 | 19/22 | 6 | 0/4 | 832 | 741916 |
| Focused | 23/24 | 21/22 | 6 | 0/4 | 903.5 | 742468 |

The question about accent sensitivity still missed under load with distractors. The same question succeeded with the original 20 active records. Both scaled snapshots used 801792 bytes for vectors and 266240 bytes for SQLite, excluding metadata, model and caches. The replay clock includes hook invocation and a separate diagnostic command. Peak RSS comes from GNU time over the replay, not the sum of concurrent processes. These are development sets and synthetic distractions. Recheck on unfamiliar projects before drawing conclusions about field accuracy.

## Capture and corrections

An isolated Codex agent received the installed SessionStart instructions and a request to summarize two confirmed rules, an idea and an explicit exclusion. It staged both approved choices without a reminder. Injected Stop saved both privately. Neither excluded item appeared. A separate session received both references together after the compound-question fix.

A correction with the same title staged one note. Stop left it pending for review. A lookup still retrieved the old rule. The test recorded the confirmed replacement explicitly, checked both source texts, approved a private adoption and retried the original queue. The retry recognized the existing replacement and cleared the pending item. One subsequent prompt timed out. After index preparation and warm-up a fresh session emitted both current references and excluded the retired UUID.

This trial injected events. It did not verify interactive hook trust, automatic scheduling, or whether a downstream answer used the evidence. See [the correction regression](../tests/test_session.py) and [the selector runner](../benchmarks/focus.py).

## 2.7.0 acceptance follow-up

A replay with 240 distractors changed only the accent-sensitivity miss.
The new selector retrieved 24/24 required sources across 22/22 questions,
with six extras and 0/4 false returns. Median hook plus diagnostic time was
871.5 ms, peak RSS 770004 KiB. Vector and SQLite sizes were unchanged.
The comparison exception requires a unique record, a leading score of at
least 0.32 and a direct subject, predicate and object in the same sentence.
For paired topics one long term can use a unique title at 0.46 or higher.
The other topic still requires multiple terms. These are language-specific
heuristics tuned on development misses.

A shop agent staged two approved rules and applied an explicit change to
the return window. A combined prompt originally retrieved only the shipping
rule. The revised selector emitted both current IDs, excluding the retired
one. A separate disposable board ran four rounds of changes across three
decisions, including reversals. The first prompt after each write recovered
the replacement in 12/12 attempts with no retired IDs and no manual index
preparation. Median prompt time was 641.5 ms. The replay used 737600 KiB
peak RSS and the temporary profile occupied 427371 bytes excluding models.
The correction exercise used the initial implementation with clean source
strings. The later whitespace fix has a separate regression.

The 247-passage fixture retained 9/9 hits and both related false returns.
A blind Codex reader correctly declined to infer export and printing support
and answered the supported comparison. This three-question check does not
guarantee abstention. Filtering based only on a missing verb risks hiding
paraphrases and prohibitions, so we kept those passages available.
