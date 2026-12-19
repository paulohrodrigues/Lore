"""Linux, one bounded single-writer service per local project."""

import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from typing import Any, Literal

from filelock import FileLock
from pydantic import BaseModel, ConfigDict, Field

from lore import engine
from lore.recall import recall as recall  # noqa: PLC0414
from lore.records import Records, read_bytes
from lore.runtime import wait_seconds

MAX_BYTES = 16384
QUEUE = 8


class Resources(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    idle: int = Field(default=300, ge=1, le=86400)
    lazy: bool = False


def resources(records: Records) -> Resources:
    path = records.private.parent / "resources.json"
    return (
        Resources.model_validate_json(read_bytes(path))
        if path.exists()
        else Resources()
    )


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    version: int = Field(default=1, strict=True, ge=1, le=1)
    action: Literal["status", "stop", "recall", "warmup"]
    query: str = Field(default="", max_length=2048)
    shared_only: bool = True
    membership: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    budget: int = Field(default=2000, ge=1, le=2000)
    deadline: float


def address(records: Records) -> str:
    if sys.platform != "linux":
        raise ValueError("Daemon disponível em Linux.")
    key = hashlib.sha256(os.fsencode(records.private.absolute())).hexdigest()
    return f"\0lore-v1-{os.getuid()}-{key}"


def verify_peer(conn: socket.socket) -> None:
    uid = struct.unpack(
        "3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    )[1]
    if uid != os.getuid():
        raise PermissionError("Identidade local divergente.")


def receive(conn: socket.socket, deadline: float) -> bytes:
    data = bytearray()
    while len(data) <= MAX_BYTES:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        conn.settimeout(remaining)
        chunk = conn.recv(MAX_BYTES + 1 - len(data))
        if not chunk:
            return bytes(data)
        data.extend(chunk)
    raise ValueError("Mensagem longa.")


def call(records: Records, req: Request) -> dict[str, Any]:
    payload = req.model_dump_json(exclude_none=True).encode()
    if len(payload) > MAX_BYTES or req.deadline <= monotonic():
        raise ValueError("Requisição inválida.")
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(max(0.001, req.deadline - monotonic()))
        conn.connect(address(records))
        verify_peer(conn)
        conn.sendall(payload)
        conn.shutdown(socket.SHUT_WR)
        raw = receive(conn, req.deadline)
        if not raw:
            if monotonic() >= req.deadline:
                raise TimeoutError
            raise ValueError("Daemon closed the request without a result.")
        result: dict[str, Any] = json.loads(raw)
        if result.get("version") != 1 or not result.get("ok"):
            raise ValueError("Serviço indisponível.")
        return result


def ensure(
    records: Records, models: Path, idle: int, deadline: float
) -> dict[str, Any]:
    status = Request(action="status", deadline=deadline)

    def check() -> dict[str, Any]:
        result = call(records, status)
        if (
            result["model_root"]
            != hashlib.sha256(os.fsencode(models.resolve())).hexdigest()
        ):
            raise ValueError("Diretório de modelo divergente.")
        return result

    try:
        return check()
    except ConnectionRefusedError:
        pass
    with FileLock(
        str(records.private.parent / "daemon.lock"),
        timeout=max(0, deadline - monotonic()),
    ):
        try:
            return check()
        except ConnectionRefusedError:
            pass
        proc = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-m",
                "lore.daemon",
                str(models.resolve()),
                str(idle),
            ],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        while monotonic() < deadline and proc.poll() is None:
            try:
                return check()
            except ConnectionRefusedError:
                sleep(0.03)
    raise TimeoutError


def serve(records: Records, models: Path, idle: int) -> None:
    models = models.resolve()
    provider: engine.Runtime | None = None
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(address(records))
        server.listen(QUEUE)
        expires = monotonic() + idle
        while expires > monotonic():
            server.settimeout(max(0.001, expires - monotonic()))
            try:
                conn, _ = server.accept()
            except TimeoutError:
                break
            with conn:
                try:
                    verify_peer(conn)
                    req = Request.model_validate_json(receive(conn, monotonic() + 0.5))
                    if "version" not in req.model_fields_set:
                        continue
                    if req.deadline <= monotonic():
                        continue
                    if req.action in ("recall", "warmup"):
                        if req.action == "recall" and not req.query.strip():
                            raise ValueError
                        choice = engine.selected(records)
                        if provider is None or provider.engine != choice:
                            provider = engine.load(choice, models)
                        if req.deadline <= monotonic():
                            continue
                    if req.action == "recall":
                        if provider is None:
                            raise ValueError
                        token = wait_seconds.set(
                            max(0, min(5, int(req.deadline - monotonic())))
                        )
                        try:
                            output = provider.scoped(
                                membership=req.membership,
                                records=records,
                                query=req.query,
                                shared_only=req.shared_only,
                                budget=req.budget,
                            )
                        finally:
                            wait_seconds.reset(token)
                        result = {
                            "context": output.context,
                            "ids": output.delivered,
                            "truncated": output.truncated,
                            "workspace_error": output.workspace_error,
                        }
                    else:
                        result = {
                            "pid": os.getpid(),
                            "loaded": provider is not None,
                            "loaded_engine": provider.engine if provider else None,
                            "running": True,
                            "idle_seconds": idle,
                            "model_root": hashlib.sha256(
                                os.fsencode(models)
                            ).hexdigest(),
                        }
                    if monotonic() < req.deadline:
                        conn.settimeout(0.1)
                        conn.sendall(
                            json.dumps(
                                {"ok": True, "version": 1, **result}, ensure_ascii=False
                            ).encode()
                        )
                    if req.action in ("warmup", "recall"):
                        expires = monotonic() + idle
                    if req.action == "stop":
                        return
                except Exception:  # noqa: BLE001, S112
                    # Isolate malformed requests and model failures without logging input.
                    continue


if __name__ == "__main__":
    serve(Records.open(None), Path(sys.argv[1]), int(sys.argv[2]))
