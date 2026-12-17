# Informal recall in 2.4

## Why a useful title disappeared

The 2.3.0 lexical search found a relevant title for an informal question. After rank fusion, the full lowercase prompt scored 0.4570 against the document. Capitalizing one word raised cosine similarity to 0.5038. The selection floor was 0.50. The short topic alone scored even lower but matched a literal substring. These scores are similarities, not probabilities.

The [query rewriting paper](https://arxiv.org/abs/2305.14283) studies a learned rewriter, and [QMD](https://github.com/tobi/qmd) retains the original query alongside expansions. Lore keeps the original selection and makes one additional lexical pass only if it would otherwise select nothing. A broad relaxation of the semantic floor could admit unrelated answers. Always reducing questions to a tool name also loses the aspect being asked about.

[The rewrite](../src/lore/rewrite.py) recognizes a limited set of English and Portuguese conversational openings. It folds case and accents, preserves the remaining phrase and looks for contiguous title words in eligible passages. An exact match wins over a possible missing interior letter in one alphabetic word of at least six letters. Ambiguous matches across notes are rejected. Explicit ticket codes bypass this path. At most one passage is added per empty scope, using the usual revision checks and byte limit. It requires no model call beyond the original search.

A title match can still be incidental. In a multi-section note, the first matching passage may omit a detail. Similar names, unsupported languages and unusual word order remain challenging. This path cannot repair a wrong nonempty selection or a timeout.

## Diagnosis and Codex

Run `lore recall 'context on Atlas' --models "$HOME/.cache/lore/models" --explain --project-only --json`. The explanation contains anonymous candidate positions, cosine scores, lexical membership and decisions. A title rescue can occur below the reported semantic threshold. With masked identifiers, scores describe the query without the codes. The context field still contains selected evidence. Treat it as sensitive. Use `--shared-only` to exclude private sources. Text mode sends the explanation to stderr.

The local v2 explanation does not inspect daemon history. Exit 0 with an empty result indicates a completed search. Timeout handling uses exit 4, which can also indicate an unavailable index. Check stderr for the cause. Invalid requests, service errors and conflicts return nonzero. The hook still returns no extra context on timeout or failure. Silence alone cannot identify the cause.

The [Codex skill](../src/lore/recall/SKILL.md) uses `lore codex-recall`. Two formulations of one question share a deadline and the second runs only after an empty first lookup. Both use the existing model directory, scope, workspace grant and 1,750-byte context budget. The command rechecks the grant before and after retrieval. The hook uses the same helper with the original prompt only. Skill selection is up to Codex and can also be requested with `$recall`. Shell permissions remain independent.

## Controlled comparison

The [workload](../benchmarks/informal.py) contains twenty tool decisions, two hundred operational distractors and 405 queries. A hit means the expected passage was among the first three selected. Every positive needs one passage. A negative return means at least one passage was selected for an unsupported question. The 150 negatives cover unsupported aspects of known tools (80 Portuguese, 60 English) and ten absent topics. The keyword control gets an oracle tool name including the correct spelling even for typos. The first two rows use 2.3.0.

| Method | Portuguese / 160 | English / 80 | Missing letter / 15 | Total / 255 | Negative returns / 150 |
|---|---:|---:|---:|---:|---:|
| Original question | 85 | 1 | 0 | 86 | 6 |
| Tool name alone | 160 | 80 | 15 | 255 | 140 |
| Lore 2.4 | 160 | 80 | 15 | 255 | 6 |
| QMD 2.9.0 searchLex | 0 | 0 | 0 | 0 | 0 |
| QMD 2.9.0 searchVector | 160 | 80 | 15 | 255 | 150 |

All six Lore negative returns were Portuguese. The QMD methods were tested independently without expansion or reranking. Lexical search returned no hits for these full questions. Separate single-term controls for Lore and PostgreSQL found the correct files. Raw vector search returned three candidates on every question. This comparison measures candidate selection, not answer quality or the full QMD agent workflow. See [earlier comparisons](../benchmarks/peers.md) for different workloads and competitors.

This is a development regression set. The templates were visible when implementing the rules. An initial rewrite missed 20 Portuguese questions containing “lembra da decisão”. The rule was refined on these examples. Separate regressions guard against conflating React with Preact. The observed rate does not establish general accuracy on unseen prompts. A local read-only check recovered the reported note for seven of seven prompts and rejected both unrelated controls. A warm installed hook repeated those results on a synthetic analogue. No private notes are included here.

## Reproduction

Use Linux with the native and v2 dependency groups, plus the verified EmbeddingGemma Q8 model. Run from a 2.4 checkout with the v2.3.0 tag present. Use the same Python interpreter for each run.

```bash
scratch=$(mktemp -d)
models="$HOME/.cache/lore/models"
git archive v2.3.0 src | tar -xf - -C "$scratch"
PYTHONPATH="$scratch/src" python3 benchmarks/informal.py "$models"
PYTHONPATH="$scratch/src" python3 benchmarks/informal.py "$models" --keyword
PYTHONPATH="$PWD/src" python3 benchmarks/informal.py "$models"
PYTHONPATH="$PWD/src" python3 benchmarks/informal.py "$scratch/peer" --export
cp benchmarks/informal_qmd.mjs "$scratch/peer/"
```

Run the [peer script](../benchmarks/informal_qmd.mjs) from the export directory with `@tobilu/qmd@2.9.0` available, Bun, `QMD_LLAMA_GPU=false`, `QMD_EMBED_PARALLELISM=1` and `QMD_EMBED_MODEL` pointing to the local GGUF. Use a disposable home. The recorded QMD run allowed Unix sockets only. Output arrays contain hit or false-return count, number of questions and number of passages up to rank three.

## Resource observations

Single CPU runs on a shared Linux host. Lore measured warm passage selection including query embedding and in-memory FTS5. QMD measured public store calls after indexing, using Bun 1.3.8. Startup, full daemon latency, network and Codex generation are outside these timings. Process peak RSS includes index construction. Both QMD methods shared one process, so the second peak is cumulative.

| Method | Median ms | p95 ms | Peak RSS KiB |
|---|---:|---:|---:|
| Lore 2.3.0 | 63.57 | 89.47 | 741932 |
| Oracle keyword | 45.31 | 62.95 | 741876 |
| Lore 2.4.0 | 63.75 | 89.48 | 742356 |
| QMD lexical | 0.38 | 0.60 | 1092284 |
| QMD vector | 55.27 | 72.38 | 1459912 |

The serialized Lore FAISS index measured 675,885 bytes in all three runs. The rewrite adds no persistent index or model. QMD's SQLite file measured 3,657,728 bytes plus a 4,247,752-byte write-ahead log at observation time. It includes other data, so these sizes cannot establish a total storage advantage. Timing differences between the Lore releases are too small to infer a performance change.
