import json
import socket
import subprocess
import sys
from pathlib import Path
from threading import Thread
from time import sleep

import pytest

from benchmarks.hook import EVENT, MARKER, probe

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux IPC prototype")


@pytest.mark.parametrize("mode", ["fixed", "slow", "invalid", "missing", "permissions"])
def test_hook(tmp_path: Path, mode: str) -> None:
    path = tmp_path / "ipc"
    with socket.socket(socket.AF_UNIX) as server:
        server.settimeout(4)

        def serve() -> None:
            conn, _ = server.accept()
            with conn:
                assert conn.recv(32) == b"probe"
                if mode == "slow":
                    sleep(0.6)
                    return
                conn.sendall(b"unknown" if mode == "invalid" else MARKER.encode())

        thread = Thread(target=serve)
        if mode == "permissions":
            server.bind(str(path))
            server.listen()
            server.setblocking(False)
            tmp_path.chmod(0o755)
            assert probe(path) == {}
            with pytest.raises(BlockingIOError):
                server.accept()
            tmp_path.chmod(0o700)
        elif mode != "missing":
            server.bind(str(path))
            server.listen()
            thread.start()
        result = subprocess.run(
            [sys.executable, "-m", "benchmarks.hook", str(path)],
            input=json.dumps({"hook_event_name": EVENT, "prompt": "PRIVATE"}),
            text=True,
            capture_output=True,
            timeout=3,
            check=True,
        )
        if thread.ident is not None:
            thread.join()
        assert not result.stderr
        expected = (
            {
                "hookSpecificOutput": {
                    "hookEventName": EVENT,
                    "additionalContext": f"Código sintético {MARKER}",
                }
            }
            if mode == "fixed"
            else {}
        )
        assert json.loads(result.stdout) == expected
