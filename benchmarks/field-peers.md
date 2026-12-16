# C21 — Comparing field service retrieval

**Decision.** Retain v1 as the default. The experimental ranking led on complete evidence in this identifier-heavy sample. It missed the unsupported-return limit and lost coverage when repeated logs filled the candidate pool. Before considering a release, evaluate duplicate handling and attribute agreement on fresh projects, including questions without identifiers.

## What the comparison measures

We asked whether [C20](field-service.md) retained more usable evidence than off-the-shelf searches under the same delivery limits. The [frozen synthetic project](field_service.py) has 10,000 distinct texts and 300 English and Portuguese questions. Only 9,880 current shared notes enter peer indexes. No private, superseded or expired data, repository history or reserved portal examples went to other engines. The access filter runs before export, so this benchmark cannot assess peers' access controls.

Each query goes to the named search interface unchanged. We keep up to 50 ranked IDs and apply Lore's production packer with at most ten sources and 1,750 UTF-8 bytes, including framing. All passages have identical metadata widths, so a later source cannot fit once an earlier frame cannot fit even one byte. A hit requires the full eligible body and matching revision. A comparison needs both facts. A negative return means any nonempty context on one of the 100 unsupported questions. Search APIs often return nearest neighbors by design. A returned neighbor does not imply the downstream model made a false claim.

Lore rows reuse installed initial hook calls, including errors. Peer rows score successful searches without a deadline or agent-specific context policy. The scale study below also replays Lore's ranking without a deadline. Each supported question contains exactly one explicit identifier, a favorable setting for Lore. The labels and questions were already public. Results apply to these configurations and templates only.

## Direct comparison

| Search | All IDs in top 10 / 200 | Single / 100 | Comparison / 100 | Complete / 200 | Negative returns / 100 | Relevant full / delivered |
|---|---:|---:|---:|---:|---:|---:|
| Lore v1 initial | — | 60 | 4 | 64 (32%) | 63 | 81 / 1,097 |
| Lore experimental initial | — | 98 | 99 | 197 (98.5%) | 17 | 296 / 1,259 |
| ai-memory | 200 | 100 | 0 | 100 (50%) | 100 | 150 / 1,860 |
| Chroma | 189 | 99 | 60 | 159 (79.5%) | 100 | 239 / 1,873 |
| Mem0 | 190 | 100 | 60 | 160 (80%) | 100 | 240 / 1,875 |
| Mem0 + BM25 | 200 | 100 | 61 | 161 (80.5%) | 100 | 256 / 1,856 |
| Graphiti | 190 | 100 | 60 | 160 (80%) | 100 | 240 / 1,875 |
| QMD vector | 190 | 100 | 60 | 160 (80%) | 100 | 240 / 1,875 |

The initial Lore v1 run had 86 positive and 37 negative errors. The experimental run had three and two respectively. Neither received abstention credit for errors. Its warm repeat delivered 200/200 with 19 unsupported returns. Source precision in the initial experimental run was only 23.5%. A complete set of facts can still arrive surrounded by activity logs.

### Can other rankings benefit from the same selection policy?

For each peer, keep only exact identifier matches or first apply [MMR](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) at the frozen C20 weight 0.75 to the peer's own top 50, retaining up to 32 before checking the identifier. The same byte limit applies. These are exploratory combinations scored on the same labels. Results below show complete positives and unsupported returns.

| Source ranking | Identifier only | Diversity then identifier |
|---|---:|---:|
| ai-memory | 100 / 20 | 182 / 20 |
| Chroma | 168 / 12 | 185 / 11 |
| Mem0 | 169 / 12 | 186 / 11 |
| Mem0 + BM25 | 168 / 15 | 196 / 15 |
| Graphiti | 169 / 12 | 186 / 11 |
| QMD vector | 169 / 12 | 186 / 11 |

Both ai-memory and Mem0 with BM25 found all required IDs in the first ten for every supported question. The six most similar activity logs compete with the two facts. Reordering can be more valuable than a larger candidate pool. These combinations were evaluated only for evidence delivery. They did not run through Codex.

## Paired Codex answers

We reused the [C20 sampling rule and scorer](field_answers.py), testing 15 single questions, 15 comparisons and 15 negatives per arm. Each peer had 45 new ephemeral sessions with Codex CLI 0.177.3, gpt-6.3-astra and low reasoning effort. Prompt hashes, response values and exact supporting UUIDs are checked against complete delivered passages. Empty arrays earn credit only on negatives. The control and experimental hook answers are the original C20 recordings.

