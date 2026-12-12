import json
import subprocess
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from typing import Annotated
from uuid import UUID

import typer
from filelock import Timeout

from lore.memory import Memory
from lore.records import Records
from lore.storage import Conflict, Storage, initialize

app = typer.Typer(add_completion=False, rich_markup_mode=None)


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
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


@app.command()
def init(
    storage: Annotated[
        Storage | None, typer.Option(help="Estratégia de armazenamento.")
    ] = None,
    project: Annotated[str | None, typer.Option(help="Nome local do projeto.")] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Inicializa a memória do projeto sem sincronizar com o remoto."""
    try:
        result = initialize(storage, project)
    except Conflict as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(5) from exc
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.TimeoutExpired,
        Timeout,
    ) as exc:
        typer.echo("Falha ao acessar Git ou configuração local.", err=True)
        raise typer.Exit(3) from exc
    typer.echo(
        json.dumps(result)
        if as_json
        else f"Memórias ({result['storage']}): {result['memories']}"
    )


def handle_record(
    operation: Callable[[], Memory], as_json: bool, *, full: bool
) -> None:
    try:
        record = operation()
    except Conflict as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(5) from exc
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        subprocess.TimeoutExpired,
        Timeout,
    ) as exc:
        typer.echo(
            "Registro indisponível ou inválido. Confira o projeto, o arquivo e possíveis segredos.",
            err=True,
        )
        raise typer.Exit(3) from exc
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
    project: Annotated[str | None, typer.Option()] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Lê uma memória pelo UUID no projeto atual."""
    handle_record(lambda: Records.open(project).show(identifier), as_json, full=True)
