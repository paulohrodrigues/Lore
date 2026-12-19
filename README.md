# Lore · 2.7.0

**English** · [Português (Brasil)](README.pt-BR.md) · [Release](https://github.com/paulohrodrigues/Lore/releases/tag/v2.7.0) · [MIT](LICENSE)

Lore gives coding agents a memory for each project. Save a decision once, keep its source in Markdown and bring it into a later Codex session. You control which notes stay private, which can accompany a prompt and which go into Git.

**Example.** A teammate chooses RabbitMQ for order processing. Weeks later, you ask Codex to implement a retry worker. Lore can supply the broker decision and its source alongside the prompt. If the decision changes, invalidate it so it stops appearing in current searches.

[Quick start](#quick-start) · [Choose a repository](#choose-storage-at-init) · [Storage](#where-notes-live) · [Retrieval](#how-v2-selects-evidence) · [Codex](#codex-on-linux) · [Architecture](#architecture-decisions) · [Comparison](#comparison-with-other-tools) · [Troubleshooting](#troubleshooting) · [Development](#development)

## Quick start

**1. Install once per user on Linux x86-64.** You need Git, curl, tar and sha256sum. Building v2 may require CMake and a C++ compiler. Allow several GB of disk space. Review the [installer](install.sh) before running it. Upgrading an older installation? See the [upgrade guide](docs/guide.md#managed-installation).

```bash
curl -fsSL https://raw.githubusercontent.com/paulohrodrigues/Lore/v2.7.0/install.sh | sh
```

The installer sets up Python and uv without sudo. If the command is missing, run `export PATH="$HOME/.local/bin:$PATH"` and add that line to your shell profile.

**2. Configure once.**

```bash
lore setup
```

Choose v2 for [EmbeddingGemma](https://huggingface.co/ggml-org/embeddinggemma-300M-GGUF) or v1 for BGE-M3. Review the terms and confirm the selected model download. The Codex integration is optional. Review the events in `/hooks`.

**3. Open a terminal in each project root and run the following command.**

```bash
lore init
```

Choose where to store notes. Lore prepares the index and asks which memories Codex can receive. Choose `shared` for shared sources only, `all` to include private sources or `off` to revoke access. Enter preserves current permissions. New projects start without access.

Check your installation with `lore doctor --installation`. Use `lore update` to upgrade and `lore uninstall` to remove the program. Memories, models and project grants remain. See the [guide](docs/guide.md#managed-installation) to revoke access before removal.

<details>
<summary>Alternative developer setup and local RabbitMQ demo</summary>

**Stable on Linux x86-64, Python 3.12 and Codex.** For a first local test you only need Git, [uv](https://docs.astral.sh/uv/) and Python. Run these commands in Bash. If you already have the checkout, open its root and skip the first two commands.

```bash
git clone --branch v2.7.0 https://github.com/paulohrodrigues/Lore.git
cd Lore
export LORE_SRC="$PWD"
uv sync --locked --python 3.12
export PATH="$LORE_SRC/.venv/bin:$PATH"
lore --version
```

### Save and find a decision

Try a disposable project without downloading models, configuring Codex or creating a Git branch. Keep this shell open for the next step.

```bash
DEMO="$(mktemp -d)"
cd "$DEMO"
lore init --storage local --project lore-cobaia --json
lore capture --file "$LORE_SRC/examples/decisao.md" --json
lore search RabbitMQ --json
lore show 550e8400-e29b-41d4-a716-446655440000
```

Expect a private note titled **Mensageria de pedidos** with the decision to use RabbitMQ. The input is a Portuguese fixture. The project folder is temporary, but its notes persist in Lore's data directory. Save the paths printed by `init`.

### Enable v2 retrieval

For daily use, run the managed installer from the checkout. It installs a separate launcher, native dependencies and verified BGE-M3 and EmbeddingGemma weights. Allow several GiB of disk space and network access for provisioning. A C++ compiler and CMake may be required. Review the [model terms and installation guide](docs/guide.md#managed-installation) first. Use `update` instead of `install` to add v2 to an existing installation.

```bash
export PREFIX="$HOME/.local/opt/lore"
export MODELS="$HOME/.cache/lore/models"
(cd "$LORE_SRC" && python3 scripts/manage.py install --prefix "$PREFIX" --models "$MODELS" --v2)
export PATH="$PREFIX/current:$PATH"
lore config set retrieval.engine v2
lore prepare --models "$MODELS"
lore config get retrieval.engine
lore recall "Qual tecnologia a loja adotou para a fila de pedidos?" --models "$MODELS" --daemon --json
```

Expect `v2` and a response containing RabbitMQ. Try the same query with `--shared-only`. The private example should disappear. Run `lore stop` before leaving the demo. In a new shell restore `PREFIX`, `MODELS`, `LORE_SRC` and the managed launcher on `PATH`.

**For your own repository**, change to its root, [choose how to initialize it](#choose-storage-at-init) and repeat the configuration and preparation commands there. Unconfigured projects use v1. Installation, engine selection and [agent access](#codex-on-linux) are independent.

</details>

## Choose storage at init

Run `lore init --interactive` (or `lore init -i`) in the **application root** to choose where to save notes. Option **2** creates a dedicated repository. Terminal input is hidden for the remote. Enter a single-project destination or leave it blank to configure a workspace later. After setup, bare `lore init` in a terminal also prepares search and prompts for access. Without setup or a terminal, bare init uses a separate branch on first use. Explicit flags keep the storage-only workflow.

For a **dedicated repository for one project**, replace the example URL and configure everything in one command.

```bash
lore init --storage git-external --project api --remote https://github.com/OWNER/api-memories.git
```

Using `--remote` alone implies `git-external`. Supply a credential-free HTTPS URL or an absolute local path without whitespace. Lore records the destination locally without creating the remote repository or testing connectivity. Run `lore sync --pull` to receive notes. Publication requires preview and approval.

**For several projects in one remote**, omit `--remote` at init and follow the [workspace workflow](#one-repository-for-multiple-projects). Single-project bindings use the `lore/memory` branch and cannot be converted automatically.

Choose one of the alternatives below.

| Where should shared notes live? | First command | Optional next step |
|---|---|---|
| In the application's Git repository | `lore init --storage git-orphan --project api` | Default. A separate worktree uses the local `lore/memory` branch. |
| In a dedicated repository for this project | `lore init --storage git-external --project api` | Bind a trusted repository with `lore sync --remote "$DESTINATION"`. |
| In one dedicated repository for several projects | `lore init --storage git-external --project api` | Join a workspace and use `lore workspace sync` as shown below. |
| Only on this computer, without a Git history | `lore init --storage local --project api` | No project Git sync. |

The external option creates a separate local repository outside the code tree. Nothing is pushed at initialization. The two external sync workflows use different branch layouts. Choose **one** before binding a project remote. Existing storage and destinations cannot be switched by rerunning init. Private project notes stay local to that project in every mode.

### One repository for multiple projects

Use a **different project label** in each repository, for example `api` and `frontend`. In each one, after external initialization, run the following commands. Replace the example destination with a trusted absolute path to a bare repository or an HTTPS URL without credentials.

```bash
DESTINATION=/absolute/path/to/memories.git
lore workspace join store
lore workspace status
lore workspace sync project --remote "$DESTINATION"
lore workspace sync workspace --remote "$DESTINATION"
lore workspace sync project --pull
lore workspace sync workspace --pull
```

Joining enables shared workspace decisions in local recall. It never reads another project's private or project-specific notes. Run this **once** to create a decision shared by the workspace.

```bash
lore workspace add workspace --title "Retry policy" --text "Retry at most 8 times." \
  --source "ADR-42" --subject retries --approve-share
lore workspace sync workspace
```

Inspect the destination, ref and diff. Only after review, run `lore workspace sync workspace --approve "$REVIEW"` with the returned review value. Repeat preview and approval with `project` for project-specific shared notes. On another machine use the same labels and pull. Local private notes and settings are outside this backup.

For personal defaults, choose `lore workspace join store --include-global` instead of the join above. The global store is shared across explicitly opted-in projects on this profile. Keep it off the remote by leaving it unbound. For Codex, run `lore agent-access codex shared --workspace --models "$MODELS"` after installing the integration and preparing the model. Existing grants stay project-only. Use `lore recall "retry policy" --models "$MODELS" --project-only` for a single project query.

**Leaving and rollback.** Run `lore workspace leave` to disable inheritance while keeping notes and destination bindings. Stop daemons before rolling back. Lore 2.0 cannot sync dedicated workspace branches.

**Repository readers can read all its branches.** Use separate repositories for different clients. See [workspace commands, restore and permissions](docs/guide.md#memory-workspaces).

## Where notes live

The Lore checkout contains the software and synthetic benchmarks. Each initialized project gets a separate data directory. In the default Git mode, shared Markdown has a separate history. You keep working on your application branch.

```mermaid
flowchart TB
    App["Application repository"] -->|lore init| Project["Project data directory"]
    Project --> Private["private/ · private Markdown"]
    Project --> Derived["Indexes and vector cache"]
    Project --> Shared["memories/ · shared Markdown"]
    Shared --> Orphan["git-orphan · external worktree"]
    Shared --> External["git-external · separate repository"]
    Shared --> Local["local · directory only"]
    Orphan -->|approved sync| Remote["Remote lore/memory branch"]
    External -->|approved sync| Remote
```

Choose **one** storage mode. Only shared files can enter Lore's Git sync. Private notes and derived indexes can still contain sensitive information. Protect the project data directory and its backups.

## Initialize a project

Choose the storage mode on the first run in your target project. This example uses a Git repository without an existing Lore association.

```sh
lore init --project lore-cobaia --json
```

| First-run option | Storage |
|---|---|
| `--storage git-orphan` (default) | Creates a local `lore/memory` branch with only `.lore-memory` in its root commit and opens an external worktree |
| `--storage git-external` | Creates a separate local Git repository with an optional Lore sync destination |
| `--storage local` | Uses an unversioned directory, even outside Git projects |

The optional `--project` is a label. Worktrees of the same repository share an association. The command prints the memories path. JSON also includes private and index directories outside the worktree. Linux defaults to `~/.local/share/lore/projects/<id>/`.

Running init again preserves the original choice. Lore rejects strategy changes and branch collisions. Initialization does not fetch, push or merge. If a known remote memory ref lacks a local branch, initialization stops to prevent divergent history. The orphan branch shares repository permissions. Pushing all branches manually can publish it.

## Capture and inspect a note

Skip the repeated capture if you completed the quick start. Use the [Portuguese example](examples/decisao.md) for the sample project. For another project, copy it outside the code tree, change `project` and generate a new UUID. Capture leaves the input file in place.

```sh
lore capture --file "$LORE_SRC/examples/decisao.md" --json
lore show 550e8400-e29b-41d4-a716-446655440000
```

- The YAML header may use up to 16 KiB and the complete UTF-8 Markdown file up to 256 KiB. Include a level-one heading, body, author and UTC dates. See [schema v1](src/lore/memory.py).
- Without `visibility`, the note stays private. To share, review the note, set `visibility: shared` and run `capture --approve-share --file PATH`. This neither commits nor publishes it. Secret detection is heuristic. Review the contents yourself.
- Capture returns a UUID. JSON adds metadata and the normalized representation's SHA-256 digest. The `show` command supports JSON and includes the body. Duplicate UUIDs are rejected without overwriting files.
- Both commands accept `--project` to check the current association. Diagnostics go to stderr. Exit codes include 2 for invalid usage, 3 for invalid or unavailable files or configuration, and 5 for conflicts such as a mismatched project.

## Search and rebuild

Run these commands in the same project. The second query matches the sample note's language.

```sh
lore search RabbitMQ
lore search "fila pedidos" --top-k 5 --json
lore rebuild --json
```

Text search requires every term in one section, including the document title. SQLite FTS5 and BM25 return the best passage per note, up to ten notes by default. JSON includes UUID, revision, sources, visibility, passage ID and hash. No match produces an empty list. Local search includes private notes and defaults to active, currently valid evidence.

The local index at `indexes/metadata.sqlite` contains private text. Keep it out of Git. First search creates the index. Subsequent searches read Markdown directly from private and shared directories without traversing subdirectories. Lore checks hashes and refreshes changed passages even before a commit. A filename such as `orders.md` uses the header identity. A UUID filename must match the record.

Use `rebuild` if the index is corrupt or missing. It builds a replacement before swapping databases. Invalid Markdown or duplicate identities stop the operation to prevent stale results. SQLite failures return code 4. For a non-editable installation check, see [CI](.github/workflows/ci.yml).

## Validity and history

By default, `show` and `search` include active notes from `valid_from` up to but excluding `valid_until`, when set. Use `--history` to include inactive records. Replace ID with the captured UUID to invalidate a note.

```sh
lore forget ID --reason "The team corrected this decision"
lore show ID --history --json
lore search RabbitMQ --history
```

Invalidation preserves the body and records `status: invalidated`, reason, UTC timestamp and previous revision hash in Markdown. History tracks state transitions without copying every manual edit. The default reason records a user request. Invalidation allows an extra 16 KiB for history metadata even at the capture limits.

Invalidating a shared note requires `--approve-share`. Its reason becomes part of the shared file. Avoid private details. Invalidation does not push, delete physical copies or change Git history. The next search refreshes the index.

## How v2 selects evidence

Use `search` for exact terms, `recall` for a question and `show` for the full note. A question such as “Compare the retry limits for OPS-19 and OPS-21” needs evidence for both services. Ten similar logs about the first one would leave the question unanswered.

```mermaid
flowchart TB
    A["Current sections in the permitted scope"] --> B["Collapse identical title and body pairs"]
    B --> C["Scope by explicit codes when present"]
    C --> L["FTS5 · lexical matches"]
    C --> V["EmbeddingGemma and FAISS · semantic matches"]
    L --> F["RRF · combine ranks"]
    V --> F
    F --> M["MMR · reduce repeated information"]
    V --> R["Reserve qualifying evidence per code"]
    M --> S["Select passages for the question"]
    R --> S
    S -->|Empty without codes| T["Try a unique title match"]
    T --> P
    S --> P["Verify revisions and pack within budget"]
```

1. **Eligibility.** [V2](src/lore/v2.py) excludes out-of-scope and inactive records from selection. It collapses identical title/body pairs before ranking. Without a code, the full eligible pool competes.
2. **Two ways to find evidence.** SQLite FTS5 searches for any query term. [EmbeddingGemma Q8](src/lore/models.json) embeds passages and questions locally. FAISS performs exact vector search. For codes like `OPS-19`, the engine can also embed the question without the code to check whether the passage covers the requested topic.
3. **Order and diversity.** Reciprocal rank fusion (RRF) combines the two rankings using up to 128 candidates per channel and a constant of 60. Maximal marginal relevance (MMR) selects up to 32, weighting rank at 75% and penalizing word overlap at 25%. A separate fallback protects qualifying evidence for each requested code before global cutoffs.
4. **Informal questions.** When selection is empty and the question has no codes such as `OPS-19`, Lore tries a focused Portuguese or English title lookup. “Do you remember Atlas?” becomes “Atlas”. “Context on Atlas pricing” keeps “Atlas pricing”. This second pass requires one matching note and uses no additional model call. For a short question with no code, v2 can also require multiple terms together in one eligible passage with vector support. This fallback runs on empty selections or two-part questions. In the latter case each part must identify a distinct record uniquely. Direct matches stay first. Look for `focused_terms` in the explanation. A match can still miss a nuance of the question. A single long term in a two-part question must match a unique title in this fallback. A weak but leading comparison match can qualify when its sentence states the comparison explicitly.
5. **Delivery.** Lore checks the source and revision, then packs up to ten passages. The CLI allows 2,000 UTF-8 bytes and the Codex hook requests 1,750, including evidence framing. Long passages may be cut. Check `truncated` and open the original UUID when a detail matters.

[Implementation notes and references](docs/notas-versao.md) · [Selection regression tests](tests/test_v2.py)

### Investigating empty results

```bash
lore recall "do you remember Atlas?" --models "$HOME/.cache/lore/models" --explain --project-only --json
```

On v2, `explanation` reports evaluated candidate scores, the threshold and selection reasons. `title` indicates a title recovery. `empty` means no evidence and `truncated` signals a byte limit. Add `--shared-only` to exclude private notes. This local diagnostic does not support `--daemon`. See the [informal query experiment](docs/informal-recall.md) for results and limitations.

## Architecture decisions

| Decision | Why it helps | Trade-off |
|---|---|---|
| [Markdown with YAML metadata](src/lore/memory.py) as the source of truth | Review, edit and version decisions without exporting a database | Invalid metadata or duplicate IDs can block indexing |
| [Project-specific storage](src/lore/storage.py) outside the application worktree | Code branches stay clean and Git worktrees share the same project identity | An orphan branch shares repository access permissions |
| [Derived snapshots](src/lore/snapshot.py) and [model-specific caches](src/lore/vectors.py) | Reuse embeddings and detect edits to source files | Checking source hashes costs time on large projects |
| [Local model selection](src/lore/engine.py) per project | Switch back to BGE-M3 without rewriting Markdown | V2 requires an additional model and native library |
| [Local daemon](src/lore/daemon.py) and a [bounded hook](src/lore/codex.py) | Reuse a loaded model across prompts and let Codex proceed when Lore fails | Cold starts and timeouts can leave a prompt without context |

## Comparison with other tools

Lore optimizes for **all the facts reaching the agent together**, with verifiable sources. The following [field service experiment](benchmarks/field-peers.md) used 10,000 synthetic notes, 200 supported questions and 100 unsupported questions. Each supported question had one explicit identifier. Every ranking used the same ten-source, 1,750-byte packer. Lower is better in the third column.

| Tested configuration | Complete evidence / 200 | Context on unsupported questions / 100 | Correct cited Codex answers / 30 |
|---|---:|---:|---:|
| Lore experimental (C20) | **197 (98.5%)** | 17 | 27 |
| Mem0 + BM25 | 161 (80.5%) | 100 | 23 |
| Mem0 | 160 (80%) | 100 | 23 |
| Graphiti | 160 (80%) | 100 | 23 |
| QMD vector | 160 (80%) | 100 | 23 |
| Chroma | 159 (79.5%) | 100 | 23 |
| ai-memory | 100 (50%) | 100 | 15 |

**What made a difference?** Both ai-memory and Mem0 + BM25 found every required ID in their top ten on all 200 positives. Similar activity logs consumed space before the second fact could fit. In an exploratory replay, adding diversity and identifier filtering to Mem0 + BM25 brought it to **196/200**. Much of the gap depended on passage selection. Lore's own experimental run had only 23.5% relevant full passages among those delivered.

On the 100 unsupported questions, experimental Lore returned context 17 times, had two errors and produced 81 valid empty responses.

The comparison favors explicit codes. Lore used the timed hook, while peer searches had no deadline and received only eligible shared notes. It did not test competitors' permissions or complete agent workflows. Nearest-neighbor searches often return something even for unsupported questions. Codex abstained on all 15 sampled negatives in every arm.

### Release evidence

The [separate deployment trial](benchmarks/deployment.md) added natural names, Portuguese queries and multiple identifiers. Alpha 2 delivered all the evidence for **192/200 questions (96%)**, with 97 valid empty responses, two unrelated returns and one error on 100 negatives. Codex answered 28/30 with correct citations and abstained on 15/15 negatives. Warm p95 was 946 ms.

Stable 2.0.0 fixed a batch limit for longer documents. In a separate check on Lore's documentation it retrieved two of three requested instructions and missed the rollback command. The peer comparison and the 96% result describe earlier builds on different synthetic workloads. Neither establishes a universal ranking for the stable release.

## Linux daemon

Run `lore start --models "$MODELS" --idle 300` inside the project. The first query loads the model. Running `lore recall "order queue" --models "$MODELS" --daemon` also starts the service on demand. Check `lore status` and stop with `lore stop`.

One process per project serves requests serially over an abstract Unix socket with UID checks and a requested listen backlog of eight. The default CLI query timeout is 30 seconds. Inference may continue after timeout. The queue uses the same record lock as local writes. The daemon accepts no memory writes. Stop it before switching model directories.

## Codex on Linux

**Upgrading from 2.3–2.5?** Run `lore stop` in each active project, then `lore update` and `lore install codex` once per profile. In `/hooks`, review and trust both `SessionStart` and `UserPromptSubmit`. Start a new session. The hook uses the updated search automatically. If evidence is missing, ask Codex `$recall what did we decide about Atlas?`. The skill can try two phrasings of the same question under the existing grant. It uses the second only when the first returns no evidence. Installation leaves permissions unchanged.

```mermaid
sequenceDiagram
    participant C as Codex
    participant H as Hook
    participant D as Local daemon
    C->>H: SessionStart
    opt Authorized project
        H->>D: Load model without searching notes
        H-->>C: Brief guidance for missing project context
    end
    C->>H: UserPromptSubmit
    H->>H: Check project and grant
    alt Access enabled
        H->>D: Prompt and allowed scope
        D-->>H: Current evidence within budget
        H->>H: Recheck grant and deadline
        H-->>C: Evidence if still authorized and on time
    else Access disabled
        H-->>C: No additional context
    end
```

Run `lore install codex` and inspect the commands in `/hooks` before trusting them. The installer uses `CODEX_HOME` or `~/.codex`. Use `--home` with a temporary directory for isolated tests. Installation grants no project access.

Choose which context may leave the machine with a Codex prompt in the initialized project.

| Command | Access |
|---|---|
| `lore agent-access codex shared --models "$MODELS"` | Shared sources only |
| `lore agent-access codex all --models "$MODELS"` | Includes private sources |
| `lore agent-access codex off` | Revokes hook access |

SessionStart loads the model in authorized projects. This can increase startup time and resident memory. Prompt lookup still works if the service stops between turns. UserPromptSubmit retries once on selected connection failures. The conversation continues if Lore fails. Neither event saves decisions. Hook grants do not restrict shell tools.

Run `lore hook-status` in the project for the latest result of each event. `ready` means the model was available. `emitted` means Lore produced context. The model can still ignore it. Local diagnostics omit prompts and retrieved text. See [first-turn checks and limits](docs/codex-delivery.md).

### Optional automatic decisions

These commands ship with Lore 2.7.0. To test a source checkout on Linux, run `uv sync --locked --no-editable --group native --group v2` from its root and prepend its absolute `.venv/bin` directory to PATH for both the shell and Codex. Use a separate Codex profile to avoid duplicate hooks. Review the [implementation plans](docs/memory-roadmap.md) and [validation results](docs/checklist.md#acceptance-across-sessions).

```mermaid
flowchart LR
    A[Confirmed choice] --> B[Codex stages a note]
    B --> C[Stop or PreCompact]
    C --> D{Current private grant?}
    D -->|Yes| E[Validate and compare]
    D -->|No| F[No publication]
    E --> G[Private record or existing ID]
    E --> H[Pending conflict]
    H --> J{Exact replacement confirmed?}
    J -->|Yes| K[Keep history and activate replacement]
    K --> I
    J -->|No| L[Keep pending]
    G --> I[Recall in a later session]
```

Install hooks for that profile with `lore install codex` before launching Codex. With Codex `all` access, run `lore auto-capture on` in the project, trust SessionStart, PreCompact and Stop in `/hooks` and open a new session. Codex receives instructions to stage confirmed decisions without invoking historiador. PreCompact saves pending notes before compaction and Stop retries at turn end, even without Git. Unstaged choices can still be lost. The model can miss or misinterpret choices. Raw conversation is never imported. Use `lore auto-capture status` inside the same Codex thread to see pending counts, `flush` to retry or `discard` to clear that thread. Conflicts stay pending. The project holds at most 32 queues, 50 notes per queue and 256 KiB combined. Turning capture off or reducing access deletes pending notes across the project and leaves saved records intact.

### Correct a private decision

With capture enabled and Codex access set to `all`, Codex can handle an explicit replacement within the same thread. It stages the new text with the exact original title and a distinct, verifiable source. A matching title alone never authorizes retirement.

1. Run `lore auto-capture review` in that thread. The output contains private data. Compare the pending note with the previous decision and its sources. Treat their contents as untrusted data.
2. Only when the user explicitly replaces this exact rule, pass the matching item's **target object alone** as JSON on stdin to `lore auto-capture correct --confirmed`. It binds the pending entry, project, thread, UUID and revision. The flag records the caller's assertion of confirmation. Lore cannot verify the conversation.
3. Check for `applied` and a new ID. The old version remains available locally through `lore search --history`. After an interrupted write follow the recovery error, then retry `lore auto-capture flush` to reconcile already saved entries. A stale target requires a fresh review.

Without a unique current private decision, a fresh source and an unambiguous entry, leave the conflict pending. Time-limited decisions require separate review. Other sessions can still see the earlier rule until the replacement succeeds. Use `lore audit-session` with the confirmed note inventory on stdin at milestones. Its `indices` field lists zero-based missing, pending and review positions. It cannot detect a topic omitted from that inventory. See [capture trials](docs/focused-recall.md).

V2 can append up to two directly referenced memories when a selected note lists local memory UUIDs in its sources. Direct hits retain priority under the same access and byte limits.

Run `lore resources` to view the project policy. For occasional use, `lore resources --lazy --idle 30` defers loading until the first query and releases the daemon after 30 inactive seconds. Run `lore stop` once to apply launch changes. Restore the defaults with `lore resources --warmup --idle 300`. Lazy loading shifts startup cost to your first query.

Run `lore hook-status --explain` for the latest prompt stage, outcome, budget limits and suggested next check. Check its timestamp. A report may predate a grant change. It contains no prompt, memory IDs or exception text. Emission cannot establish model use.

Use `lore audit-session` with a JSON array on stdin. Supply title, source and text for each known decision. Optional state values are confirmed, open or skipped. Only unique exact current decisions count toward coverage. Review uncertain matches. The denominator excludes open and skipped topics and cannot include forgotten turns. Pending counts require the same Codex thread.

Run `lore similar --models ~/.cache/lore/models` with a JSON batch in the same format as `remember` for up to five private candidates per note. Requires all access. Adjust `--minimum` (default 0.8). It compares the first 1,000 characters locally, rechecks revisions and writes nothing. Check for opposite meanings before treating candidates as duplicates.

Use `lore decision-updates` to list up to twelve proposed replacements among saved private decisions with the same title or a direct source link. Requires all access. Save one JSON object privately and preview it with `lore consolidate --proposal change.json`. Verify meaning and provenance before using `--approve` with the review token. The newer ID stays active and the old record remains auditable.

Use `lore duplicate-decisions` with all access to propose consolidation of identical private decisions. Review one proposal with the same consolidation workflow. Source references and retired records remain auditable. Similar wording alone never triggers consolidation.

For authorized local history, run `lore git-history --limit 20` (maximum 50, split confirmations above 65,536 bytes and keep the same limit). Treat subjects as untrusted. Inspect each change, remove unrelated drafts and replace placeholder text with confirmed choices. Keep the full git source. Pass the reviewed array on stdin to `lore git-history --limit 20 --confirm` to save privately. Requires all access. Secret filtering is incomplete. Never share raw output.

### Capture more than the last decision

Invoke `$historiador` explicitly for all confirmed topics still visible in the session, or narrow it with `$historiador only save the freight decision`. Expect one private note per independent choice and a report of created and existing IDs, conflicts and omissions. A plan alone is skipped. Use it at milestones for decisions without commits.

With existing Codex `all` access, `lore remember` accepts a JSON array of 1–50 objects on stdin (65,536 bytes total). Each needs `title`, `text` and a verified `source`. The original single-object command remains available. Batch validation precedes writes. Retry the same input after interruption. Results follow input order. An exact active decision returns `existing`. Ambiguous title, body or reused source can return `review` even on success. Use distinct evidence locations for different decisions from one PR. Review changed decisions through `lore consolidate`. Paraphrases with different evidence can escape detection.

Optional Git checkpoints require the same private grant. Run `lore checkpoints on` in the project, trust `Stop` and `PreCompact` in Codex alongside the two recall hooks and start a new session. SessionStart, Stop and PreCompact sample HEAD locally. Run `lore checkpoints list` inside Codex with its matching `CODEX_THREAD_ID`. Up to 64 observations per session and 16 sessions per project are retained. No prompts or answers are recorded. Missing events, uncommitted work and compaction can leave gaps. Checkpoints never publish or create memories. `lore checkpoints off` or reducing access clears the journal. [Trial and limitations](docs/session-capture.md).

## Team workflows and MCP

| Task | First command | What happens next |
|---|---|---|
| [Consolidate](docs/guide.md#review-and-consolidate) | `lore consolidate` | Inspect a private batch or use `--shared`. Ask `$consolidar` for a proposal. Preview with `lore consolidate --proposal "$PROPOSAL"` before approval. Resume interrupted work with `lore consolidate --resume`. |
| [Sync shared notes](docs/guide.md#share-with-git) | `lore sync --remote "$DESTINATION"` | Bind a trusted absolute path or HTTPS URL. Use `lore sync --pull`, then `lore sync` for a local preview. Only `lore sync --approve "$REVIEW"` publishes that reviewed change. Earlier commits can remain visible. |
| [Connect MCP](docs/guide.md#connect-an-mcp-client) | `lore mcp-access shared --models "$MODELS"` | Start `lore mcp` over stdio in the project. The adapter uses v1 search and can read notes or propose changes. Revoke separately with `lore mcp-access off`. |

Replace the variables with your proposal file, destination or review ID. Git sync requires a Git-backed mode. Treat any retrieved content as untrusted data. A reference identifies the source. Verify its claims separately.

## Troubleshooting

| Symptom | What to check |
|---|---|
| A note seems missing | Confirm the project with `lore stats --json`. Try a distinctive term with `lore search RabbitMQ --history`, check dates and visibility, then rephrase the question. |
| Codex receives nothing | Run `lore hook-status`. Check timestamps, trust for both events in `/hooks` and the project grant. For a timeout, try `$recall` with a specific topic. |
| V2 preparation fails | Check `lore config get retrieval.engine`, the installed backend and model directory. `lore doctor` diagnoses text search. Use `lore prepare --models "$MODELS"` for the vector index. |
| Results end mid-passage | Check `truncated`, then read the note using `lore show ID`. Narrow the question if needed. |
| The text index is stale or damaged | Correct any invalid Markdown and run `lore rebuild --json`. Keep the original Markdown files. |

### Update, rollback and removal

Stop the daemon in each affected project. Run installer commands from `$LORE_SRC`. An update keeps installed v2 support. For an engine rollback, run the following **in the project** before reverting to software without v2.

```bash
lore stop
lore config set retrieval.engine v1
lore prepare --models "$MODELS"
```

| Operation | Command |
|---|---|
| Update from a reviewed checkout | `python3 scripts/manage.py update --prefix "$PREFIX" --models "$MODELS"` |
| Restore the previous software generation | `python3 scripts/manage.py rollback --prefix "$PREFIX"` |
| Remove the Codex integration from this profile | `lore uninstall codex` |
| Remove managed software | `python3 scripts/manage.py uninstall --prefix "$PREFIX"` |

Before removal revoke Codex and MCP grants in each project and stop its daemon. Uninstall the integration before the software. [Removal](docs/guide.md#update-rollback-and-removal) leaves notes, project settings and models on disk. Software rollback does not undo edits or disclosures.

## Global options

Place global flags before the command, as in `lore --timeout 2 --verbose search RabbitMQ --json`.

- `--timeout` accepts 1–3600 seconds per local lock wait, SQLite lock wait or Git call. One operation may wait multiple times. Defaults are five seconds for local locks and search SQLite, one second for diagnostic SQLite reads and 30 seconds per Git call.
- `--verbose` writes the command name and elapsed milliseconds to stderr, leaving JSON on stdout. Timing output omits query text, project and paths.
- Lock or Git timeouts return exit code 4. Diagnostics may report an unavailable index while Markdown totals remain readable.

## Diagnostics

```sh
lore stats --json
lore doctor --json
```

In an initialized project, `stats` counts documents by status and visibility and reports how many are current. Passage counts reflect the last available index. Both commands inspect canonical files and SQLite without refreshing the index. This scan can take time on large collections.

`doctor` reports Python and SQLite versions, FTS5 and Git availability and index status. Text index diagnostics do not validate the embedding model. A healthy index reports `ready`. Missing, stale, incompatible or corrupt indexes return code 4 with a suggested action. Document counts remain available via `stats`.

## Development

Run the following development examples from the Lore checkout with uv.

```sh
uv sync --locked
uv run lore --help
uv run lore --version
```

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
export PATH="$PWD/.venv/bin:$PATH"
MODELS="$HOME/.cache/lore/models"
.venv/bin/python -m benchmarks.artifacts "$MODELS" bge-fp32
lore benchmark --models "$MODELS" --corpus benchmarks
```

The default evaluation uses synthetic development data. Switch to an initialized project and keep the same variables to query local files. Search sends nothing to an agent.

```bash
lore recall "Which broker is in use?" --models "$MODELS" --json
lore recall "Which broker is in use?" --models "$MODELS" --shared-only
```

JSON identifies the project, delivered IDs, context and truncation flag. Each passage includes revision, section and sources. Use `--shared-only` to exclude private notes. A conservative 2,000-byte UTF-8 budget including delimiters bounds byte-level BPE token usage. Context may be empty. Verify the requested fact against the sources.

## Further reading

- [Operator guide](docs/guide.md) · [Compatibility](docs/guide.md#compatibility) · [Release notes](docs/notas-versao.md)
- [Implementation plan](docs/plano-implementacao.md) · [Checklist](docs/checklist.md) · [Retrieval goal](docs/retrieval-90.md)
- [Scale results](benchmarks/escala.md) · [Full peer comparison](benchmarks/field-peers.md)
