# Lore operator guide

[Quick start](../README.md) · [Installation](#managed-installation) · [Consolidation](#review-and-consolidate) · [Git sync](#share-with-git) · [MCP](#connect-an-mcp-client) · [Compatibility](#compatibility)

## Managed installation

**Do not run `pip install lore`.** The [PyPI name](https://pypi.org/project/lore/) belongs to another project. Use a reviewed Lore checkout. Inspect [the installer](../scripts/manage.py) and [lockfile](../uv.lock) first. The Linux release uses Python 3.12 and uv 0.10.9 without sudo.

### Guided installation

Use the [three steps in the README](../README.md#quick-start) with the default Linux paths. The [shell installer](../install.sh) trusts this repository's versioned GitHub tag over HTTPS and your Git configuration. Review the script before piping it to a shell. You can also save the script from the release, inspect it and run `sh install.sh`. Use `sh install.sh --v1` for a new installation without the v2 build. The script uses Git, curl, tar and standard GNU utilities. It checks the SHA-256 of the temporary uv binary if uv 0.10.9 is unavailable. It installs Python 3.12 through uv, stages a locked build in `~/.local/opt/lore` and links `~/.local/bin/lore` to the current launcher. It never edits your shell profile.

Run `lore setup` with that launcher. Choose v2 (EmbeddingGemma Q8, about 334 MB) or v1 (BGE-M3, about 2.3 GB). Setup downloads or verifies only the chosen model in `~/.cache/lore/models`. Rerun setup to add the other model or change the default for guided initialization. Declining Codex installation leaves any existing integration in place. Setup does not grant project access.

Run bare `lore init` with terminal input and output after setup. Choose storage, provide the same storage and label on repeat runs and review the access prompt. A previously configured engine takes priority. Preparation precedes new access grants. If it fails, the storage association remains and you can retry after repairing the cache. Blank access preserves any existing grants. Explicit choices replace the project grant without workspace inheritance. Explicit init flags and scripted calls retain the storage-only workflow. For those, follow the manual engine and authorization instructions below.

Run `lore doctor --installation` anywhere to verify the release, launcher on PATH and selected model. Before setup, `setup_required` is true. Plain `lore doctor` checks the current project’s text index and reports the selected engine and its expected model. Guided init prepares both the text and vector indexes. A later change to notes can make the text index stale. Run `lore rebuild` to refresh it. Stop project daemons with `lore stop` before upgrading or removing Lore. Run `lore update` to check GitHub for a newer stable release and install it with the current backend support. A failed build leaves the active release in place. To upgrade from 2.2 or add v2 to a v1 build, use a reviewed 2.3.0 checkout with uv 0.10.9 and Python 3.12.

```bash
python3 scripts/manage.py update --prefix "$HOME/.local/opt/lore" --v2
export PATH="$HOME/.local/opt/lore/current:$PATH"
lore setup
```

Use `lore uninstall codex` to remove just the integration. Before removing Lore, revoke grants separately in each project if desired (see below). Confirm `lore uninstall` to remove the current Codex profile's integration, managed releases, setup preference and matching launcher link. Other profiles, models, memories, project permissions and uv caches remain. A future installation can reuse retained grants. Use the manual workflow below for custom prefixes.

### Manual installation

Choose a dedicated private prefix separate from your models and notes. The optional `--models` argument downloads and verifies BGE-M3 and, with `--v2`, EmbeddingGemma. Review the [model terms](https://huggingface.co/ggml-org/embeddinggemma-300M-GGUF) first. Omit it to prepare the environment alone.

```bash
PREFIX="$HOME/.local/opt/lore"
MODELS="$HOME/.cache/lore/models"
python3 scripts/manage.py install --prefix "$PREFIX" --models "$MODELS" --v2
export PATH="$PREFIX/current:$PATH"
lore --version
```

Keep `current/lore` as the stable launcher across updates. Repeating installation verifies the active version. A changed checkout needs an update. [Authorize Codex separately](../README.md#codex-on-linux) in each project.

### Enable v2

The recommended command above installs both engines. Omit `--v2` for a v1-only installation. For an existing installation stop project daemons and run `python3 scripts/manage.py update --prefix "$PREFIX" --models "$MODELS" --v2`. The optional native backend can require CMake and a C++ compiler. With `--models`, this also provisions the pinned EmbeddingGemma Q8 GGUF alongside BGE-M3. Review the [model terms](https://huggingface.co/ggml-org/embeddinggemma-300M-GGUF) before downloading. Offline installation requires the cached build and both verified models. Subsequent updates retain backend support.

Unconfigured projects use v1 for compatibility. In each initialized project using that model directory, run the following commands before a Codex session.

```bash
lore config set retrieval.engine v2
lore prepare --models "$MODELS"
lore config get retrieval.engine
```

Index preparation may take minutes for large projects. Model or index errors can leave the hook empty. To revert, set `retrieval.engine` to `v1` and repeat preparation, including before rolling back to a generation without v2 support. Neither setting grants agent access. Existing Codex grants must point at the prepared model directory. The separate lexical search command is unchanged.

### Update, rollback and removal

Stop the daemon in each project with `lore stop`. Run the update from the new reviewed checkout. Offline operation requires managed Python, the uv dependency cache and previously downloaded models.

```bash
python3 scripts/manage.py update --prefix "$PREFIX" --models "$MODELS" --offline
```

The installer checks the new package files against the checkout before switching. A failed preparation leaves the current installation active. To restore the previous generation, run `python3 scripts/manage.py rollback --prefix "$PREFIX"`. Rollback switches software only. It cannot restore changed notes or published Git history. The current Markdown schema remains v1. Migration between schema versions has not been tested.

To remove Lore, revoke project grants with `lore agent-access codex off` and `lore mcp-access off`, then run `lore stop` in each project. If you installed the Codex integration, run the first command below in that profile. The second removes managed generations. Models, uv caches, project settings and memories remain.

```bash
lore uninstall codex
python3 scripts/manage.py uninstall --prefix "$PREFIX"
```

The installation manifest at `current/release.json` records package versions, license declarations and SHA-256 digests for the lockfile, launcher and package files. Local hashes depend on a trusted checkout. [Model artifacts](../src/lore/models.json) use separate hashes. These checks do not establish binary redistribution rights.

## Review and consolidate

Run `lore consolidate` in an initialized project to select up to 12 current private notes. Use `--shared` for a separate shared batch. Output includes titles, IDs, revisions and a count of distinct sources. Titles may contain personal data. The CLI does not send the batch to an external service.

Each new revision seeds a group. Lore adds notes in the same scope that share a tag or have Jaccard similarity of at least 0.2 over words and tags. It examines up to 1,024 characters per note. It follows internal references including superseded ones and deduplicates external references by normalized text. Different references can describe the same evidence. Verify independence manually.

Prepare a JSON proposal outside the repository. To involve Codex, install the integration and explicitly invoke `$consolidar`. Supply only the batch and passages you authorize it to process. Review the proposal, sources and diff locally. For example, a planned migration with no evidence of execution can be recorded as follows. Replace the project and base mapping with the actual CLI output.

```json
{
  "project": "loja",
  "operation": "noop",
  "base": {"550e8400-e29b-41d4-a716-446655440000": "revision returned by the CLI"},
  "retire": [],
  "reason": "Migration planned, implementation unconfirmed"
}
```

| Operation | Effect |
|---|---|
| `noop` | Records the assessment without changing notes |
| `create` | Creates a synthesis referencing the batch |
| `merge` | Replaces at least two notes from `retire` with a synthesis |
| `replace` | Replaces one note in `retire` using another source in the batch |
| `dispute` | Removes the specified notes from current search results |

Use `title` and `text` only for operations that create a note. The CLI checks references and revisions. A human reviewer decides whether the evidence supports the proposal.

1. Preview with `lore consolidate --proposal "$PROPOSAL"`, where PROPOSAL is the path to the JSON file.
2. Reject unsupported claims with `lore consolidate --proposal "$PROPOSAL" --reject`. Rejection leaves revisions available for future review.
3. To approve instead, set REVIEW to the preview value and run `lore consolidate --proposal "$PROPOSAL" --approve "$REVIEW"`. Add `--shared` to each command for a shared batch. The review ID binds the time, project, sources and proposal for 24 hours. Approval does not publish to Git.

Audit records and previous revisions stay in the project's private directory. An interrupted operation blocks reads. Run `lore consolidate --resume`. If a source changed, preserve the files and reconcile manually before resuming. The CLI rebuilds the text index. Vector snapshots reconcile on the next query.

## Guided initialization

Run `lore init -i` in an application repository. Choose 1 for a separate Git branch, 2 for a dedicated Git repository or 3 for an unversioned directory. The external option accepts an optional single-project destination. Terminal input for that field is hidden. Do not include credentials in command arguments or piped input. Leave it blank to defer binding, including for dedicated workspace branches. A blank label keeps the current project name or defaults to the repository directory name. Supplied flags skip the corresponding prompts. Cancel before the last answer to exit without creating an association. Prompts go to stderr so `--json` remains machine-readable.

For automation use `lore init --project api --remote https://github.com/OWNER/api-memories.git --json`. The remote implies `git-external` unless you explicitly choose `git-orphan`. Local storage rejects `--remote`. The returned JSON includes `remote` when binding a destination. Lore saves the same binding as `lore sync --remote` in local user data. It leaves application Git remotes unchanged. Repeating the same binding is safe. Changing an existing destination or storage mode is refused.

Use a trusted absolute Git repository path or a credential-free HTTPS URL without query parameters, fragments or whitespace. Initialization validates the address locally. Use [single-project sync](#share-with-git) to fetch or publish separately. If a local write fails after storage initialization, retry with the same options. For a multi-project remote, skip the single-project destination and use the following workflow.

## Memory Workspaces

Use [the storage selector](../README.md#choose-storage-at-init) before initializing a real repository. The default `git-orphan` keeps the memory history in your application's Git repository. `git-external` creates a separate local Git repository. Omit `--remote` for workspaces. `local` keeps an unversioned project directory. All three support reading workspace decisions after explicit enrollment. Only `git-external` supports the dedicated **project** backup below.

### Namespaces and permission boundaries

```mermaid
flowchart TB
    API["API project"] -->|join store| W["Workspace store"]
    Web["Frontend project"] -->|join store| W
    API -->|include-global| G["Profile preferences"]
    API -->|project sync| A["lore/workspaces/store/projects/api"]
    Web -->|project sync| B["lore/workspaces/store/projects/frontend"]
    W -->|workspace sync| C["lore/workspaces/store/shared"]
    G -->|optional global sync| D["lore/global"]
```

Arrows to branches represent separately approved sync operations. Choose one trusted remote repository for the first three branches, or different repositories if their readers differ. A repository reader can access every branch and older revision. The global branch can be bound separately to a personal remote or left local. A single unbound global store is still visible to all projects opting in under the same OS data profile. Workspace names are local to that profile. Use different names for unrelated teams, even with separate remotes. Membership assumes a trusted local user. It cannot restrict other processes with the same filesystem access.

### Start and share

1. From the first application checkout run `lore init --storage git-external --project api --json`, then `lore workspace join store`. In the other checkout use `frontend` instead of `api`. Use lowercase slugs starting with a letter, then letters, digits or hyphens, up to 63 characters. Each project label has one owner per workspace in the local profile once bound. A second checkout of the same Git worktree family shares its identity.
2. For global conventions include `--include-global` when joining. To change membership run `lore workspace leave` first. `lore workspace status` reports current paths. Leaving disables inheritance and invalidates workspace consent and pending publication approvals for this membership. Notes, ownership reservations, destination bindings and the project-level Codex grant remain.
3. Add a workspace or global rule explicitly. Both require `--approve-share` because they are shared across opted-in projects even before publication. Never include secrets. Use a short stable subject for overrides. The command returns the UUID and revision. Source text in command arguments may be visible to other local processes and shell history.

```bash
lore workspace add workspace --title "Retry policy" --text "Retry at most 8 times." \
  --source "ADR-42" --subject retries --approve-share
lore workspace add global --title "Report language" --text "Write reports in English." \
  --source "Personal convention" --subject language --approve-share
lore workspace show workspace "$ID"
lore workspace forget workspace "$ID" --reason "Superseded by ADR-91" --approve-share
lore workspace show workspace "$ID" --history
```

Use the UUID from the first command as ID. The last two commands demonstrate invalidation and history. Invalidation affects all users of this local store. Propagate it to remote readers with a new reviewed sync. Ordinary `capture`, `remember`, `search`, `show`, diagnostics, consolidation and MCP keep their project scope.

### Dedicated backup and restore

Set DESTINATION to a trusted absolute bare repository path or HTTPS URL without credentials. For a new local destination, run `git init --bare "$DESTINATION"` once. In each project, use the desired TARGET from the table. Each scope has one persistent destination. The first command binds and returns a local preview. It does not publish notes.

| TARGET | Branch | Scope |
|---|---|---|
| `project` | `lore/workspaces/store/projects/api` | Shared project Markdown only |
| `workspace` | `lore/workspaces/store/shared` | Decisions shared by the store workspace |
| `global` | `lore/global` | Explicitly shared profile preferences |

```bash
TARGET=project
lore workspace sync "$TARGET" --remote "$DESTINATION"
lore workspace sync "$TARGET" --pull
lore workspace sync "$TARGET"
```

Check the remote, branch and every line of the diff. Copy the latest review value into REVIEW. To publish run `lore workspace sync "$TARGET" --approve "$REVIEW"`. After connection failure use `lore workspace sync "$TARGET" --resume` under the same membership. For a stale approval preview again. For conflicting revisions preserve both copies and reconcile before another sync. Never replace a project backup with a different project's branch.

**Restore on a new machine** by initializing external storage from the corresponding application checkout with exactly the same project label and workspace name. Bind and pull each previously published scope as above. Reset your local permissions explicitly. No approval or push is needed to restore. Private Markdown, membership, grants, caches and unpublished changes require separate local backups.

**Compatibility.** Plain `lore sync` continues to use `lore/memory`. A project with that binding cannot also bind a dedicated project branch. It can still join and sync workspace decisions. A dedicated binding rejects plain sync, including the 2.0 client. There is no automatic migration, rebinding or transfer of a reserved project label to a different checkout in the same profile. Keep your source checkout and backups. Stop all daemons before software rollback.

### Retrieval and Codex

For 2.5 upgrades, reinstall the Codex integration and review both events in `/hooks`. See [first-turn delivery](codex-delivery.md) for startup costs and `lore hook-status` diagnostics.

Run `lore prepare --models "$MODELS"` again after joining or pulling. Prepare each project with the engine you intend to use. `lore recall` combines project, workspace and optionally global evidence. `--project-only` skips both inherited levels. Each inherited frame includes `scope` such as `workspace.store` or `global`. Project frames retain the original format. Inspect an inherited UUID with `lore workspace show workspace "$ID"` or substitute `global`.

Earlier retrieved passages take precedence for matching IDs, normalized non-placeholder titles and overlapping `subject:` tags. To override the example policy, include `tags: ["subject:retries"]` in the project note. This rule compares retrieved passages only. It cannot detect all contradictions. The combined context still has at most ten passages and the same byte cap. If a broader store is unavailable, evidence can be limited to the project or the request can fail. Check `truncated` and retry with `--project-only` for diagnosis.

Use `lore agent-access codex shared --workspace --models "$MODELS"` for shared project notes plus all enabled broader scopes. Use `all` only if private project notes may accompany a prompt too. Broader scopes supply shared notes only. Without the extra flag Codex remains project-only. Repeat the grant after changing membership. To remove inheritance only, issue a new grant without `--workspace`. To revoke the hook entirely run `lore agent-access codex off`. MCP has an independent project-only grant.

## Share with Git

This section covers the original single-project sync. For multiple projects use [Memory Workspaces](#memory-workspaces).

Only shared memories in `git-orphan` or `git-external` storage participate. Collaborators need the same logical project identifier. The remote ref is `refs/heads/lore/memory`. External storage uses the memory repository's local main branch. Orphan storage uses a separate `lore/memory` worktree, leaving the application's worktree and index intact.

1. Verify the trusted repository and project. Bind it once with `lore sync --remote "$DESTINATION"`. Use an absolute path or an HTTPS URL without credentials.
2. Run `lore sync --pull` to receive history. After editing shared notes, preview with `lore sync`. The preview is local. Check the destination, every diff and all sources. Remove sensitive text even from comments. Secret and private-reference detection is incomplete.
3. Run `lore sync --approve "$REVIEW"` using the preview value. Approval binds the destination, refs and local contents. After a connection failure, use `lore sync --resume`. Changes require a new preview.

Distinct file changes can merge. Divergent edits to the same file require review. Preserve a working copy, review the remote version, synchronize to the common state and reapply the intended local change. Lore does not force push. Use `forget` instead of deleting files.

Lore compares current notes by their `subject:` tags. It uses the title only for notes without these tags. Different bodies under a common subject require reconciliation. Distinct subjects can conceal contradictions. Use specific subjects for independent decisions. Invalidate an obsolete decision with a reason and review the result.

Publication exposes approved Markdown to everyone with remote access. Invalidation or replacement leaves prior commits, clones and backups intact.

## Connect an MCP client

The local stdio server uses the [official Python SDK](https://github.com/modelcontextprotocol/python-sdk). [Initialization](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle) negotiates the protocol version. Tool contracts are versioned separately and return JSON text with `schema_version` 1.

| Tool | Input | Result |
|---|---|---|
| `lore_search_v1` | query | Context, IDs and truncation flag from recall |
| `lore_read_v1` | identifier | Current Markdown and revision for a UUID |
| `lore_propose_memory_v1` | title, text, source | Validated private proposal without saving |
| `lore_propose_consolidation_v1` | proposal | Validated consolidation without applying |

Use a trusted local client, native dependencies and one process per initialized project. Set the working directory to that project. To permit shared notes only, run `lore mcp-access shared --models "$MODELS"`. To include private notes use `lore mcp-access all --models "$MODELS"`. This project permission is separate from the Codex hook. Enabling MCP can expose evidence to the connected agent.

Example [Codex configuration](https://developers.openai.com/codex/mcp/) with absolute paths to replace.

```toml
[mcp_servers.lore]
command = "/path/to/current/lore"
args = ["mcp"]
cwd = "/path/to/project"
tool_timeout_sec = 60
```

Revoke with `lore mcp-access off`. Missing permission, unavailable sources and invalid parameters return `error: unavailable`. The server cannot save notes, approve proposals or change permissions. Review suggestions before applying them locally with `lore remember` or `lore consolidate`. Other tools such as a shell have their own permissions.

## Compatibility

Linux x86-64 is the stable target for managed installation, rollback, the CLI, the offline scenario, the daemon and Codex. CI also checks native dependency installation, SQLite FTS5, ONNX and FAISS on macOS 15 and Windows. Full workflows on those platforms remain unverified. Git tests use local bare remotes. HTTPS publication remains unverified. MCP tests use local stdio. Treat retrieved notes as untrusted data. A successful test with one injected instruction cannot guarantee resistance to malicious notes.

The command names and skill identifiers are stable across the two README languages. Some CLI diagnostics and earlier research reports remain in Portuguese. Claude Code testing is deferred.
