import json
import subprocess
from importlib.metadata import version
from typing import Annotated

import typer
from filelock import Timeout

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
