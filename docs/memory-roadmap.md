# From session decisions to reliable recall

Each row is a separate implementation, test, review and merge checkpoint in order.
Keep the Codex workload local and opt-in. Never publish user content, silently
replace evidence or claim to have recovered inaccessible turns. Use disposable
projects. Withhold private matches without a current project grant. Test failures,
revocation, concurrency and unrelated topics. Run the repository CI workflow
locally, request independent read-only review and require green hosted checks
before each merge. Record evidence and open limitations in the checklist.

| Step | Hypothesis and implementation | Acceptance experiment |
| --- | --- | --- |
| C33 Automatic capture | With explicit project opt-in and all access, guide Codex at session start to stage confirmed decisions as structured notes during work. Stop flushes only validated notes for that session through private batch capture. | No historiador invocation. Confirm two decisions, retry, reject secret, revoke, isolate sessions. No prompt, transcript or assistant output scraping. Measure agent compliance separately. |
| C34 Before compaction | Flush pending notes on PreCompact and preserve bounded recovery evidence across summaries. | Simulate missing Stop, repeated compactions, failed write and replay. Recover early non-Git decisions and report unsubmitted work as unknown. |
| C35 Coverage | Reconcile a scoped topic inventory against current records and pending notes. | Report per-topic existing, missing, unresolved, skipped and totals. Test invalidation, duplicates and zero denominator. |
| C36 Semantic duplicates | Supplement exact matching with local embedding similarity for review candidates. Keep uncertain and opposite statements distinct. | Compare paraphrases, negations and unrelated notes with exact baseline. No silent deletion or semantic overwrite. Measure model and CPU cost. |
| C37 Long sessions | Simulate hundreds of turns, lost hooks and repeated context resets across sessions and projects. | Check early, middle and late evidence, retention bounds, false writes and retry counts. Separate simulation from live use. |
| C38 Related recall | Expand strong matches through verifiable links within existing visibility and byte limits. | Compare complementary evidence against baseline, including cycles, expired records, hidden and unrelated material and empty queries. |
| C39 Decision evolution | Detect replacement candidates from changed choices and explicit references. Build revision-bound proposals. | Test changes, reversals, unrelated and stale inputs with provenance. Never auto-retire on similarity alone. |
| C40 Diagnostics | Explain missing evidence by stage with local, permission-aware, redacted diagnostics. | Distinguish denied, no evidence, budget, timeout, failure and emitted. Never infer model use. |
| C41 Git history | Explicitly inspect a bounded range of local commits for evidence and draft historical notes. | Verify hashes and reachability, skip sensitive messages, require explicit import, retry without duplicates. No remote fetch. |
| C42 Consolidation | Generate conservative merge proposals for redundant notes with retained provenance and revision checks. | Test equivalent, contradictory, cross-scope, stale and repeated inputs. Verify originals remain auditable. |
| C43 Continuous benchmark | Exercise capture, recall and joint success on deterministic development cases in CI. | Report denominators, misses, extra context, unanswerables and resource usage. Keep live model results separate from offline tests. |
| C44 Resource use | Profile warmup and idle costs. Reuse existing loading controls and tune model lifetime for infrequent projects. | Compare cold and warm latency, RSS and disk with the same evidence. Check expiry, reactivation and project isolation. |

Targets for representative workloads are 95% confirmed capture, 95% necessary
recall and 90% joint success. Report measured outcomes even below target.
A synthetic pass does not establish real-world performance.

## Evidence informing the experiments

- [Codex hooks](https://developers.openai.com/codex/hooks/) and [ai-memory](https://github.com/akitaonrails/ai-memory/blob/main/docs/usage.md) inform lifecycle events. Neither guarantees a complete transcript or that the agent followed instructions.
- [Mem0](https://docs.mem0.ai/core-concepts/memory-operations/add) and [Generative Agents](https://arxiv.org/abs/2304.03442) motivate separating extraction, comparison and synthesis. Lore keeps local provenance and explicit access.
- [Sentence-BERT](https://arxiv.org/abs/1908.10084) motivates cosine similarity. Similarity alone cannot establish equivalence, correctness or temporal order.
- [LongMemEval](https://arxiv.org/abs/2410.10813) motivates multi-session, update and abstention tests. Our development cases are independent of its published scores.
- [llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) informs resource experiments. Lore runs its own local daemon.

### C38 evidence

[HippoRAG](https://arxiv.org/abs/2405.14831) and [Graphiti](https://github.com/getzep/graphiti)
motivate graph traversal. Lore uses only explicit local source UUIDs. It appends
up to two first eligible sections after direct hits, without recursion or extra
embeddings. This avoids inferred edges and can miss evidence in later sections.
The original scope, revision, validity and packing checks apply to every hit.
