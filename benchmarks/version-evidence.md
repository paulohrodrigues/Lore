# C14 — Selecting evidence across active versions

Keep v1. A wide list helped on this small coding exercise. The result covers source selection on synthetic data. The experiment never invokes the Lore hook, packs evidence into a production budget or grades a generated answer.

## Matched selection

The [32 new requests](version_tasks.py) include eight single facts, eight two-source questions, four implicit products, four partially supported questions and eight unsupported requests. Half are in Portuguese. All 32 passages describe active behavior. A different version can describe the same feature correctly for another client. An independent reviewer checked every label before model runs.

The hypothesis was that listwise selection with intact identifiers could separate these cases. [LongMemEval](https://arxiv.org/abs/2410.10813) motivated separate checks of evidence integration and abstention. We used [QMD's local reranker](https://github.com/tobi/qmd/blob/v2.9.0/src/llm.ts) as a comparison. Both methods saw all passages in the same per-question SHA-256 order, without labels. Qwen3 used the original request and a fixed score threshold of 0.5 from [C13](quality.md). Codex received explicit criteria and could compare passages. These protocols differ in more than model size. This adapts C13 by preserving numbers and whole requests, with one decision per question.

| Policy | Complete / 20 | Exact full / 20 | Exact partial / 4 | Abstentions / 8 | Required found / 32 | Source precision | Exact sets / 32 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3 | 20 | 1 | 0 | 0 | 32 | 32/106 (30.2%) | 1 |
| Codex | 20 | 20 | 4 | 8 | 32 | 32/32 | 32 |

Complete means all required sources were selected, allowing extras. Exact means no missing or extra sources. Partial requests require only the supported part and never count as fully answered. Precision counts all returned sources, including mistakes on unsupported questions. There are only 20 fully supported examples across eight fictional product families. Even assuming independent trials, 20/20 has a 95% Wilson lower bound near 84%. This cannot establish the project-wide 90% goal.

Qwen3 retained all required evidence along with 74 extra sources. For example, when asked for the Parcel API v2 idempotency header, it returned a v3 header and a v2 status code. Neither establishes the requested fact. This measures the fixed threshold on these inputs and does not establish the best possible local policy.

## Exploratory candidate search

We then mixed the 32 notes with the 9,920 eligible C13 delivery notes. All three methods found every required passage at depth five. To make wrong versions competitive, we added 512 copies with distinct release numbers from 1000 to 1511, keeping other values unchanged. The resulting 10,464 eligible records include many unrelated templates. These artificial release numbers are unusually easy to distinguish.

[SQLite FTS5](https://www.sqlite.org/fts5.html) uses BM25 with an OR of quoted words. EmbeddingGemma uses the QMD formatted query and normalized dot products. [Reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) sums reciprocal ranks with constant 60 across the first 32 from each method. The table counts complete full requests, covered partial requests and recovered sources, respectively. At depth ten EmbeddingGemma improved to 16 / 4 / 28. The other methods matched their depth-five counts.

| Other versions present | First 5 | First 32 |
|---|---:|---:|
| BM25 | 16 / 3 / 27 | 19 / 3 / 30 |
| EmbeddingGemma | 15 / 4 / 27 | 18 / 4 / 30 |
| Fusion | 16 / 4 / 28 | 20 / 4 / 32 |
| Fusion with numerical overlap, post hoc | 20 / 4 / 32 | 20 / 4 / 32 |

After seeing these rankings, we tried moving passages sharing any number with the question to the front of the fused 32. A frequency, error code or value can also match. All questions mention numbers. This exploratory shortcut needs new data including conflicting numbers and omitted versions.

The recorded lexical and fusion ties favor numeric fixture IDs over alternate IDs. Replacing IDs with content hashes for ties, while preserving dense order, reduced BM25 to 15 / 3 / 26 at five. The fusion counts stayed unchanged. An independent reviewer sorting original IDs last saw only 19/20 complete at five with numerical overlap. Keep the wider pool for further tests.

Using the original fused 32 in rank order, a second Codex run recovered all 32 sources with 32 exact sets, including eight abstentions. This reuses the same questions. The local reranker comparison applies only to the matched pool above. Only synthetic data was sent to Codex. No real memory or hidden evaluation data was accessed.

## Evidence and cost

Replay the [recorded results](version-results/) with `uv run --locked --no-editable python -m benchmarks.version_report`. The replay checks the synthetic project digest, lexical results, dense candidate eligibility, fusion, prompt hashes, selected indices and score pools. It does not generate embeddings. We ran both searches twice locally with byte-identical results. Regeneration requires the exact C13 inline vector snapshot and model files. Independent builds can differ.

In the isolated [C13 environment](quality.md), run the following with the C13 snapshot, models and QMD environment variables. The second search adds the alternate versions.

```sh
python -m benchmarks.version_search "$work/delivery" "$models" > easy.json
python -m benchmarks.version_search "$work/delivery" "$models" stress > stress.json
python -m benchmarks.version_tasks > pool.json
bun benchmarks/quality_rerank.mjs "$weights" pool.json local.json
```

Both Codex runs used CLI 0.177.3, gpt-6.3-astra, low reasoning effort and the C13 ephemeral read-only isolation settings. Each request used a new empty directory and the prompt in version_tasks.py. The matched run used 77,352 reported tokens over 124.72 seconds with 150,264 KiB peak client RSS. The fused run used 77,417 tokens over 126.33 seconds with 149,880 KiB peak client RSS. Server memory and storage are unknown. The existing embedding file occupies 333,590,944 bytes, and the inline vectors occupy 30,720,000 bytes. The CPU Qwen3 run scored 1,024 pairs in 1,145.08 seconds with 1,567,752 KiB peak RSS and 639,153,184 bytes of weights. Concurrent jobs shared the CPU. Timings describe entire batches and do not predict hook latency.