| Context | Correct and cited / 30 | Abstained / 15 negatives | Reported tokens |
|---|---:|---:|---:|
| None | 0 | 15 | 80,492 |
| Lore experimental initial | 27 | 15 | 99,258 |
| ai-memory | 15 | 15 | 109,893 |
| Chroma | 23 | 15 | 110,448 |
| Graphiti | 23 | 15 | 110,464 |
| Mem0 | 23 | 15 | 110,458 |
| Mem0 + BM25 | 23 | 15 | 110,311 |
| QMD vector | 23 | 15 | 110,454 |

The prompt explicitly requires abstention and synthetic identifiers make mismatches easier to detect. The three missed Lore answers coincide with startup failures. Only one sampled Lore negative received irrelevant context. The sample is small and the engine arms were run at different times.

## Resource observations

Search-only p50/p95 milliseconds were 3.6/15.1 for Chroma, 173/220 for Mem0, 397/620 for Mem0 with BM25 and 631/853 for Graphiti. These exclude encoding, packing, process startup and the agent. The corresponding build steps took 8.4, 92.8, 90.5 and 102.1 seconds. Graphiti used an in-memory store. The Chroma directory measured 41.2 MB. Mem0 data and history took about 84.8 MB per configuration. The ai-memory service run including preparation, migrations and CLI calls took 174 s, used 112.3 MB of local data and reported a 455.4 M memory peak. QMD took 16m55s for indexing, embedding and searching with a 57.8 MB SQLite footprint including sidecars. The model weights are excluded.

C20 reported 899/979 ms for the entire initial experimental hook. It includes encoding, integrity checks, packing and fresh processes. Concurrent CPU load, different persistence settings and incomplete memory accounting prevent a speed or memory ranking. Offline search used no generation tokens. Codex counts above cover entire sessions.

## Implementations

