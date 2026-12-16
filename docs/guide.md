# Lore operator guide

[Quick start](../README.md) · [Installation](#managed-installation) · [Consolidation](#review-and-consolidate) · [Git sync](#share-with-git) · [MCP](#connect-an-mcp-client) · [Compatibility](#compatibility)

## Managed installation

**Do not run `pip install lore`.** The [PyPI name](https://pypi.org/project/lore/) belongs to another project. Use a reviewed Lore checkout. Inspect [the installer](../scripts/manage.py) and [lockfile](../uv.lock) first. The Linux release uses Python 3.12 and uv 0.10.9 without sudo.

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

## Share with Git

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
