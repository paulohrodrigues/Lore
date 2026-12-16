# C19 — Coverage after the hook's byte limit

Keep v1. A 32-item candidate list can include every source required for an answer even when the delivered evidence omits a key exception. On the profile fixture the strongest tested ordering for full answers was MMR at weight 0.75. Its 93% positive coverage is exploratory. Only 286 of 1,285 returned passages on supported requests were complete required sources (22.3%).

## Method

We replayed the synthetic inputs of [C16](hidden-conflicts.md) and [C18](exception-coverage.md) after inspecting their candidate results. Each comparison starts with the same top 128 from reciprocal rank fusion of BM25 and EmbeddingGemma. The baseline takes the first 32. Two alternatives apply [C17 maximal marginal relevance](clarification.md) with word-set overlap. Two further comparisons use query-to-passage [Jaccard similarity](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.jaccard_score.html) as a simple second-stage score, preserving hyphenated identifiers and breaking ties by existing rank. We tried it on the baseline 32 and on the MMR 0.75 list. No labels enter ranking.

The [replay](packed_evidence.py) creates synthetic shared Markdown notes with neutral titles and deterministic IDs from passage hashes. It calls the [production packer](../src/lore/recall.py) with the [Codex allowance](../src/lore/codex.py) of 1,750 UTF-8 bytes and ten sources, including framing and provenance. The one-character titles and empty source-link lists can leave more space than real notes. It checks revisions and counts a passage only when its entire text survives. A partial counts toward returned volume. The original fixture access filters are applied before ranking. The replay does not exercise live access checks, the daemon, deadlines or a final agent.

## Results

The required and returned columns count passages on supported questions only. The ambiguous columns count questions where both, exactly one or neither alternative survived intact. Partial counts include all questions.

| Profile ordering | Complete / 200 | Required / 300 | Returned | Both / 100 | One | Neither | Partial |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fusion | 116 | 166 | 1,200 | 64 | 25 | 11 | 0 |
| MMR 0.50 | 122 | 186 | 1,273 | 15 | 52 | 33 | 100 |
| MMR 0.75 | 186 | 286 | 1,285 | 93 | 7 | 0 | 118 |
| Fusion then Jaccard | 50 | 50 | 1,200 | 50 | 0 | 50 | 0 |
| MMR 0.75 then Jaccard | 50 | 50 | 1,200 | 50 | 0 | 50 | 0 |

| Conflict ordering | Complete / 24 | Required / 24 | Returned | Both / 12 | One | Neither | Partial |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fusion | 20 | 20 | 151 | 0 | 4 | 8 | 8 |
| MMR 0.50 | 24 | 24 | 162 | 11 | 1 | 0 | 25 |
| MMR 0.75 | 24 | 24 | 154 | 9 | 2 | 1 | 12 |
| Fusion then Jaccard | 19 | 19 | 151 | 0 | 4 | 8 | 8 |
| MMR 0.75 then Jaccard | 19 | 19 | 156 | 0 | 4 | 8 | 9 |

Every method returned some context on all ambiguous questions. These are clarification opportunities with two valid alternatives. The experiment contains no separate group with no relevant evidence and cannot validate the false-positive target. If an empty response is required on ambiguous requests, every ordering fails that test. Both projects reuse synthetic material. In particular the 200 supported profile questions share 100 product codes and only four positive templates. The observed 186/200 cannot demonstrate general performance above 90%.

## Reproduction and decision

Run `uv run --locked --no-editable python -m benchmarks.packed_evidence`. On Linux the five orderings over 336 requests took 109.67 seconds combined with peak RSS of 53,016 KiB, reusing 546,823 bytes of dense ranking artifacts. No model calls or downloaded weights are needed for replay. This batch includes fixture preparation and integrity checks and gives no hook latency estimate.

Use the 0.75 ordering as an experimental comparison on new data. Promotion still requires a fresh project, genuine unsupported requests, the installed hook and all [release criteria](../docs/retrieval-90.md).