- [ai-memory 3.7.5](https://github.com/akitaonrails/ai-memory/releases/tag/v3.7.5) CLI search against its local HTTP service, project and workspace scoped. The Markdown paths contain only UUIDs.
- [QMD 2.9.0](https://github.com/tobi/qmd/blob/v2.9.0/src/llm.ts) SDK vector search with local EmbeddingGemma Q8, using QMD's own Markdown indexing. No expansion or generative reranker.
- [Chroma 1.5.9](https://docs.trychroma.com/docs/querying-collections/query-and-get) persistent collection with precomputed embeddings and default search settings.
- [Mem0 2.2.1](https://github.com/mem0ai/mem0/blob/main/mem0/memory/main.py) with local Qdrant client 1.20.1. Import existing facts using infer=False, search with default threshold, user filter and no reranker. The first installation lacks optional keyword search. A second clean index enables Qdrant BM25 via FastEmbed 0.10.0. Neither includes optional spaCy models. The local client logged a shutdown warning after writing results. We validated every returned ID.
- [Graphiti 0.32.1](https://github.com/getzep/graphiti/blob/main/graphiti_core/graphiti.py) native search with in-memory Relate 1.0.1. One edge per verbatim note connects the project to its UUID. Graph construction uses no answer labels. This measures retrieval over existing facts and says little about temporal reasoning, graph extraction or hosted Zep.
- [Letta](https://docs.letta.com/self-hosting) remains unscored. The inspected local Letta Code 0.34.12 memory CLI supports filesystem management and token counts. We found no equivalent ranked passage search there. An agent using file tools would require a separate protocol.

Chroma, Mem0 and Graphiti use the same normalized 768-dimensional EmbeddingGemma vectors. We checked the eligible UUID and body mapping against C20, regenerated the query matrix, and verified both exports byte for byte. Indexing and search ran in disposable Linux environments without external network access. The separate Codex sessions received only synthetic prompts.

## Sensitivity to corpus size

The same 300 questions run at each size. Figures show complete positives out of 200 followed by negative returns out of 100.

| Total notes | Exact vector | Chroma | Lore experimental ranking | Joint elapsed | Peak RSS KiB |
|---|---:|---:|---:|---:|---:|
| 1,000 | 196 / 100 | 196 / 100 | 200 / 17 | 5.77 s | 160,468 |
| 10,000 | 160 / 100 | 160 / 100 | 200 / 19 | 13.32 s | 233,640 |
| 100,000 | 96 / 100 | 96 / 100 | 101 / 19 | 94.60 s | 925,436 |

The 1,000-note subset retains all mode facts and two logs per eligible code. At 100,000, we append 90,000 copies of activity and station logs with distinct IDs. Only 10,000 texts are unique. This intentionally changes redundancy. It does not isolate corpus size. The joint process uses precomputed vectors, stable exact dot-product ranking, ephemeral Chroma and C20's OR BM25, fusion, MMR and identifier selection with a reusable lexical index. Construction order, exact search and timing differ from the installed hook. Chroma's approximate index can vary by run. Only these three methods were measured across sizes.

**Duplicate stress test.** Following [FAISS guidance on duplicates](https://github.com/facebookresearch/faiss/wiki/FAQ) and [result collapsing](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results), retain the highest ranked eligible ID per exact body after fusion and before diversity selection. On the paired 100,000-note replay the original top ten matched for every query. Complete positives rose from 101 to 131 with 19 negative returns in both. Duplicates can already consume slots before fusion. In this construction, collapsing before indexing in insertion order recovers the original 10,000-note fixture by definition. That observation provides no independent validation. A real implementation must retain distinct provenance and respect project, validity and access boundaries.

## Reproduction

From a checkout with installed Lore and native dependencies, replay the [rankings and replies](field-peers/) offline. The first line binds the fixture digest. Subsequent rows in question order contain zero-based positions in the generator's eligible list. Volume records store just the packer's first ten candidates per method. Codex reply files include prompt hashes, token counts, model IDs and final outputs.

```sh
.venv/bin/python -m benchmarks.field_peers
.venv/bin/python -m benchmarks.field_peers --scale
```

For new measurements, use a scratch checkout with new output paths. Do not overwrite the reference recordings. Use isolated HOME, XDG and working directories. Stage packages and models first and disable external networking during indexing and search. The [optional scripts](../scripts/field/) run outside CI. Set PYTHONPATH to the checkout root and use absolute paths to installed interpreters.

1. Run `python -m benchmarks.field_peers --export "$work"` from the checkout with a new existing scratch directory. This writes the 9,880 eligible Markdown files and questions.
2. Follow the [commerce setup](peers.md#reproduction) for ai-memory and QMD using that directory, retaining the collection name commerce. Query the full prompts with the first arm of [peer_ai.py](peer_ai.py) and run [dense.mjs](../scripts/field/dense.mjs) with Bun 1.3.8. Use separate fresh databases and the model hashes documented there.
3. To share the exact C20 document embeddings, prepare the [synthetic candidate snapshot](field-service.md#protocol). From the export directory run `python "$repo/scripts/field/encode.py" "$parent_of_field_candidate" "$models"` with the C20 environment. Use absolute paths. The script checks digests and the eligible UUID and text mapping. Our docs.npy and queries.npy SHA-256 hashes were `95189728bf506bd8d311206a8a2dbf0f9650130581787604b44e9e3c7bf924b9` and `61193a3b74c4a7589f7abce08b244b9c691e91a48ae406f22d6b9b4c31162ee6`. Snapshot order and CPU implementations can vary.
4. In Python 3.13 environments with the packages above, disable telemetry, set OPENBLAS_NUM_THREADS=1 and use an offline placeholder for SDKs requiring an OpenAI key during initialization. Run `vector.py chroma`, `vector.py mem0` and `graph.py` with the shared arrays and mapping. For the second Mem0 run use a new directory, preload Qdrant/bm25 into FASTEMBED_CACHE_PATH, enable HF_HUB_OFFLINE, and name its output mem0-bm25.json. No LLM extraction is used. Run `scale.py` separately for 1000, 10000 and 100000, then `scale.py 100000 --collapse`. Copy the resulting JSONL files to the scratch results directory.
5. In a fresh checkout with an empty benchmarks/field-peers output directory, run `python -m benchmarks.field_peers "$work" "$engine"` for each engine in [the scorer](field_peers.py). For optional online Codex sessions, run `python scripts/field/respond.py "$engine" "benchmarks/field-peers/$engine.json"` from that checkout. Check model identity before comparing any new results. The online step sends synthetic evidence to Codex.
