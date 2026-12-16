# Lore — v2.0.0

**English** · [Português (Brasil)](README.pt-BR.md)

Lore gives coding agents a local memory of project decisions. Keep decisions in Markdown, retrieve the current evidence and choose what to share with Codex. Notes are private by default and live outside your code worktree.

**Stable for Linux x86-64 and Codex.** Start with [managed installation](docs/guide.md#managed-installation) or use the development checkout below. See [compatibility](docs/guide.md#compatibility), [scale results](benchmarks/escala.md), the [implementation plan](docs/plano-implementacao.md), the [retrieval goal](docs/retrieval-90.md) and the [checklist](docs/checklist.md).

[Release notes](docs/notas-versao.md) · Python package version `2.0.0`

For new Linux installations, follow the [v2 setup](docs/guide.md#managed-installation). Select v2 per project. Unconfigured projects keep v1 so updates preserve existing models and permissions. In the [Alpha 2 synthetic trial with 10,000 notes](benchmarks/deployment.md), v2 delivered all required evidence for 192/200 questions. Codex answered 28/30 sampled questions with correct citations and abstained on all 15 unsupported requests.

The [field service benchmark](benchmarks/field-peers.md) compares experimental Lore retrieval with five local tools on the same 300 synthetic questions. It also tests how repeated activity logs affect evidence delivery.

## Development

With uv installed, run these commands from the Lore checkout.

```sh
uv sync --locked
uv run lore --help
uv run lore --version
```

## Global options

Place global flags before the command, as in `lore --timeout 2 --verbose search RabbitMQ --json`.

- `--timeout` accepts 1–3600 seconds per local lock wait, SQLite lock wait or Git call. One operation may wait multiple times. Defaults are five seconds for local locks and search SQLite, one second for diagnostic SQLite reads and 30 seconds per Git call.
- `--verbose` writes the command name and elapsed milliseconds to stderr, leaving JSON on stdout. Timing output omits query text, project and paths.
- Lock or Git timeouts return exit code 4. Diagnostics may report an unavailable index while Markdown totals remain readable.

## Initialize a project

Set the path to your Lore checkout and run the following from the project where you want to use memory. The sample below uses the project label expected by the example note.

```sh
LORE="$HOME/ia-projects/Lore/.venv/bin/lore"
"$LORE" init --project lore-cobaia --json
```

| First-run option | Storage |
|---|---|
| `--storage git-orphan` (default) | Creates a local `lore/memory` branch with only `.lore-memory` in its root commit and opens an external worktree |
| `--storage git-external` | Creates a separate local Git repository without a remote |
| `--storage local` | Uses an unversioned directory, even outside Git projects |

The optional `--project` is a label. Worktrees of the same repository share an association. The command prints the memories path. JSON also includes private and index directories outside the worktree. Linux defaults to `~/.local/share/lore/projects/<id>/`.

Running init again preserves the original choice. Lore rejects strategy changes and branch collisions. Initialization does not fetch, push or merge. If a known remote memory ref lacks a local branch, initialization stops to prevent divergent history. The orphan branch shares repository permissions. Pushing all branches manually can publish it.

## Capture and inspect a note

Use the [Portuguese example](examples/decisao.md) for the sample project. For another project, copy it outside the code tree, change `project` and generate a new UUID. Capture leaves the input file in place.

```sh
"$LORE" capture --file "$HOME/ia-projects/Lore/examples/decisao.md" --json
"$LORE" show 550e8400-e29b-41d4-a716-446655440000
```

- The YAML header may use up to 16 KiB and the complete UTF-8 Markdown file up to 256 KiB. Include a level-one heading, body, author and UTC dates. See [schema v1](src/lore/memory.py).
- Without `visibility`, the note stays private. To share, review the note, set `visibility: shared` and run `capture --approve-share --file PATH`. This neither commits nor publishes it. Secret detection is heuristic. Review the contents yourself.
- Capture returns a UUID. JSON adds metadata and the normalized representation's SHA-256 digest. The `show` command supports JSON and includes the body. Duplicate UUIDs are rejected without overwriting files.
- Both commands accept `--project` to check the current association. Diagnostics go to stderr. Exit codes include 2 for invalid usage, 3 for invalid or unavailable files or configuration, and 5 for conflicts such as a mismatched project.

## Search and rebuild

Run these commands in the same project. The second query matches the sample note's language.

```sh
"$LORE" search RabbitMQ
"$LORE" search "fila pedidos" --top-k 5 --json
"$LORE" rebuild --json
```

Text search requires every term in one section, including the document title. SQLite FTS5 and BM25 return the best passage per note, up to ten notes by default. JSON includes UUID, revision, sources, visibility, passage ID and hash. No match produces an empty list. Local search includes private notes and defaults to active, currently valid evidence.

The local index at `indexes/metadata.sqlite` contains private text. Keep it out of Git. First search creates the index. Subsequent searches read Markdown directly from private and shared directories without traversing subdirectories. Lore checks hashes and refreshes changed passages even before a commit. A filename such as `orders.md` uses the header identity. A UUID filename must match the record.

Use `rebuild` if the index is corrupt or missing. It builds a replacement before swapping databases. Invalid Markdown or duplicate identities stop the operation to prevent stale results. SQLite failures return code 4. For a non-editable installation check, see [CI](.github/workflows/ci.yml).

## Validity and history

By default, `show` and `search` include active notes from `valid_from` up to but excluding `valid_until`, when set. Use `--history` to include inactive records. Replace ID with the captured UUID to invalidate a note.

```sh
"$LORE" forget ID --reason "The team corrected this decision"
"$LORE" show ID --history --json
"$LORE" search RabbitMQ --history
```

Invalidation preserves the body and records `status: invalidated`, reason, UTC timestamp and previous revision hash in Markdown. History tracks state transitions without copying every manual edit. The default reason records a user request. Invalidation allows an extra 16 KiB for history metadata even at the capture limits.

Invalidating a shared note requires `--approve-share`. Its reason becomes part of the shared file. Avoid private details. Invalidation does not push, delete physical copies or change Git history. The next search refreshes the index.

## Diagnostics

```sh
"$LORE" stats --json
"$LORE" doctor --json
```

In an initialized project, `stats` counts documents by status and visibility and reports how many are current. Passage counts reflect the last available index. Both commands inspect canonical files and SQLite without refreshing the index. This scan can take time on large collections.

`doctor` reports Python and SQLite versions, FTS5 and Git availability and index status. Text index diagnostics do not validate the embedding model. A healthy index reports `ready`. Missing, stale, incompatible or corrupt indexes return code 4 with a suggested action. Document counts remain available via `stats`.

## Offline end-to-end test

On Linux with user systemd, provision dependencies and run the installed CLI with IP sockets blocked.

```sh
uv sync --locked --no-editable --reinstall-package lore
systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
  -p RestrictAddressFamilies=AF_UNIX --setenv=LORE_TEST_OFFLINE=1 \
  "$PWD/.venv/bin/python" -m pytest -q tests/test_offline.py
```

Two temporary repositories share a name and UUID. The test interrupts a write, retries capture and compares searches, sources and hashes after dropping indexes. Linux CI uses an isolated network namespace. Running pytest alone does not impose OS network isolation.

## V1 fallback and local benchmark

With v1 selected, `recall` combines FTS5 and BGE-M3 on CPU. From the Lore checkout, install dependencies and explicitly download the verified model (about 2.2 GiB).

```bash
uv sync --locked --group native
LORE="$PWD/.venv/bin/lore"
MODELS="$HOME/.cache/lore/models"
.venv/bin/python -m benchmarks.artifacts "$MODELS" bge-fp32
"$LORE" benchmark --models "$MODELS" --corpus benchmarks
```

The default evaluation uses synthetic development data. Switch to an initialized project and keep the same variables to query local files. Search sends nothing to an agent.

```bash
"$LORE" recall "Which broker is in use?" --models "$MODELS" --json
"$LORE" recall "Which broker is in use?" --models "$MODELS" --shared-only
```

JSON identifies the project, delivered IDs, context and truncation flag. Each passage includes revision, section and sources. Use `--shared-only` to exclude private notes. A conservative 2,000-byte UTF-8 budget including delimiters bounds byte-level BPE token usage. Context may be empty. Verify the requested fact against the sources.

## Linux daemon

Run `"$LORE" start --models "$MODELS" --idle 300` inside the project. The first query loads the model. Running `"$LORE" recall "order queue" --models "$MODELS" --daemon` also starts the service on demand. Check `"$LORE" status` and stop with `"$LORE" stop`.

One process per project serves requests serially over an abstract Unix socket with UID checks and a requested listen backlog of eight. The default CLI query timeout is 30 seconds. Inference may continue after timeout. The queue uses the same record lock as local writes. The daemon accepts no memory writes. Stop it before switching model directories.

## Codex on Linux

Run `"$LORE" install codex` and review the command in `/hooks` before trusting it. The installer uses `CODEX_HOME` or `~/.codex`. Use `--home` with a temporary directory for isolated tests. Installation grants no project access.

Choose which context may leave the machine with a Codex prompt in the initialized project.

| Command | Access |
|---|---|
| `"$LORE" agent-access codex shared --models "$MODELS"` | Shared sources only |
| `"$LORE" agent-access codex all --models "$MODELS"` | Includes private sources |
| `"$LORE" agent-access codex off` | Revokes hook access |

The hook queries the local daemon. Initial model loading may exceed the deadline. Warm it with `"$LORE" recall "order queue" --models "$MODELS" --daemon`. On error or timeout, the prompt proceeds without context. Hook permissions do not restrict shell tools running with your user privileges.

Explicitly invoke `$historiador` in Codex with the decision and its source. The skill uses `lore remember` on PATH for private capture. If the sandbox blocks writes, review the JSON proposal and pass it to `"$LORE" remember` on standard input. See the [separate-session trial](docs/decisoes/codex.md).

## Further reading

- [Managed Linux installation, updates, rollback and removal](docs/guide.md#managed-installation)
- [Consolidation with human review](docs/guide.md#review-and-consolidate)
- [Git synchronization for shared notes](docs/guide.md#share-with-git)
- [Local MCP adapter and permissions](docs/guide.md#connect-an-mcp-client)
