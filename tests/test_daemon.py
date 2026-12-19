import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, sleep

import pytest

from lore.daemon import MAX_BYTES, Request, address, call, ensure
from lore.records import Records
from lore.storage import Storage, initialize

pytestmark = pytest.mark.skipif(
    sys.platform != "linux", reason="Linux socket peer identity"
)


def test_lifecycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)
    initialize(Storage.LOCAL, None)
    records = Records.open(None)
    link = tmp_path / "link"
    link.symlink_to(tmp_path)

    def start() -> int:
        return int(ensure(records, link, 10, monotonic() + 8)["pid"])

    def request(action: str) -> Request:
        return Request.model_validate(
            {"version": 1, "action": action, "deadline": monotonic() + 3}
        )

    with ThreadPoolExecutor(2) as pool:
        first, second = [
            job.result() for job in (pool.submit(start), pool.submit(start))
        ]
    try:
        assert first == second
        link.unlink()
        link.symlink_to(repo)
        with pytest.raises(ValueError):
            ensure(records, link, 10, monotonic() + 2)
        assert ensure(records, tmp_path, 10, monotonic() + 2)["pid"] == first
        with pytest.raises(ValueError):
            ensure(records, tmp_path / "different", 10, monotonic() + 2)
        for data in [
            b'{"version":true,"action":"stop","deadline":1e9}',
            b'{"version":1.0,"action":"stop","deadline":1e9}',
            b'{"version":2,"action":"stop","deadline":1e9}',
            b"?" * (MAX_BYTES + 1),
            b"unparsed",
            b'{"action":"stop","deadline":0}',
        ]:
            with socket.socket(socket.AF_UNIX) as conn:
                conn.settimeout(2)
                conn.connect(address(records))
                conn.sendall(data)
                conn.shutdown(socket.SHUT_WR)
                assert not conn.recv(1)
        assert call(records, request("status"))["pid"] == first
        with pytest.raises(ValueError):
            call(
                records,
                Request(action="recall", deadline=monotonic() + 2, query="private"),
            )
    finally:
        call(records, request("stop"))
    sleep(0.1)
    assert ensure(records, tmp_path, 1, monotonic() + 8)["pid"] != first
    sleep(0.55)
    assert call(records, request("status"))["idle_seconds"] == 1
    sleep(0.85)
    with pytest.raises(ConnectionRefusedError):
        call(records, request("status"))


def test_peer(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    from lore.daemon import verify_peer

    left, right = socket.socketpair()
    with left, right:
        verify_peer(left)
        foreign = os.getuid() + 1
        monkeypatch.setattr(os, "getuid", lambda: foreign)
        with pytest.raises(PermissionError):
            verify_peer(left)
