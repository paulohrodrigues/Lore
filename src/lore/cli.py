import getpass
import json
import os
import sqlite3
import subprocess
import sys
import warnings
from collections.abc import Callable, Generator
from contextlib import contextmanager
from enum import StrEnum
from importlib.metadata import version
from pathlib import Path
from time import monotonic
from typing import Annotated, Any
from uuid import UUID

import typer
from filelock import Timeout

from lore import (
    codex,
    coverage,
    daemon,
    diagnostics,
    engine,
    evolution,
    index,
    mcp_server,
    onboarding,
    workspace_sync,
)
from lore import sync as sharing
from lore import workspaces as ws
from lore.evaluation import benchmark
from lore.memory import Memory
from lore.records import Records, read_bytes
from lore.runtime import wait_seconds
from lore.storage import Conflict, Storage, initialize
from lore.vectors import Provider, local

app = typer.Typer(add_completion=False, rich_markup_mode=None)


class Agent(StrEnum):
    CODEX = "codex"


class Scope(StrEnum):
    OFF = "off"
    SHARED = "shared"
    ALL = "all"


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    timeout: Annotated[
        int | None,
        typer.Option(
            "--timeout",
            min=1,
            max=3600,
            help="Segundos por espera de trava, SQLite ou processo Git.",
        ),
    ] = None,
    verbose: Annotated[
        bool, typer.Option("--verbose", help="Mostra comando e duração em stderr.")
    ] = False,
    show_version: Annotated[
        bool, typer.Option("--version", help="Exibe a versão instalada.")
    ] = False,
) -> None:
    """Lore — memória local e versionada para agentes de desenvolvimento."""
    if show_version:
        typer.echo(f"lore {version('lore')}")
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
        return
    if timeout is not None:
        token = wait_seconds.set(timeout)
        ctx.call_on_close(lambda: wait_seconds.reset(token))
    if verbose:
        started = monotonic()
        command = ctx.invoked_subcommand
        ctx.call_on_close(
            lambda: typer.echo(
                f"lore {command} | {(monotonic() - started) * 1000:.0f} ms", err=True
            )
        )


@contextmanager
def cli_errors(message: str) -> Generator[None]:
    try:
        yield
    except Conflict as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(5) from exc
    except (subprocess.TimeoutExpired, Timeout, TimeoutError) as exc:
        typer.echo("Tempo de espera esgotado.", err=True)
        raise typer.Exit(4) from exc
    except sqlite3.Error as exc:
        if getattr(exc, "sqlite_errorcode", None) in (
            sqlite3.SQLITE_BUSY,
            sqlite3.SQLITE_LOCKED,
        ):
            typer.echo("Índice ocupado. Tente novamente.", err=True)
        else:
            typer.echo("Índice indisponível. Tente lore rebuild.", err=True)
        raise typer.Exit(4) from exc
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        subprocess.CalledProcessError,
    ) as exc:
        typer.echo(message, err=True)
        raise typer.Exit(3) from exc


def setup_prompt(message: str) -> str:
    # Typer writes the final prompt character to stdout even with err=True.
    typer.echo(f"{message}: ", err=True, nl=False)
    return input()


def prompt_remote() -> str:
    message = (
        "Single-project remote (HTTPS or absolute path, blank for workspaces or later)"
    )
    if not sys.stdin.isatty():
        return setup_prompt(message)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            return getpass.getpass(f"{message} [input hidden]: ", stream=sys.stderr)
        except getpass.GetPassWarning:
            raise typer.BadParameter(
                "Cannot disable terminal echo. Use a secure terminal."
            ) from None


def choose_storage() -> Storage:
    typer.echo(
        "Where should Lore store shared memories?\n"
        "  1. Project Git repository (separate branch)\n"
        "  2. Dedicated Git repository\n"
        "  3. Local directory without Git",
        err=True,
    )
    choices = {"1": Storage.ORPHAN, "2": Storage.EXTERNAL, "3": Storage.LOCAL}
    while True:
        choice = setup_prompt("Storage [1-3]").strip()
        if choice in choices:
            return choices[choice]
        typer.echo("Choose 1, 2 or 3.", err=True)


