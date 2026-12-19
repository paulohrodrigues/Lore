# First-turn delivery on Linux

## Upgrade and check the next session

1. Run `lore stop` in each active project. A running daemon from 2.4 cannot handle the new warmup request.
2. Run `lore update` for the managed installation, then `lore install codex` for each Codex profile. Existing grants remain unchanged. Custom hook entries are preserved. If you customized the old command, inspect the list for duplicates.
3. Review and trust both Lore commands under `/hooks`. [Codex ties trust to the exact definition](https://developers.openai.com/codex/hooks/). The prompt handler's timeout changed and the startup handler is new. Lore never approves hooks. Open a new session in the initialized project.
4. Ask about a known decision, then run `lore hook-status` in the same project. Compare UTC timestamps with the turn. Revoke future hook access with `lore agent-access codex off`. Revocation cannot remove context already delivered to a session.

## Interpreting the result

The command shows the last recorded SessionStart and UserPromptSubmit for the project, across sessions and profiles. Each file is replaced atomically. Concurrent sessions can overwrite each other's status. A missing record, or an old timestamp, cannot distinguish an untrusted hook from a process killed before it could write. Reporting is best effort. A failed diagnostic write does not block evidence delivery.

| Outcome | Meaning |
|---|---|
| ready | The selected engine was loaded and the authorized startup handler prepared the guidance. |
| emitted | Lore prepared an evidence response. This cannot confirm that Codex received it or used it in an answer. |
| empty | The authorized search returned no context. Try a specific topic with `$recall`. |
| denied | No valid grant remained for the lookup. Check the project and current authorization. |
| timeout | A lookup, lock or connection exceeded its budget. Check `lore status` and retry. |
| error | The integration could not complete. Check `lore doctor --installation`, the model directory and daemon version. |
| too_long | The prompt exceeded 2,048 characters. Use a shorter focused request. |

Each record contains UTC time, duration in milliseconds, outcome, initial engine state and a retry flag. Timing excludes Python startup and Codex processing. No prompts, search results, file names, exception strings or memory IDs are recorded. Timestamps still reveal activity. The two files stay in the local project data directory outside the shared notes. They are separate from any Codex transcript.

## Design

[ai-memory's Codex integration](https://github.com/akitaonrails/ai-memory/blob/main/docs/desktop/codex-desktop.md) uses startup and prompt events. [MemGPT](https://arxiv.org/abs/2310.08560) explores agent-directed movement between context and external memory. Lore uses the existing local service and an explicit recall tool. Neither source establishes delivery rates for Lore.

SessionStart checks the grant and loads only the selected engine. It does not query the index or send any note. An authorized session receives a short instruction to use the scoped recall tool if evidence about prior decisions is missing. This instruction cannot force tool use. Actual retrieval rechecks the current grant, project path and workspace membership. The hook never automatically saves a decision.

UserPromptSubmit works independently if startup was skipped or the daemon expired. The internal budget is five seconds. A loaded engine can still need a fresh index. Prompt retrieval now retains the remaining five-second budget even when warm. The process timer has a 0.3 second margin. Codex has a seven-second outer timeout including interpreter startup. A connection refusal, reset or broken pipe can trigger one retry with the same deadline and grant. Empty searches, model errors and expired requests do not trigger a broader search. The original 1,750-byte evidence cap applies. Failure leaves the prompt usable. The daemon may finish loading after a timeout and normally exits after five idle minutes.

## Local checks

A synthetic private note in an isolated project identified Lore as persistent project memory. The prompt was “vc tem o contexto sobre questao do lore?”. The v2 model was already on disk and the project index prepared. Each cold run stopped the project daemon first. The wall times below include the hook subprocess. The delayed run held the daemon start lock for 1.8 seconds. The initial release comparison used the same Linux machine and model. These small checks cannot establish a production failure rate or the cause of any historical miss.

| Path | 2.4.0 | 2.5.0 |
|---|---|---|
| Cold prompt without startup | 2/3 emitted, median 1.50 s | 3/3 emitted, median 1.48 s |
| Warm follow-up | 3/3 emitted, median 0.32 s | 3/3 emitted, median 0.34 s |
| Delayed daemon start | 0/1 emitted | 1/1 emitted in 3.06 s |
| Startup followed by prompt | No startup handler | 3/3 emitted, median 1.31 s startup and 0.40 s prompt |

In a second run with concurrent test load the cold prompt succeeded 3/3 and the delayed request succeeded in 3.09 seconds. Starting both events concurrently delivered 3/3 prompts. The service used about 699 MiB resident on either release with EmbeddingGemma. Warming pays that cost immediately even if the user never asks a question. Each project can have its own daemon. The two status payloads together were about 210 bytes before filesystem overhead. No additional model or vector index was needed.

A separate Codex CLI 0.178.0 test used a disposable profile containing only the inspected Lore hooks, read-only shell sandbox and a loopback Responses API recorder. The test invocation allowed those hooks without saving trust. Each session started with a stopped daemon. The first outbound model request contained the synthetic note in 3/3 runs with all access. Shared-only access sent the fixed instruction and no private evidence. Disabled access sent neither. This checks the Codex request boundary. The recorder did not run a language model, evaluate an answer or verify the user's trust settings.

For a local repeat, use a disposable profile with the managed installer and a synthetic note. Follow the upgrade steps above. Stop the service before each first prompt. Compare `lore hook-status` after startup and after submitting the prompt. Repeat with shared-only and disabled access. Automated lifecycle and fault tests are in [test_hook_delivery.py](../tests/test_hook_delivery.py) and [test_daemon.py](../tests/test_daemon.py).
