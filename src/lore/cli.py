import json
import sqlite3
import subprocess
from collections.abc import Callable, Generator
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

import typer
from filelock import Timeout

from lore import diagnostics, index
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
    try:
        yield Records.open(project)
    except Conflict as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(5) from exc
    except sqlite3.Error as exc:
        typer.echo("Índice indisponível. Tente lore rebuild.", err=True)
        raise typer.Exit(4) from exc
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        subprocess.TimeoutExpired,
        Timeout,
    ) as exc:
        typer.echo(
            "Confira a configuração e os arquivos Markdown do projeto.", err=True
        )
        raise typer.Exit(3) from exc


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
    project: Annotated[str | None, typer.Option()] = None,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Verifica o ambiente e o índice local sem reconstruí-lo."""
    with indexed_project(project) as records:
        result = diagnostics.doctor(records)
        report(result, as_json)
        if not result["ok"]:
            raise typer.Exit(4)
