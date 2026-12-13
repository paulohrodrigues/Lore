"""Linux-only synthetic Codex hook experiment. Never send the prompt to IPC."""

import json
import os
import socket
import struct
import sys
from pathlib import Path

EVENT = "UserPromptSubmit"
MARKER = "LORE-89136"


def probe(path: Path, timeout: float = 0.25) -> dict[str, object]:
    if sys.platform != "linux":
        return {}
    try:
        parent = path.parent.lstat()
        if (
            parent.st_uid != os.getuid()
            or parent.st_mode & 0o077
            or path.parent.is_symlink()
        ):
            return {}
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(timeout)
            client.connect(str(path))
            cred = client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
            if struct.unpack("3i", cred)[1] != os.getuid():
                return {}
            client.sendall(b"probe")
            if client.recv(32) != MARKER.encode():
                return {}
    except OSError:
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": EVENT,
            "additionalContext": f"Código sintético {MARKER}",
        }
    }


def main() -> None:
    try:
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            return
        event = json.loads(raw)
        if (
            isinstance(event, dict)
            and "hook_event_name" in event
            and event["hook_event_name"] == EVENT
        ):
            print(json.dumps(probe(Path(sys.argv[1]))))
    except (ValueError, RecursionError, IndexError, OSError):
        pass


if __name__ == "__main__":
    main()
