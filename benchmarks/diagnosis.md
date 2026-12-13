# R01 — Where the five sources disappeared

The [v1 baseline](politica.md) lost four questions at the search window and one at fusion. The cosine gate was open in all five. No additional expected ID disappeared during packing at 10,000 notes. This measures source IDs in local retrieval. The new hook trial will require complete passages.

| Notes | Texts | Candidate hits | Delivered hits | False positives |
|---:|---:|---:|---:|---:|
| 1,000 | 1,000 | 17/18 | 14/18 | 3/6 |
| 2,111 | 2,111 | 16/18 | 13/18 | 3/6 |
| 10,000 | 2,111 | 13/18 | 13/18 | 3/6 |

At 2,111 notes, cases 11, 14 and 15 survived fusion at positions 9, 43 and 37 but missed the byte budget. Removing repeated notes alone may improve the candidate list without improving delivery. The 2,111-note run has different BM25 statistics and is a control, not a simulation of grouping after ranking.

## Losses at 10,000 notes

Case numbers follow the 24 development questions in file order. A dash means strict FTS5 found no match for the expected source. Dense distinct rank counts different texts through that position. Copies count redundant slots in the first 50 dense hits.

| Case and source | Lexical | Dense | Distinct | Copies | First loss | Next experiment |
|---|---:|---:|---:|---:|---|---|
| 2 · current order broker · a1 | — | 1,423 | 303 | 39 | Window | Compare partial text search and cross-language reformulation. Even 250 distinct dense hits miss it. |
| 10 · order queue · a1 | 307 | 727 | 157 | 39 | Window | Group copies and compare 100 and 250 distinct candidates per list. |
| 11 · sales report · a4 | 124 | 35 | 8 | 38 | Fusion | Group before RRF and measure whether the dense result survives. |
| 14 · manual fraud review · a8 | 120 | 264 | 55 | 39 | Window | Test 250 lexical hits and compare rarity within matching phrases. |
| 15 · duplicate purchases · a11 | — | 168 | 37 | 38 | Window | Compare grouping with partial queries that keep checkout terminology. |

All three false positives had zero strict matches. The semantic peak exceeded the 0.52 threshold for case 5 (password change, 0.549), 21 (carrier phone, 0.617) and 22 (PAY-420 correction date, 0.639). A higher global threshold risks dropping candidates in case 2 (peak 0.556). Compare requested-attribute checks and exact identifier matching with threshold changes on development data.

## Reproduction

Use the [scale environment](escala.md) on Linux and the verified BGE-M3 FP32 directory. The runtime sources match 2312022. The recorded run reused a synthetic embedding cache for the same texts with IP sockets disabled. A fresh run computes embeddings locally. Numerical ties may vary across CPU builds.

```sh
uv sync --locked --group native
.venv/bin/python -m benchmarks.diagnose "$MODELS" /tmp/diagnosis.json
```

[Per-case trace](diagnosis.json) records one active section per note, full input ranks for the expected ID, selected IDs in order and the production truncation flag. The diagnostic checks both top-50 lists against production before interpreting the result. Truncation can indicate skipped sources even when a selected passage fits. The run uses no external models for generation, private projects or reserved queries.