def init_remote(value: str) -> str:
    try:
        return sharing.normalize_remote(value)
    except (ValueError, OSError, RuntimeError):
        raise typer.BadParameter(
            "Use an absolute path or a credential-free HTTPS URL without whitespace.",
            param_hint="--remote",
        ) from None


@app.command()
def init(
    storage: Annotated[
        Storage | None, typer.Option(help="Storage mode for this project.")
    ] = None,
    project: Annotated[str | None, typer.Option(help="Local project label.")] = None,
    remote: Annotated[
        str | None,
        typer.Option(
            help="Bind a single-project Git destination. Implies git-external unless storage is specified."
        ),
    ] = None,
    interactive: Annotated[
        bool,
        typer.Option("--interactive", "-i", help="Prompt for missing setup choices."),
    ] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Initialize local memory without contacting the remote."""
    guided = None
    if (
        not interactive
        and not as_json
        and storage is project is remote is None
        and sys.stdin.isatty()
        and sys.stdout.isatty()
    ):
        with cli_errors("Invalid setup. Run lore setup."):
            guided = onboarding.defaults()
        interactive = guided is not None
    if remote is not None:
        if storage == Storage.LOCAL:
            raise typer.BadParameter(
                "Local storage does not support Git sync.", param_hint="--remote"
            )
        storage = storage or Storage.EXTERNAL
        remote = init_remote(remote)
    if interactive:
        storage = storage or choose_storage()
        if storage == Storage.EXTERNAL and remote is None:
            while True:
                value = prompt_remote()
                if not value:
                    break
                try:
                    remote = init_remote(value)
                    break
                except typer.BadParameter as exc:
                    typer.echo(str(exc), err=True)
        if project is None:
            project = (
                setup_prompt("Project name (blank for existing or default)").strip()
                or None
            )
    with cli_errors("Could not initialize Lore. Check Git and local configuration."):
        result = initialize(storage, project)
        if remote is not None:
            sharing.bind(Records.open(project), remote)
            result["remote"] = remote
    if guided is not None:
        finish_setup(guided)
    if as_json:
        typer.echo(json.dumps(result))
    else:
        typer.echo(f"Memórias ({result['storage']}): {result['memories']}")
        if remote is not None:
            typer.echo(
                "Remote configured locally. Run 'lore sync --pull' to fetch shared notes."
            )


def finish_setup(default: engine.Engine) -> None:
    with indexed_project(None) as records:
        configured = (records.private.parent / "retrieval.json").exists()
        choice = engine.selected(records) if configured else default
        typer.echo(f"Preparing {choice.value} for {records.project}.")
        index.rebuild(records)
        build_index(records, onboarding.models(), choice)
        if not configured:
            engine.configure(records, choice)
        access = setup_prompt(
            "Codex access (shared / all including private / off to revoke / blank to keep unchanged)"
        ).strip()
        if access:
            if access not in {scope.value for scope in Scope}:
                raise typer.BadParameter("Choose shared, all or off. Access unchanged.")
            codex.authorize(records, Scope(access).value, onboarding.models())
            typer.echo(
                "Review SessionStart, UserPromptSubmit, Stop and PreCompact in /hooks in Codex. Run lore install codex if needed."
            )


@app.command()
def setup() -> None:
    """Choose a search model and optionally install the Codex integration."""
    from importlib.util import find_spec

    with cli_errors(
        "Setup failed. Check the model cache, network and Codex configuration."
    ):
        onboarding.managed()
        available = find_spec("llama_cpp") is not None
        choice = engine.Engine.V1
        if available:
            answer = setup_prompt(
                "Search engine [v2 recommended / v1, default v2]"
            ).strip()
            if answer not in ("", "v1", "v2"):
                raise typer.BadParameter("Choose v1 or v2.")
            choice = engine.Engine(answer or "v2")
        else:
            typer.echo(
                "This installation supports v1. Use the managed --v2 update for v2."
            )
        if choice == engine.Engine.V2:
            typer.echo(
                "EmbeddingGemma (~334 MB). Review terms at https://huggingface.co/ggml-org/embeddinggemma-300M-GGUF"
            )
        else:
            typer.echo("BGE-M3 (~2.3 GB). https://huggingface.co/BAAI/bge-m3")
        if not typer.confirm(
            "Download or verify this model for local search?", default=False
        ):
            raise typer.Abort()
        integration = typer.confirm(
            "Install the Codex hook and skills without granting access?", default=False
        )
        typer.echo("Preparing the model...")
        onboarding.configure(choice, integration)
        if integration:
            typer.echo(
                "Review SessionStart, UserPromptSubmit, Stop and PreCompact in /hooks in Codex."
            )
        typer.echo("Ready. Run lore init in your project.")


@app.command()
def update() -> None:
    """Install the latest stable GitHub release in the default managed prefix."""
    with cli_errors("Update failed. Check GitHub access and the managed installation."):
        if not onboarding.update():
            typer.echo("No newer stable release.")


def handle_record(
    operation: Callable[[], Memory], as_json: bool, *, full: bool
) -> None:
    with cli_errors(
        "Registro indisponível ou inválido. Confira o projeto, o arquivo e possíveis segredos."
    ):
        record = operation()
    if as_json:
        result = record.metadata.model_dump(mode="json")
        result["revision"] = record.revision
        if full:
            result["body"] = record.body
        typer.echo(json.dumps(result))
    elif full:
        typer.echo(record.render().decode(), nl=False)
    else:
        typer.echo(str(record.metadata.id))


@app.command()
def capture(
    file: Annotated[
        Path, typer.Option("--file", help="Arquivo Markdown com cabeçalho YAML.")
    ],
    project: Annotated[str | None, typer.Option()] = None,
    approve_share: Annotated[bool, typer.Option("--approve-share")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Registra uma memória após validar seu conteúdo e visibilidade."""
    handle_record(
        lambda: Records.open(project).capture(file, approve_share), as_json, full=False
    )


@app.command()
def show(
    identifier: UUID,
    history: Annotated[bool, typer.Option("--history")] = False,
    project: Annotated[str | None, typer.Option()] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Lê uma memória pelo UUID no projeto atual."""
    handle_record(
        lambda: Records.open(project).show(identifier, history=history),
        as_json,
        full=True,
    )


@contextmanager
def indexed_project(project: str | None) -> Generator[Records]:
    with cli_errors("Confira a configuração e os arquivos Markdown do projeto."):
        yield Records.open(project)


@app.command()
def search(
    query: str,
    history: Annotated[bool, typer.Option("--history")] = False,
    project: Annotated[str | None, typer.Option()] = None,
    top_k: Annotated[int, typer.Option("--top-k", min=1, max=100)] = 10,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Busca termos nas memórias vigentes do projeto."""
    with indexed_project(project) as records:
        results = index.search(records, query, top_k, history=history)
        if as_json:
            typer.echo(
                json.dumps(
                    {
                        "schema_version": 1,
                        "project": records.project,
                        "results": results,
                    }
                )
            )
        else:
            for hit in results:
                label = f"({hit['status']}) " if history else ""
                typer.echo(f"{label}{hit['title']} [{hit['id']}]\n{hit['excerpt']}")


@app.command()
def rebuild(
    project: Annotated[str | None, typer.Option()] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Reconstrói o índice textual local a partir dos arquivos Markdown."""
    with indexed_project(project) as records:
        stats = index.rebuild(records)
        if as_json:
            typer.echo(
                json.dumps({"schema_version": 1, "project": records.project, **stats})
            )
        else:
            typer.echo(f"{stats['memories']} memórias, {stats['chunks']} trechos.")


@app.command()
def forget(
    identifier: UUID,
    reason: Annotated[
        str, typer.Option("--reason")
    ] = "Invalidação solicitada pelo usuário",
    project: Annotated[str | None, typer.Option()] = None,
    approve_share: Annotated[bool, typer.Option("--approve-share")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Invalida a memória sem apagar o Markdown ou o histórico Git."""
    handle_record(
        lambda: Records.open(project).forget(identifier, reason, approve_share),
        as_json,
        full=False,
    )


def report(values: dict[str, Any], as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(values))
    else:
        for key, value in values.items():
            if key != "schema_version" and value is not None:
                typer.echo(f"{key} = {value}")


@app.command()
def stats(
    project: Annotated[str | None, typer.Option()] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Conta memórias e trechos sem atualizar o índice."""
    with indexed_project(project) as records:
        report(diagnostics.stats(records), as_json)


@app.command()
def doctor(
    installation: Annotated[bool, typer.Option("--installation")] = False,
    project: Annotated[str | None, typer.Option()] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Check this project or verify the managed installation and configured model."""
    if installation:
        with cli_errors("Check the managed installation and rerun lore setup."):
            status = onboarding.diagnose()
            report(status, as_json)
            if not status["ok"]:
                raise typer.Exit(4)
        return
    with indexed_project(project) as records:
        result = diagnostics.doctor(records)
        report(result, as_json)
        if not result["ok"]:
            raise typer.Exit(4)


def load_provider(models: Path) -> Provider:
    try:
        return local(models)
    except (ImportError, RuntimeError, OSError, ValueError) as exc:
        typer.echo(
            "Confira as dependências nativas e os arquivos locais do BGE-M3.", err=True
        )
        raise typer.Exit(3) from exc


config_app = typer.Typer(help="Configure retrieval for this project.")
app.add_typer(config_app, name="config")


@config_app.command("set")
def set_engine(key: str, value: engine.Engine) -> None:
    """Select the engine for local recall and authorized Codex requests."""
    if key != "retrieval.engine":
        raise typer.BadParameter("Expected retrieval.engine")
    with indexed_project(None) as records:
        engine.configure(records, value)
        typer.echo(value.value)


@config_app.command("get")
def get_engine(key: str) -> None:
    """Show the project's configured retrieval engine."""
    if key != "retrieval.engine":
        raise typer.BadParameter("Expected retrieval.engine")
    with indexed_project(None) as records:
        typer.echo(engine.selected(records).value)


@app.command()
def prepare(models: Annotated[Path, typer.Option("--models")]) -> None:
    """Build or validate this project's vector index without exposing passages."""
    with indexed_project(None) as records:
        build_index(records, models, engine.selected(records))


def build_index(records: Records, models: Path, choice: engine.Engine) -> None:
    from lore.snapshot import snapshot

    provider = (
        load_provider(models)
        if choice == engine.Engine.V1
        else engine.load(choice, models).documents
    )
    with snapshot(records, provider) as view:
        count = view.index.ntotal
    counts: dict[str, int] = {}
    member = ws.membership(records)
    if member:
        for level in member.levels():
            with snapshot(ws.store(records, member, level), provider) as view:
                counts[level] = view.index.ntotal
    typer.echo(
        json.dumps(
            {
                "engine": choice,
                "sections": count,
                **({"inherited": counts} if member else {}),
            }
        )
    )


@app.command("codex-recall")
def codex_recall(
    query: str, alternative: Annotated[str | None, typer.Argument()] = None
) -> None:
    """Try up to two focused queries under this project's Codex grant."""
    with cli_errors("Authorized lookup failed. Check the project and Codex grant."):
        result = codex.authorized_recall(
            [query] if alternative is None else [query, alternative],
            monotonic() + wait_seconds.get(30),
        )
        if result is None:
            raise Conflict("Codex access is unavailable or has changed.")
        typer.echo(result or "No matching evidence.")


@app.command("recall")
def recall_command(
    query: str,
    models: Annotated[
        Path, typer.Option("--models", help="Diretório local com bge-full.")
    ],
    project_only: Annotated[bool, typer.Option("--project-only")] = False,
    service: Annotated[
        bool, typer.Option("--daemon", help="Inicia ou reutiliza o daemon local.")
    ] = False,
    project: Annotated[str | None, typer.Option()] = None,
    shared_only: Annotated[bool, typer.Option("--shared-only")] = False,
    budget: Annotated[int, typer.Option("--budget", min=1, max=2000)] = 2000,
    explain: Annotated[
        bool,
        typer.Option(
            "--explain",
            help="Explain local v2 project selection without rejected text.",
        ),
    ] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Recupera contexto local com FTS5 e vetores, sem chamar um agente."""
    trace: dict[str, Any] = {}
    if explain and service:
        raise typer.BadParameter("Use --explain without --daemon.")
    with indexed_project(project) as records:
        membership = None if project_only else ws.token(records)
        if service:
            deadline = monotonic() + wait_seconds.get(30)
            daemon.ensure(records, models, daemon.resources(records).idle, deadline)
            response = daemon.call(
                records,
                daemon.Request(
                    action="recall",
                    membership=membership,
                    query=query,
                    shared_only=shared_only,
                    deadline=deadline,
                    budget=budget,
                ),
            )
            context = response["context"]
            ids = response["ids"]
            truncated = response["truncated"]
        else:
            choice = engine.selected(records)
            if explain and (choice != engine.Engine.V2 or membership):
                raise typer.BadParameter(
                    "Explanations require v2 and --project-only for workspace members."
                )
            if choice == engine.Engine.V1:
                v1 = load_provider(models)
                runtime = engine.Runtime(choice, v1, v1)
            else:
                runtime = engine.load(choice, models)
            if explain:
                from lore.v2 import retrieve

                result = retrieve(
                    records,
                    runtime.documents,
                    runtime.queries,
                    query,
                    budget=budget,
                    shared_only=shared_only,
                    trace=trace,
                )
                if engine.selected(records) != choice:
                    raise Conflict("Retrieval engine changed during search. Retry.")
            else:
                result = runtime.scoped(
                    records,
                    query,
                    membership=membership,
                    budget=budget,
                    shared_only=shared_only,
                )
            context = result.context
            ids = result.delivered
            truncated = result.truncated
        if membership and membership != ws.token(records):
            raise Conflict("Workspace changed during retrieval.")
        if as_json:
            typer.echo(
                json.dumps(
                    {
                        "schema_version": 1,
                        "project": records.project,
                        "context": context,
                        "ids": ids,
                        "truncated": truncated,
                        **({"explanation": trace} if explain else {}),
                    },
                    ensure_ascii=False,
                )
            )
        else:
            if explain:
                typer.echo(json.dumps(trace, indent=2), err=True)
            typer.echo(context, nl=False)
            if truncated:
                typer.echo("Contexto limitado.", err=True)


@app.command("benchmark")
def benchmark_command(
    models: Annotated[Path, typer.Option("--models")],
    corpus: Annotated[Path, typer.Option("--corpus")] = Path("benchmarks"),
    reserved: Annotated[
        bool,
        typer.Option(
            "--reserved", help="Usa o conjunto reservado após revisão dos rótulos."
        ),
    ] = False,
) -> None:
    """Compara FTS5, vetores, fusão e contexto entregue no corpus fixado."""
    with cli_errors("Confira o corpus e os modelos locais."):
        typer.echo(
            json.dumps(
                benchmark(corpus, load_provider(models), "test" if reserved else "dev"),
                indent=2,
            )
        )


@app.command()
def resources(
    idle: Annotated[int | None, typer.Option("--idle", min=1, max=86400)] = None,
    lazy: Annotated[bool | None, typer.Option("--lazy/--warmup")] = None,
) -> None:
    """Show or set project defaults for future local daemon launches."""
    with indexed_project(None) as records, codex.session_lock(records):
        current = daemon.resources(records)
        if idle is not None or lazy is not None:
            current = daemon.Resources(
                idle=current.idle if idle is None else idle,
                lazy=current.lazy if lazy is None else lazy,
            )
            codex.atomic(
                records.private.parent / "resources.json",
                current.model_dump_json().encode(),
            )
        typer.echo(current.model_dump_json())


@app.command()
def start(
    models: Annotated[Path, typer.Option("--models")],
    idle: Annotated[int | None, typer.Option("--idle", min=1, max=86400)] = None,
) -> None:
    """Inicia o daemon do projeto. O modelo carrega na primeira consulta."""
    with indexed_project(None) as records:
        typer.echo(
            json.dumps(
                daemon.ensure(
                    records,
                    models,
                    idle or daemon.resources(records).idle,
                    monotonic() + wait_seconds.get(5),
                )
            )
        )


@app.command("hook-status")
def hook_status(explain: Annotated[bool, typer.Option("--explain")] = False) -> None:
    """Show the latest local startup and prompt outcomes without memory content."""
    with indexed_project(None) as records:
        typer.echo(
            json.dumps(
                codex.explain_delivery(records)
                if explain
                else codex.hook_status(records)
            )
        )


@app.command()
def status() -> None:
    """Mostra o estado do daemon local."""
    with indexed_project(None) as records:
        try:
            result = daemon.call(
                records,
                daemon.Request(
                    action="status", deadline=monotonic() + wait_seconds.get(5)
                ),
            )
        except ConnectionRefusedError:
            result = {"running": False}
        typer.echo(json.dumps(result))


@app.command()
def stop() -> None:
    """Encerra o daemon do projeto."""
    with indexed_project(None) as records:
        try:
            daemon.call(
                records,
                daemon.Request(
                    action="stop", deadline=monotonic() + wait_seconds.get(5)
                ),
            )
        except ConnectionRefusedError:
            pass
        typer.echo(json.dumps({"running": False}))


@app.command()
def similar(
    models: Annotated[Path, typer.Option("--models")],
    minimum: Annotated[float, typer.Option(min=0, max=1)] = 0.8,
) -> None:
    """Suggest private decision overlaps for a JSON note array without writing."""
    from lore.overlap import compare

    with indexed_project(None) as records:
        codex.private_access(records)
        data = sys.stdin.buffer.read(65537)
        runtime = engine.load(engine.selected(records), models)
        typer.echo(json.dumps(compare(records, data, runtime.documents, minimum)))


@app.command()
def audit_session() -> None:
    """Compare a JSON topic inventory on stdin with project decisions."""
    with indexed_project(None) as records:
        typer.echo(
            json.dumps(
                coverage.audit(
                    records, os.getenv("CODEX_THREAD_ID"), sys.stdin.buffer.read(65537)
                )
            )
        )


@app.command()
def auto_capture(
    action: str = typer.Argument("status"),
    confirmed: bool = typer.Option(False, "--confirmed"),
) -> None:
    """Manage private Codex decisions (on, off, status, stage, review, correct, flush, discard)."""
    if action not in (
        "on",
        "off",
        "status",
        "stage",
        "review",
        "correct",
        "flush",
        "discard",
    ):
        raise typer.BadParameter("Unknown capture action.")
    if confirmed != (action == "correct"):
        raise typer.BadParameter("Use --confirmed only for an explicit correction.")
    with indexed_project(None) as records:
        data = sys.stdin.buffer.read(65537) if action in ("stage", "correct") else b""
        typer.echo(
            json.dumps(
                codex.auto_capture(records, action, os.getenv("CODEX_THREAD_ID"), data)
            )
        )


@app.command()
def checkpoints(action: str = typer.Argument("status")) -> None:
    """Manage private Git checkpoints for Codex (on, off, status, list)."""
    if action not in ("on", "off", "status", "list"):
        raise typer.BadParameter("Expected on, off, status or list.")
    with indexed_project(None) as records:
        typer.echo(
            json.dumps(codex.checkpoints(records, action, os.getenv("CODEX_THREAD_ID")))
        )


@app.command()
def remember() -> None:
    """Capture a private decision or a batch of decisions from JSON stdin."""
    with indexed_project(None) as records:
        data = sys.stdin.buffer.read(65537)
        if len(data) > 65536:
            raise ValueError
        if data.lstrip().startswith(b"["):
            typer.echo(json.dumps(codex.remember_batch(records, data)))
            return
        memory = codex.remember(records, codex.Note.model_validate_json(data))
        typer.echo(
            json.dumps({"id": str(memory.metadata.id), "revision": memory.revision})
        )


@app.command()
def install(
    agent: Agent, home: Annotated[Path | None, typer.Option("--home")] = None
) -> None:
    """Instala a skill e o hook, sem conceder acesso às memórias."""
    with cli_errors("Instalação incompleta. Confira a pasta e hooks.json."):
        codex.install(
            home or Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        )
        typer.echo(
            "Review SessionStart, UserPromptSubmit, Stop and PreCompact in /hooks in Codex. Grant access per project with lore agent-access."
        )


@app.command("agent-access")
def agent_access(
    agent: Agent,
    scope: Scope,
    workspace: Annotated[bool, typer.Option("--workspace")] = False,
    models: Annotated[Path | None, typer.Option("--models")] = None,
) -> None:
    """Permite ao Codex receber contexto deste projeto ou revoga a permissão."""
    with indexed_project(None) as records:
        codex.authorize(records, scope.value, models, workspace=workspace)
        typer.echo(scope.value)


@app.command()
def uninstall(
    agent: Annotated[Agent | None, typer.Argument()] = None,
    home: Annotated[Path | None, typer.Option("--home")] = None,
) -> None:
    """Remove the managed installation or only the specified integration."""
    if agent is None:
        if home is not None:
            raise typer.BadParameter("--home requires codex.")
        with cli_errors("Could not remove the managed installation."):
            onboarding.managed()
            typer.confirm(
                "Remove Lore and its current Codex integration? Memories, access settings and models will remain.",
                abort=True,
            )
            onboarding.remove()
            typer.echo("Lore removed.")
        return
    with cli_errors("Confira a pasta e hooks.json."):
        codex.install(
            home or Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")),
            remove=True,
        )


@app.command()
def git_history(
    limit: Annotated[int, typer.Option(min=1, max=50)] = 20,
    confirm: Annotated[bool, typer.Option("--confirm")] = False,
) -> None:
    """Preview local commit subjects or import reviewed JSON decisions from stdin."""
    from lore.history import import_history, inspect_history

    with indexed_project(None) as records:
        if confirm:
            typer.echo(
                json.dumps(import_history(records, limit, sys.stdin.buffer.read(65537)))
            )
        else:
            typer.echo(
                json.dumps(
                    [note.model_dump() for note in inspect_history(records, limit)]
                )
            )


@app.command()
def duplicate_decisions() -> None:
    """List conservative consolidation proposals for identical private decisions."""
    with indexed_project(None) as records:
        typer.echo(
            json.dumps(
                [plan.model_dump(mode="json") for plan in evolution.duplicates(records)]
            )
        )


@app.command()
def decision_updates() -> None:
    """Suggest revision-bound private replacements for review."""
    with indexed_project(None) as records:
        typer.echo(
            json.dumps(
                [plan.model_dump(mode="json") for plan in evolution.updates(records)]
            )
        )


@app.command()
def consolidate(
    proposal: Annotated[Path | None, typer.Option("--proposal")] = None,
    approve: Annotated[str | None, typer.Option("--approve")] = None,
    reject: Annotated[bool, typer.Option("--reject")] = False,
    shared: Annotated[bool, typer.Option("--shared")] = False,
    resume: Annotated[bool, typer.Option("--resume")] = False,
    limit: Annotated[int, typer.Option("--limit", min=1, max=12)] = 12,
) -> None:
    """Lista lotes ou revisa uma proposta JSON antes de aplicá-la."""
    with indexed_project(None) as records:
        if proposal or resume:
            plan = (
                evolution.Proposal.model_validate_json(read_bytes(proposal))
                if proposal
                else None
            )
            result: object = evolution.consolidate(
                records,
                plan,
                approve=approve,
                reject=reject,
                share=shared,
                resume=resume,
            )
        else:
            if approve or reject:
                raise ValueError
            result = evolution.groups(records, limit, shared=shared)
        typer.echo(json.dumps(result, indent=2, ensure_ascii=False))


@app.command("sync")
def sync_command(
    remote: Annotated[str | None, typer.Option("--remote")] = None,
    approve: Annotated[str | None, typer.Option("--approve")] = None,
    resume: Annotated[bool, typer.Option("--resume")] = False,
    pull: Annotated[bool, typer.Option("--pull")] = False,
) -> None:
    """Revise o diff local. Use --approve para enviar ou --pull apenas para receber."""
    with indexed_project(None) as records:
        if remote:
            if approve or resume or pull:
                raise ValueError
            sharing.bind(records, remote)
        typer.echo(
            json.dumps(
                sharing.sync(records, approve=approve, resume=resume, pull=pull),
                ensure_ascii=False,
                indent=2,
            )
        )


@app.command("mcp-access")
def mcp_access(
    scope: Scope, models: Annotated[Path | None, typer.Option("--models")] = None
) -> None:
    """Autoriza o servidor MCP local separadamente do hook Codex."""
    with indexed_project(None) as records:
        mcp_server.grant(records, scope.value, models)
        typer.echo(scope.value)


@app.command("mcp")
def mcp_command() -> None:
    """Atende o projeto atual por MCP em stdio, sem aplicar propostas."""
    with indexed_project(None) as records:
        try:
            mcp_server.serve(records)
        except ImportError as exc:
            typer.echo("Instale o grupo native para usar MCP.", err=True)
            raise typer.Exit(3) from exc


workspace_app = typer.Typer(
    help="Manage shared workspace decisions and optional global preferences."
)
app.add_typer(workspace_app, name="workspace")


@workspace_app.command("join")
def join_workspace(
    name: str, include_global: Annotated[bool, typer.Option("--include-global")] = False
) -> None:
    """Join one named workspace. No remote is contacted."""
    with indexed_project(None) as records:
        member = ws.join(records, name, include_global)
        typer.echo(member.name)


@workspace_app.command("leave")
def leave_workspace() -> None:
    """Detach without deleting notes or remote bindings."""
    with indexed_project(None) as records:
        ws.leave(records)


@workspace_app.command("status")
def workspace_status() -> None:
    """Inspect membership and shared directories."""
    with indexed_project(None) as records, ws.lock(records):
        member = ws.membership(records)
        paths = (
            {
                level: str(ws.store(records, member, level).shared)
                for level in member.levels()
            }
            if member
            else {}
        )
        typer.echo(
            json.dumps(
                {
                    "project": records.project,
                    "workspace": member.name if member else None,
                    "paths": paths,
                }
            )
        )


@workspace_app.command("add")
def add_workspace_note(
    level: ws.Level,
    title: Annotated[str, typer.Option()],
    text: Annotated[str, typer.Option()],
    source: Annotated[str, typer.Option()],
    subject: Annotated[str | None, typer.Option()] = None,
    approve_share: Annotated[bool, typer.Option("--approve-share")] = False,
) -> None:
    """Save a reviewed shared note in the selected scope."""
    with indexed_project(None) as records:
        item = ws.add(
            records,
            level,
            codex.Note(title=title, text=text, source=source),
            subject,
            approve_share,
        )
        typer.echo(json.dumps({"id": str(item.metadata.id), "revision": item.revision}))


@workspace_app.command("show")
def show_workspace_note(
    level: ws.Level,
    identifier: UUID,
    history: Annotated[bool, typer.Option("--history")] = False,
) -> None:
    """Print a shared note with its provenance."""
    with indexed_project(None) as records, ws.lock(records):
        item = ws.store(records, ws.require(records), level).show(
            identifier, history=history
        )
        if item.metadata.visibility != "shared":
            raise Conflict("Expected a shared note.")
        typer.echo(item.render().decode(), nl=False)


@workspace_app.command("forget")
def forget_workspace_note(
    level: ws.Level,
    identifier: UUID,
    reason: Annotated[str, typer.Option()],
    approve_share: Annotated[bool, typer.Option("--approve-share")] = False,
) -> None:
    """Invalidate a shared decision across projects using this scope."""
    with indexed_project(None) as records, ws.lock(records):
        if not approve_share:
            raise Conflict("Use --approve-share to invalidate shared notes.")
        item = ws.store(records, ws.require(records), level).forget(
            identifier, reason, True, origin_private=ws.private_ids(records)
        )
        typer.echo(str(item.metadata.id))


@workspace_app.command("sync")
def sync_workspace(
    target: workspace_sync.Target,
    remote: Annotated[str | None, typer.Option("--remote")] = None,
    approve: Annotated[str | None, typer.Option("--approve")] = None,
    resume: Annotated[bool, typer.Option("--resume")] = False,
    pull: Annotated[bool, typer.Option("--pull")] = False,
) -> None:
    """Preview one scope. Bind --remote first, then --pull or --approve REVIEW."""
    with indexed_project(None) as records:
        result = workspace_sync.synchronize(
            records, target, remote=remote, approve=approve, resume=resume, pull=pull
        )
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
