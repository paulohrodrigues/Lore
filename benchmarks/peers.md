# External retrieval comparison on the commerce development project

**Decision.** Keep v1. The most promising follow-up is to use QMD's vector search for individual clauses and Lore's explicit subject check. This development combination retained 187/200 complete positives with 6/100 negative returns. It has not passed independent evaluation. QMD's raw vector search supplied even more complete evidence but injected context for every unsupported question.

## All 300 development questions

| Engine or experiment | All required IDs in returned list / 200 | In top 10 / 200 | Complete in budget / 200 | Rate | Negative returns / 100 | Gained / lost vs v1 |
|---|---:|---:|---:|---:|---:|---:|
| Lore v1 | 198 | 189 | 186 | 93% | 100 | 0 / 0 |
| ai-memory CLI | 161 | 106 | 102 | 51% | 100 | 7 / 91 |
| ai-memory, entity only | 135 | 40 | 40 | 20% | 100 | 3 / 149 |
| QMD lexical | 0 | 0 | 0 | 0% | 0 | 0 / 186 |
| QMD lexical, entity only | 135 | 40 | 40 | 20% | 100 | 3 / 149 |
| QMD vector | 200 | 196 | 195 | 97.5% | 100 | 10 / 1 |
| QMD structured, lex + vec | 199 | 196 | 195 | 97.5% | 100 | 10 / 1 |
| Lore + ai-memory | 200 | 156 | 137 | 68.5% | 100 | 7 / 56 |
| 2× Lore + ai-memory | 198 | 166 | 154 | 77% | 100 | 4 / 36 |
| Lore + QMD vector | 200 | 196 | 193 | 96.5% | 100 | 8 / 1 |
| 2× Lore + QMD vector | 198 | 195 | 188 | 94% | 100 | 3 / 1 |

