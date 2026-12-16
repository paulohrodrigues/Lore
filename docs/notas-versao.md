# Lore 2.2.0 · Guided initialization

Use [guided initialization](guide.md#guided-initialization) with `lore init -i`, or set the single-project destination directly with `lore init --project api --remote https://github.com/OWNER/api-memories.git`. Plain init stays non-interactive. Binding is local and does not contact the destination. For multi-project workspace sync leave the destination blank.

Remote validation now also rejects invalid hostnames, malformed ports, control characters and backslashes in HTTPS addresses. Existing bindings are preserved. No Markdown or index migration is required.

---

# Lore 2.1.0 · Memory Workspaces

[Choose storage at initialization](../README.md#choose-storage-at-init). Use the application's orphan branch, an external repository or local storage. To keep several projects in one dedicated remote, initialize each with git-external and bind separate project and workspace branches. Existing destinations are preserved. Private project Markdown stays outside Git sync.

[Join a workspace](guide.md#memory-workspaces) for project-first recall with optional global preferences. Codex needs a new explicit workspace grant. Existing project grants, lexical search and MCP keep their original scope. Stop daemons before upgrade or rollback. On downgrade, 2.0 cannot sync dedicated bindings. There is no automatic data migration.

The [offline adapter smoke test](memory-workspaces.md#w3--installed-adapter-smoke-test) covered a small synthetic example. Cold starts can miss context and additional scopes cost time and disk. Scope precedence uses exact IDs, titles and subject tags among retrieved passages. It does not resolve arbitrary contradictions. Repository access spans all branches. Native Git tests used local bare remotes. HTTPS publication and Claude remain unverified.

---

# Lore 2.0.0

Stable scope covers Linux x86-64, Python 3.12, local Markdown memory and the Codex hook. The [deployment evaluation](../benchmarks/deployment.md) passed the complete-evidence target with 192/200 questions and 28/30 correct cited answers in the paired sample. The figures describe Alpha 2. The stable build retains its ranking and raises the physical batch limit to support longer input. The evidence is synthetic. Two supported requests and one negative case had operational errors. Warm p95 was 946 ms.

[Install both engines and select v2 per project](guide.md#managed-installation). Existing projects retain their engine and permissions. V1 remains available for rollback. No schema migration is necessary. The installer targets a trusted source checkout. Claude, other operating systems, arbitrary real-world workloads and HTTPS Git publication remain outside this validation.

---

# Lore v2 Alpha 2

Package `2.0.0a2` adds [per-project engine selection](guide.md#enable-v2) for recall and Codex. The default remains v1. No memory migration is required. The installer now detects the managed Python directory outside CI.

The hypothesis is that scoping exact identifiers and collapsing identical eligible sections before ranking preserves room for complementary facts. V2 combines [QMD-style model prompts](https://github.com/tobi/qmd/blob/v2.9.0/src/llm.ts), [duplicate handling](https://github.com/facebookresearch/faiss/wiki/FAQ), [reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion) and [maximal marginal relevance](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf). The local Python backend, similarity thresholds and lexical overlap heuristic differ from the research prototype. Exact identifiers can exclude related notes without the code. Long sections can exceed embedding or delivery limits. Natural queries scan eligible sections and build a temporary text index.

Alpha 1 measurements do not establish installed v2 quality. Run historical daemon patch experiments from the Alpha 1 tag. The archived daemon fixture preserves source verification for those experiments.

---

# Lore v2.0.0-alpha.1

**V2 Alpha 1** establishes the starting point for the next retrieval engine. The Git tag is `v2.0.0-alpha.1`. Python package metadata and `lore --version` use `2.0.0a1`. Use the [reviewed checkout and Linux installer](guide.md#managed-installation). This project does not distribute Lore through PyPI.

## What shipped in Alpha 1

The installed CLI, daemon and Codex hook keep the v1 retrieval policy with BGE-M3 and exact FAISS search. Markdown stays at schema version 1. This release changes the package version and records the research baseline. It requires no memory migration, changes no permissions and introduces no new model download. The experimental engine is available in the repository's isolated benchmark environment only. There is no runtime switch yet.

- Capture private notes explicitly, search text and inspect Markdown history. The managed installer uses pinned dependencies and supports rollback.
- [Codex](decisoes/codex.md) can retrieve authorized context and propose a local write. [MCP](mcp.md) uses separate authorization over stdio.
- [Consolidation](consolidacao.md) requires review and keeps an audit trail. [Git sync](sincronizacao.md) publishes selected shared revisions explicitly. Removing a note cannot retract a previous disclosure.

Stop project daemons before [updating or rolling back](guide.md#update-rollback-and-removal). Rollback changes installed software only. It leaves project memories and the shared branch intact.

## Frozen retrieval baseline

[PR #45](https://github.com/paulohrodrigues/Lore/pull/45) at `b521a2beccd3d38daec5791c7520d5b9ad4a58a4` is the reference for Alpha 1. Preserve the [candidate hashes](../benchmarks/field-manifest.json), fixture digest and recorded outputs when testing later candidates.

The [installed synthetic trial](../benchmarks/field-service.md) combined local EmbeddingGemma, BM25, reciprocal rank fusion, diversity selection and a single identifier check. It delivered complete evidence on 197/200 supported initial requests. Only 81/100 unsupported requests received a valid empty response. Another 17 received unrelated evidence and two failed. Warm p95 was 936 ms. The fixture uses one neutral section per note and one explicit identifier per question.

The [peer and scale comparison](../benchmarks/field-peers.md) found that repeated logs reduced coverage to 101/200 on 100,000 records containing 10,000 distinct texts. The exploratory duplicate filter recovered 30 questions. The [earlier 77% result](../benchmarks/confirmation.md) applies to a different candidate and corpus.

From the checkout, replay the baseline offline after installing the native dependencies.

```sh
uv sync --locked --no-editable --group native
.venv/bin/lore --version
.venv/bin/python -m benchmarks.field_report
.venv/bin/python -m benchmarks.field_answers
.venv/bin/python -m benchmarks.field_peers
.venv/bin/python -m benchmarks.field_peers --scale
```

## Compatibility and limits

| Component | Linux x86-64 | macOS 15 and Windows |
|---|---|---|
| Native installation, FTS5, ONNX and FAISS | CI | CI |
| Managed installer, rollback and removal | Local trial | Unverified |
| CLI and full offline scenario | Tested | Unverified |
| Daemon, hook and Codex | Synthetic trials | Linux-specific IPC |
| Git and MCP | Local Git remote and stdio | End-to-end validation pending |

The Alpha 1 roadmap called for local project trials and independent label review. See the 2.0.0 results above for the actual scope. General resistance to malicious instructions in notes and publication over HTTPS remain unverified. See the [implementation plan](plano-implementacao.md#v2-alpha) for the integration sequence.

## Proposed second agent contract

Claude Code testing remains deferred. The proposal follows its [hooks](https://code.claude.com/docs/en/hooks) and [skills](https://code.claude.com/docs/en/skills).

- Require separate per-project permission, disabled by default and independent of Codex and MCP.
- Preserve existing settings. Install `/historiador` and `/consolidar` with `disable-model-invocation: true`. Reuse JSON proposals and explicit CLI review.
- On `UserPromptSubmit`, verify the event directory and use authorized retrieval. Treat notes as untrusted data. Return only delimited additional context. Continue within two seconds even on failure. Never log prompts.
- Repeat the C2 session pair in a temporary environment with access disabled, granted and revoked. Compare citations, decision validity and cost. Include hostile instructions and same-name projects. Check reinstallation and selective removal.
