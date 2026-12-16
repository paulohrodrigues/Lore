# Memory Workspaces · 2.1 plan

A developer wants frontend and backend projects to reuse one architecture decision, keep their own exceptions, and optionally use personal conventions. They should be able to restore shared notes from a single dedicated Git repository without changing application history.

## Decisions and evidence

- Reuse per-scope Markdown stores, file locks, validation, native indexes and reviewed Git sync. [LangGraph's memory namespaces](https://docs.langchain.com/oss/python/langgraph/persistence#memory-store) suggest explicit grouping by identity. Keep membership and grants in local user data, never in imported Markdown. No new service or dependency.
- Use one remote with [separate Git refs](https://git-scm.com/book/en/v2/Git-Internals-The-Refspec) instead of a shared working tree. This avoids merging unrelated projects or fetching every team's notes into a common index. Branches do not restrict repository readers. Use separate repositories for separate trust boundaries. Never publish private notes, credentials, grants or indexes as part of workspace sync.
- [Lost in the Middle](https://arxiv.org/abs/2307.03172) reports sensitivity to context position. Our hypothesis is that project-first retrieval protects specific decisions while filling remaining space with useful broader evidence. It is not proof of better recall. Compare against project-only retrieval, including unsupported questions, displacement, latency, disk and memory. Avoid tuning on the earlier deployment benchmark.

## Delivery and acceptance

Each gate requires independent read-only AI and architecture review. Ship one coherent release PR after all gates, local CI, installer and offline tests. Require green hosted checks before merge. Preserve v2.0 project-only behavior for users who do not join.

1. **W1 · Local membership and lifecycle.** Explicitly join one named workspace per initialized project, with separate opt-in for a single global store per OS profile. Inspect membership and paths, leave without deleting files, and reject silent reassignment. Use strict slugs, local path checks and fresh membership identifiers. Capture, inspect and invalidate broader shared notes explicitly. Existing capture, automatic writes, lexical search, consolidation and MCP stay project-only. Existing project storage strategies remain unchanged. Test two repositories, unrelated clients, invalid names and redirected paths.
2. **W2 · Dedicated remote.** For new project backups choose existing git-external storage. Bind each scope independently and explicitly to the same or separate destinations. Use refs under lore/workspaces/NAME/projects/PROJECT and lore/workspaces/NAME/shared plus lore/global. Require stable unique project labels inside a workspace. Reject mismatched namespace histories, stale approvals and destination changes. No automatic migration or rebinding of existing sync history. Keep the original lore/memory workflow intact. Test a local bare remote, isolation, conflict, preview, approval and restore under a second data root.
3. **W3 · Retrieval and Codex.** For joined projects, CLI recall and daemon-backed CLI use project, workspace, then optional global. Keep one budget and label inherited frames. Reuse each store's existing v1 or v2 retrieval with the requesting project's engine. Do not consult sibling project stores. Search only shared notes in broader scopes. Current project results have priority when space runs out. Recheck membership and source stability before returning. Codex requires an explicit additional grant tied to this membership. Old grants, leaving and rejoining cannot authorize new scopes. Test revocation, collisions, source changes, size limits, real models and the installed hook. Preserve the hook deadline and report cold or slow misses.
4. **W4 · Release.** Document setup, restore, trust boundaries, local-only preferences and rollback in both READMEs. Validate on temporary projects with no real data, measure performance and replay access checks. Run the full suite and independent final review. Record evidence and limitations in the checklist. Claude remains deferred.

## Gate clarifications before implementation

- Dedicated bindings deliberately use a structured project identity in sync.json that 2.0 rejects as a project mismatch. Keep the original file format for legacy destinations. Pin a namespace-specific marker in every commit, including empty roots. Bind review and resume tokens to membership and ref. On leave, retain local notes and destination bindings, disable workspace operations and reject old approvals even on rejoin. A different workspace cannot reuse a bound project branch. Test rollback guards, empty history substitution and equal project labels in different workspaces.
- Omitted daemon membership means project-only, including legacy requests. An additional Codex grant pins the full local membership, including global consent. A changed membership requires a fresh grant. Recheck after retrieval. Test rejoin, enabling global and in-flight revocation. Stop daemons before switching software versions.
- Within retrieved passages, an earlier scope wins for the same UUID, overlapping subject tags or equal normalized titles (ignore placeholder titles). No semantic contradiction detection is implied. Include explicit scope labels in the one ten-passage byte budget. Never displace packed project evidence. A stale or unavailable inherited store must not contribute evidence. Preserve project-only results when feasible, otherwise fail closed. The existing deadline still applies across the whole hook, so slow searches can produce no context. Test cross-scope questions, inherited-only facts and conflicting project overrides. Measure initial and warm latency, completeness, negative returns, displacement, RAM and disk on the same local workload before and after joining.

## W3 · Installed adapter smoke test

We compared the same six synthetic requests per cycle using the installed Codex adapter, a local daemon, v2 on CPU and a shared-only grant. Each arm used a fresh temporary Git project. Both had one shared project fact and a private decoy. The joined arm also had two workspace notes, a global preference and a conflicting global delay. The four supported questions asked for a project fact, a workspace-only fact and two combinations across scopes. The remaining two used unknown codes. Completeness required every expected sentence in the delivered context. The second cycle repeated the questions on the same daemon.

| Arm | Initial complete / 4 | Warm complete / 4 | Initial / warm project hits out of 3 | Initial / warm median ms | Data bytes |
|---|---:|---:|---:|---:|---:|
| Project only | 0 | 1 | 2 / 3 | 420 / 374 | 99,929 |
| Joined | 3 | 4 | 2 / 3 | 607 / 558 | 298,657 |

Both first requests failed during cold startup, taking 1,504 and 1,510 ms. Both arms returned no context on the unsupported requests and had no warm errors. No observed project displacement, private decoy or conflicting global value reached the hook. The local data size excludes model weights. Peak process RSS was 719,396 and 719,464 KiB respectively. These are single observations. The extra stores added useful information that the baseline could not access. This small functional test cannot estimate a population success rate or establish a ranking improvement. It invoked no online agent.

To reproduce after installing the native and v2 groups with a non-editable build, run the following from the Lore checkout on Linux with verified local models. The original run used Unix sockets only and one OpenBLAS thread. Each command creates disposable data.

```bash
.venv/bin/python -m benchmarks.workspace_trial baseline "$MODELS"
.venv/bin/python -m benchmarks.workspace_trial joined "$MODELS"
```