The QMD lexical results reflect whole questions with many words absent from the notes. The structured path returned exactly the vector top 20 in all 300 cases. QMD uses [EmbeddingGemma with distinct query and document formats](https://github.com/tobi/qmd/blob/v2.9.0/src/llm.ts). Model, formatting and index changed together, so the gain cannot be attributed to the model alone.

- Of 40 questions referencing a code, ai-memory completed 40, QMD vector 39 and Lore 37. This suggests a narrow identifier lookup experiment. Fusing ai-memory for every question moved too many useful results out of the context.
- Of 40 questions requiring two passages, QMD vector completed 36, Lore 31 and ai-memory 8. Compare complete evidence per question before increasing the number of candidates. Extra context can distract a reader, as [Lost in the Middle](https://arxiv.org/abs/2307.03172) illustrates in a different long-context setting.
- A score threshold alone was insufficient. On the same development labels, accept a vector result only above the 11th highest negative peak cosine (0.676429), or separately above the 11th highest negative gap between first and second scores (0.034304). Both retained 10 negative returns. Only 76 and 140 positives respectively remained complete. These are optimistic development cutoffs. We obtained scores in a second vector pass and verified identical ordered results for every query.

## Combining QMD with Lore's subject check

Reuse the [R04 parser](attribute.py), remove the subject and search separately for each question clause. For each clause take the first QMD vector hit containing the exact subject at word boundaries within the depth shown. Deduplicate by source ID. The gated columns additionally apply R04's BGE cosine floor of 0.40 and maximum distance from the best score of 0.115. These cutoffs do not transfer well between models.

| Depth per clause | Complete / 200 | Negative returns / 100 | Gated complete / 200 | Gated negative returns / 100 |
|---|---:|---:|---:|---:|
| 20 | 156 | 2 | 115 | 2 |
| 30 | 187 | 6 | 131 | 2 |
| 50 | 190 | 16 | 132 | 2 |
| 100 | 192 | 33 | 133 | 2 |

Only 40 distinct clauses occur. We queried each once to depth 100 and replayed prefixes. Requiring the selected IDs also to appear in the original question's vector top 5, 10, 20 or 50 did not improve coverage at the target negative rate. The scorer prints these additional checks. At depth 30 alone the policy gained 13 positives and lost 12 relative to Lore. Descriptive Wilson 95% intervals are 89.2–96.2% for coverage and 2.8–12.5% for negative returns. Shared templates, repeated entities and parameter selection on the same labels limit inference.

**Next check-in.** Evaluate the model and formatting separately. Freeze the depth-30 variant before running it in an isolated Lore hook against a new project with varied numbers of notes per topic, multilingual aliases, unsupported clauses and questions without explicit subjects. Test revocation, expiry and changes between ranking and delivery. Require the [existing release criteria](../docs/retrieval-90.md), including the 1.2 s deadline. The fixed rank cutoff may depend on topic frequency. The previous infrastructure set has been used and cannot confirm this policy.

## Default QMD hybrid path on a matched subset

The more expensive default search ran on 45 questions selected before running it. All rows below use exactly those questions. This subset belongs to the same development project and is too small for a general comparison. We also replayed each external ranking and v1 through the production packer end to end and obtained identical complete and negative counts to the frame replay.

| Method | Top 10 / 30 | Complete in budget / 30 | Rate | Negative returns / 15 |
|---|---:|---:|---:|---:|
| Lore v1 | 26 | 26 | 86.7% | 15 |
| ai-memory CLI | 19 | 19 | 63.3% | 15 |
| QMD vector | 29 | 29 | 96.7% | 15 |
| QMD default hybrid | 28 | 27 | 90% | 15 |
| QMD clauses + Lore subject check, depth 30 | 28 | 28 | 93.3% | 2 |

This single run provides no evidence of a coverage gain from adding expansion and reranking over plain vector search. Their individual effects were not isolated.

## Scope

The [generator](evidence.py) produces 10,000 distinct notes. Only 9,910 active shared notes entered the search indexes. The export omits 25 private, 25 expired and 40 superseded notes before ingestion. All engines searched the same single-section text with a neutral heading and synthetic UUID. The question set contains 200 answerable questions, including 40 requiring two sources, and 100 without authorized answers. It mixes English and Portuguese prompts over English notes. All prompts start with an explicit entity or code and a colon. An entity-only query uses exactly that prefix, without consulting labels.

This measures retrieval on one structured development task. It cannot rank the tools for general use, evaluate their permission systems or estimate agent answer accuracy. None received a real project. The local runs used Linux CPU, isolated scratch storage and blocked external networking during inference. Only ai-memory needed a private loopback network for its own server. No hook deadline applies here. For the deployment decision see the separate [independent hook and Codex experiment](confirmation.md).

## Measurement

Each engine returns ordered source IDs. Every positive gets one vote only if **all** required sources are present. We count the full returned list, its first ten results and the complete passages that fit in Lore's 1,750 UTF-8 bytes. A partially delivered passage gets no credit. We also count unsupported questions with any context, even if the text is related. That is a cost for automatic injection. Interactive search may intentionally favor showing suggestions.

The [scorer](peers.py) builds each synthetic frame with the production packer and checks its revision and exact text. Equal overhead and unescaped text allow replay up to the first partial passage. That cut leaves less than one character of space or too little for any header. The external tools did not generate Lore frames themselves. Every source fits by itself. Gained and lost count paired changes in complete positives against Lore v1.

- **Lore v1** runs [recall](../src/lore/recall.py) with the frozen BGE-M3 FP32 model, shared scope and the benchmark date. It returns up to 50 candidates.
- **[ai-memory v3.7.5](https://github.com/akitaonrails/ai-memory/releases/tag/v3.7.5)** uses the CLI search with a limit of 50. Its [FTS query preparation](https://github.com/akitaonrails/ai-memory/blob/v3.7.5/crates/ai-memory-store/src/fts_query.rs) supports OR across ordinary terms and stopword removal. Syntax affects parsing. This run does not evaluate graph traversal or a separate vector configuration.
- **[QMD v2.9.0](https://github.com/tobi/qmd/blob/v2.9.0/src/store.ts)** uses the SDK. Lexical search requires the positive terms together. Lexical and dense searches request 50 hits. Structured search supplies the unmodified question as both lex and vec, with no expansion or reranking. It requests 50 but each branch fetches at most 20. The default hybrid search uses a lexical probe, conditional query expansion, rank fusion and neural reranking with a final limit of ten. We restrict that more expensive path to the [fixed sample rule](confirmation_answers.py), the first six questions per positive category and five per negative category. Results on these 45 questions must be compared within the sample.
- **Combinations** are our own offline tests. They [fuse](windows.py) Lore's output with either ai-memory CLI or QMD vector hits using reciprocal rank fusion with k=60, capped at 50. We try equal weights and double weight on Lore, inspired by QMD's extra weight on original queries. This does not reproduce its entire ranking formula.

## Reproduction

Run from the repository with the native dependencies and verified Lore model files installed. The [recorded rankings](peer-results.jsonl) contain a header with a project digest, 40 lines of clause hits with cosine scores, and one line per prompt in generator order including the two highest vector scores. Source indices are zero-based positions in the eligible notes. Replay requires neither external engine nor a model.

```sh
.venv/bin/python -m benchmarks.peers
```

For a fresh run use a new temporary directory, isolated HOME and XDG paths, and no existing workspaces. Download dependencies first. Disable external networking for evaluation. Keep the SDK, model binaries, generated notes and databases outside the repository.

```sh
work=$(mktemp -d)
.venv/bin/python -m benchmarks.peers --export "$work"
.venv/bin/python -m benchmarks.peer_lore "$work" "$models"
cp benchmarks/peer_ai.py benchmarks/peer_qmd.mjs "$work/"
```

1. In the export directory, initialize the Linux x86_64 ai-memory release with a fresh AI_MEMORY_DATA_DIR. Under its wiki create a workspace UUID directory and a nested project UUID directory. Use the scope manifests below, copy the exported notes directory under the project, and run `./ai-memory reindex`. Check for 9,910 pages. Run `./ai-memory serve --transport http --no-watcher` in the same isolated environment. Let migrations finish, restart if required, verify `./ai-memory healthcheck`, run `python3 peer_ai.py` and stop the server.
2. Install `npm install --ignore-scripts @tobilu/qmd@2.9.0` in the export directory. Use Bun 1.3.8 with QMD_LLAMA_GPU=false and QMD_EMBED_PARALLELISM=1. Set QMD_EMBED_MODEL, QMD_RERANK_MODEL and QMD_GENERATE_MODEL to the absolute paths of the three local files listed below. Run `bun peer_qmd.mjs`. The script consolidates the separate indexing and ranking invocations used for this run. Expansion, ties and model backends can vary.
3. Back in the repository, run `.venv/bin/python -m benchmarks.peers --collect "$work" --results "$work/fresh.jsonl"`. A fresh file is required. Compare counts and inspect paired changes before interpreting a difference.

Workspace and project `_meta.md` files respectively

```yaml
---
workspace: default
type: Scope Manifest
---
```

```yaml
---
project: commerce
type: Scope Manifest
---
```

Verified SHA-256 digests

```text
e9579b045c90376efa853b06ee4619894d428e2bde7f09e83af898651356d77a  ai-memory-linux-x86_64.tar.gz
b5ce9d77a3fc4b3b39ccb5643c36777911cc4eb46a66962eadfa3f5f60490d63  embeddinggemma-300M-Q8_0.gguf
22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48  qwen3-reranker-0.6b-q8_0.gguf
000dfb1c06efa6a049e9f64ba921c3740e2454f62abab6fa10e77bd30bb2bcc0  qmd-query-expansion-1.7B-q4_k_m.gguf
```
