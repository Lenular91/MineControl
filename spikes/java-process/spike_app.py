"""SPIKE: minimal backend run under `uvicorn --reload` that owns one Minecraft server.

SPIKE_WORK: work dir. SPIKE_SHUTDOWN: "leave" (do nothing) or "stop" (ADR 0002).
On startup, a server recorded by a previous worker is detected (PID + create_time)
instead of starting a second one on the same port.
"""

import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from server_process import Identity, ServerProcess

WORK = Path(os.environ["SPIKE_WORK"])
MODE = os.environ.get("SPIKE_SHUTDOWN", "leave")
STATE = WORK / "reload-state.json"
EVENTS = WORK / "reload-events.jsonl"


def event(**data: object) -> None:
    with EVENTS.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"worker": os.getpid(), **data}) + "\n")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    info = json.loads((WORK / "info.json").read_text())
    server: ServerProcess | None = None
    if STATE.exists():
        previous = Identity(**json.loads(STATE.read_text()))
        if previous.is_alive():
            event(kind="orphan_detected", pid=previous.pid)
        else:
            event(kind="previous_server_gone", pid=previous.pid)
            STATE.unlink()
    if not STATE.exists():
        server = ServerProcess(info["java"], str(WORK / "server.jar"), WORK / "servers" / "reload")
        server.start()
        ready = await run_in_threadpool(server.ready.wait, 180)
        assert server.identity
        STATE.write_text(json.dumps(server.identity.__dict__))
        event(kind="server_started", pid=server.identity.pid, ready=ready)
    yield
    event(kind="worker_shutdown", mode=MODE)
    if server and MODE == "stop":
        code, seconds = await run_in_threadpool(server.stop, 60)
        event(kind="server_stopped", exit_code=code, seconds=round(seconds, 1))
        STATE.unlink(missing_ok=True)


app = FastAPI(lifespan=lifespan)
