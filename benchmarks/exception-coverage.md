# C18 — Similar exceptions can be useful

Keep v1. Avoid applying aggressive diversity directly to the ten slots available for sources. The same word overlap that identifies a redundant audit entry can also identify another profile with a different value.

## Protocol

We tested whether the [C17 implementation](clarification.md) of [maximal marginal relevance](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) preserves both sides of a comparison. An independent reviewer checked all targets before generating the rankings. The primary weight was 0.5, with 0.25 and 0.75 as sensitivity checks. Larger values favor rank relevance. We used the same BM25 and EmbeddingGemma inputs for all methods, [reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) with constant 60 and 128 candidates per list. Each diversity variant reorders the first 128 fused candidates and returns 32. No folder metadata was used.

Each of 100 new synthetic products has four near-identical profile rules with different values and eight audit records. Adding these to the 9,920 eligible C13 passages gives 11,120 distinct passages. The [fixture](exception_trial.py) includes 100 express questions, 100 comparisons and 100 ambiguous requests asking for one value across standard and express profiles. A comparison needs both rules. Ambiguous requests are scored separately on whether an agent could see both alternatives. They do not count toward positive coverage or measure abstention.

## Results

| First ten candidates | Specific / 100 | Comparison / 100 | Complete / 200 | Sources found / 300 | Ambiguous with both / 100 | Ambiguous with one / 100 |
|---|---:|---:|---:|---:|---:|---:|
| Fusion | 100 | 100 | 200 | 300 | 100 | 0 |
| MMR 0.25 | 98 | 7 | 105 | 140 | 0 | 59 |
| MMR 0.50 | 99 | 93 | 192 | 292 | 95 | 4 |
| MMR 0.75 | 100 | 100 | 200 | 300 | 100 | 0 |

At depth 32 every variant covered all 200 supported questions, all 300 required sources and both alternatives for all 100 ambiguous requests. Fusion alone also achieved this at 50 and 128. The baseline leaves no room for improvement on this fixture. The result at 0.75 is a tie here. The data do not establish that this weight will transfer.

These are candidate lists before source selection, final byte budgets or a hook deadline. The test reuses six bilingual templates, ties language to product suffix within each category and repeats identifiers verbatim in all requests. It deliberately stresses loss of similar exceptions, and provides limited evidence about paraphrases. The 300 prompts are clustered by product. They do not establish a population success rate. Returning both candidates can be helpful for clarification, but emitting two sources for every ambiguous request would violate an abstention policy.

## Reproduction

Run `uv run --locked --no-editable python -m benchmarks.exception_report` for offline replay. The [dense recording](exception-results.json) contains integer positions in the sorted passage hashes. A SHA-256 digest binds these positions to the complete corpus, ordered questions and expected evidence. The replay checks list length, membership and uniqueness, then rebuilds lexical rankings and all comparisons. It does not recompute embeddings. In the isolated [C14 environment](version-evidence.md), run `python -m benchmarks.exception_trial "$work/delivery" "$models" > exception-results.json` to regenerate the dense lists.

Dense generation took 141 seconds on CPU, reusing the 333,590,944-byte embedding weights and 30,720,000-byte snapshot. Peak memory for the model worker was unavailable because the timing wrapper measured the launcher. The recording occupies 231,201 bytes. Offline replay of all variants took 10.55 seconds with 50,628 KiB peak RSS. These are batch measurements, with no remote model calls.
