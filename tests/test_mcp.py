import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from lore import mcp_server
from lore.codex import Note, remember
from lore.mcp_server import Adapter, grant
from lore.recall import recall
from lore.records import Records
from lore.storage import Storage, initialize
from lore.vectors import Provider

pytest.importorskip("mcp")


def test_access(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))

    def project(name: str) -> Records:
        repo = tmp_path / name
        repo.mkdir()
        monkeypatch.chdir(repo)
        initialize(Storage.LOCAL, "same")
        return Records.open(None)

    a = project("a")
    b = project("b")

    def local(root: Path) -> Provider:
        return Provider("test", 2, lambda texts: [[1, 0] for _ in texts])

    monkeypatch.setattr(mcp_server, "local", local)
    private = remember(a, Note(title="Privada", text="RabbitMQ", source="A"))
    identifier = str(private.metadata.id)
    adapter = Adapter(a)
    assert adapter.search("RabbitMQ")["error"]
    grant(a, "shared", tmp_path)
    assert adapter.read(identifier)["error"]
    assert adapter.search("RabbitMQ")["ids"] == []
    grant(a, "all", tmp_path)
    grant(b, "all", tmp_path)
    assert Adapter(b).read(identifier)["error"]
    assert Adapter(b).search("RabbitMQ")["ids"] == []
    assert (
        adapter.read(identifier)["markdown"]
        == a.show(private.metadata.id).render().decode()
    )
    assert (
        adapter.search("RabbitMQ")["context"]
        == recall(a, local(tmp_path), "RabbitMQ").context
    )
    proposal = {
        "project": "same",
        "operation": "noop",
        "reason": "test",
        "base": {identifier: private.revision},
    }
    assert adapter.propose_consolidation(proposal)["requires_review"]
    assert adapter.propose_memory("C", "Test", "D")["requires_review"]
    for args in (("   ", "Test", "D"), ("C", "Test", "  "), ("C", "x\0z", "D")):
        assert adapter.propose_memory(*args)["error"]
    assert len(list(a.files())) == 1
    assert not (a.private.parent / "audit").exists()
    grant(a, "off", None)
    assert adapter.read(identifier)["error"]
    assert adapter.propose_memory("C", "Test", "D")["error"]


def test_stdio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    root = tmp_path / "work"
    root.mkdir()
    monkeypatch.chdir(root)
    initialize(Storage.LOCAL, "sample")
    messages: list[dict[str, Any]] = [
        {
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "clientInfo": {"name": "test", "version": "1"},
                "capabilities": {},
            },
        },
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
        {
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "lore_search_v1",
                "arguments": {"query": "private_text"},
            },
        },
    ]

    messages.append(
        {
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "lore_search_v1",
                "arguments": {"query": ["private_text"]},
            },
        }
    )

    async def exercise() -> dict[int, Any]:
        proc = await asyncio.create_subprocess_exec(
            str(Path(sys.executable).with_name("lore")),
            "mcp",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            assert proc.stdin and proc.stdout and proc.stderr
            replies: dict[int, Any] = {}
            async with asyncio.timeout(25):
                for message in messages:
                    proc.stdin.write(
                        (json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode()
                    )
                    await proc.stdin.drain()
                    if "id" in message:
                        line = await proc.stdout.readline()
                        reply = json.loads(line)
                        assert reply["id"] == message["id"]
                        replies[reply["id"]] = reply
                proc.stdin.close()
                assert await proc.wait() == 0
                assert b"private_text" not in await proc.stderr.read()
                assert "private_text" not in str(replies)
                return replies
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()

    replies = asyncio.run(exercise())
    assert len(replies[2]["result"]["tools"]) == 4
    assert "unavailable" in str(replies[3]["result"])
    assert "unavailable" in str(replies[4]["result"])
