"""F05 acceptance test. Exercise the installed CLI without importing Lore."""

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

CLI = Path(sys.executable).with_name("lore")
FIXTURE = (Path(__file__).parents[1] / "examples/decisao.md").read_text(
    encoding="utf-8"
)
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux offline harness")


def invoke(repo: Path, *args: str, failure: Path | None = None) -> dict[str, Any]:
    env = os.environ.copy()
    if failure:
        env["PYTHONPATH"] = str(failure)
    result = subprocess.run(
        [CLI, *args, "--json"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if failure:
        assert result.returncode == 3, result.stderr
        assert result.stdout == "" and "injected-link-failure" in result.stderr
        assert "RabbitMQ" not in result.stderr and "Kafka" not in result.stderr
        return {}
    assert result.returncode == 0, result.stderr
    document = json.loads(result.stdout)
    assert document["schema_version"] == 1
    return document


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_offline_memory_lifecycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if os.getenv("LORE_TEST_OFFLINE"):
        # Network namespaces only expose a down loopback. systemd can instead
        # disallow IP sockets altogether via RestrictAddressFamilies.
        for family in (socket.AF_INET, socket.AF_INET6):
            try:
                with socket.socket(family, socket.SOCK_DGRAM) as probe:
                    probe.connect(
                        ("192.0.2.1" if family == socket.AF_INET else "2001:db8::1", 9)
                    )
            except OSError:
                continue
            pytest.fail("Offline test requires isolated networking")

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    failure = tmp_path / "fault"
    failure.mkdir()
    # Inject a failure at atomic publication, after the temporary has been written.
    (failure / "sitecustomize.py").write_text(
        "import sys\n"
        "def fail(event, args):\n"
        "    if event == 'os.link' and str(args[1]).endswith('.md'):\n"
        "        print('injected-link-failure', file=sys.stderr)\n"
        "        raise OSError('simulated write failure')\n"
        "sys.addaudithook(fail)\n"
    )
    projects: list[tuple[Path, Path, Path, str, str]] = []
    for term, visibility in (("RabbitMQ", "private"), ("Kafka", "shared")):
        repo = tmp_path / term / "backend-api"
        repo.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
        source = repo / f"ADR-{term}.md"
        source.write_text(f"A fila de pedidos usa {term}.")
        subprocess.run(["git", "add", source.name], cwd=repo, check=True)
        code_index = digest(repo / ".git/index")
        config = invoke(repo, "init", "--project", "backend-api")
        folder = Path(config["private" if visibility == "private" else "memories"])
        assert folder.resolve().is_relative_to(tmp_path / "data")
        fixture = repo.parent / "input.md"
        fixture.write_text(
            FIXTURE.replace("lore-cobaia", "backend-api")
            .replace("2026-", "2020-")
            .replace("RabbitMQ", term)
            .replace("private", visibility)
            .replace("sources: []", f"sources: [{source.name}]")
        )
        command = ["capture", "--file", str(fixture)]
        if visibility == "shared":
            command.append("--approve-share")
        invoke(repo, *command, failure=failure)
        assert not list(folder.iterdir())
        assert not invoke(repo, "search", term)["results"]
        receipt = invoke(repo, *command)
        key = receipt["id"]
        markdown = folder / f"{key}.md"
        original = digest(markdown)
        result = invoke(repo, "search", term)
        (hit,) = result["results"]
        assert hit["id"] == key and hit["revision"] == receipt["revision"]
        assert hit["visibility"] == visibility and hit["sources"] == [source.name]
        assert term in hit["excerpt"] and term in source.read_text()
        shown = invoke(repo, "show", key)
        assert shown["revision"] == hit["revision"] and term in shown["body"]
        indexes = Path(config["indexes"])
        assert (
            indexes.resolve().is_relative_to(tmp_path / "data")
            and indexes.name == "indexes"
        )
        assert (indexes / "metadata.sqlite").is_file()
        shutil.rmtree(indexes)
        assert invoke(repo, "rebuild")["memories"] == 1
        assert invoke(repo, "search", term) == result and digest(markdown) == original
        projects.append((repo, markdown, indexes, code_index, key))

    assert projects[0][-1] == projects[1][-1]
    assert projects[0][2] != projects[1][2]
    for i, term in enumerate(("RabbitMQ", "Kafka")):
        repo, markdown, indexes, code_index, key = projects[i]
        other = projects[1 - i][0]
        assert invoke(other, "search", term, "--history") == {
            "schema_version": 1,
            "project": "backend-api",
            "results": [],
        }
        assert term not in json.dumps(invoke(other, "show", key, "--history"))
        other_before = invoke(other, "show", key, "--history")
        flags = ["--approve-share"] if i else []
        invoke(repo, "forget", key, "--reason", "Correção da decisão", *flags)
        assert not invoke(repo, "search", term)["results"]
        invalidated = digest(markdown)
        shutil.rmtree(indexes)
        invoke(repo, "rebuild")
        assert not invoke(repo, "search", term)["results"]
        assert invoke(repo, "show", key, "--history")["status"] == "invalidated"
        assert digest(markdown) == invalidated
        assert invoke(other, "show", key, "--history") == other_before
        assert digest(repo / ".git/index") == code_index
        assert (repo / ".git/HEAD").read_text().strip() == "ref: refs/heads/main"
