"""Live console output of a server, on a WebSocket (ADR 0010, ADR 0015).

``/ws/servers/{server_id}/console`` sends JSON messages, never takes commands
(they go through ``POST /api/v1/servers/{id}/console/commands``):

- ``snapshot``: everything to show, replacing what was shown before. Sent on
  connection, after a new run starts, or when the reader fell behind.
  ``source`` says where the lines come from: ``memory`` (output since
  MineControl started), ``log_file`` (``logs/latest.log``: an earlier run) or
  ``none``;
- ``lines``: lines to add, in order (possibly none, when only ``live``
  changed);
- ``error``: the server does not exist; the socket is then closed (4404).

Every message carries ``run`` and ``after`` (the last line number sent). A
reader that reconnects passes them back as query parameters and only gets
what it missed (or a snapshot if that is no longer possible).

Lines are grouped: at most one message every ``BATCH_DELAY`` seconds, of at
most ``MAX_BATCH`` lines, so a chatty server does not flood the browser.
"""

import asyncio
import re
from typing import Annotated, Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from minecontrol.db.database import Database
from minecontrol.db.models import Server
from minecontrol.services.console import ConsoleHub, ConsoleReader, ConsoleUpdate

router = APIRouter()

BATCH_DELAY = 0.1  # seconds
MAX_BATCH = 500  # lines per message
NOT_FOUND_CLOSE_CODE = 4404
_SERVER_ID = re.compile(r"^[0-9a-f]{32}$")


@router.websocket("/ws/servers/{server_id}/console")
async def console_output(
    websocket: WebSocket,
    server_id: str,
    run: Annotated[int | None, Query(ge=0)] = None,
    after: Annotated[int, Query(ge=0)] = 0,
) -> None:
    await websocket.accept()
    if not await run_in_threadpool(_exists, websocket.app.state.database, server_id):
        await websocket.send_json(
            {"type": "error", "code": "server_not_found", "message": "Server not found."}
        )
        await websocket.close(NOT_FOUND_CLOSE_CODE)
        return

    hub: ConsoleHub = websocket.app.state.console
    reader = ConsoleReader(hub, websocket.app.state.layout)
    subscription = hub.subscribe(server_id)  # before the first read: no line is missed
    closed = asyncio.ensure_future(_closed(websocket))
    try:
        first, live = True, None
        while True:
            update = await run_in_threadpool(reader.update, server_id, run=run, after=after)
            if first or update.snapshot or update.lines or update.live != live:
                await _send(websocket, update)
            first, live, run, after = False, update.live, update.run, update.after

            changed = asyncio.ensure_future(subscription.wait())
            try:
                await asyncio.wait({changed, closed}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                await _drop(changed)
            if closed.done():
                return
            await asyncio.sleep(BATCH_DELAY)  # let more lines arrive
    except (WebSocketDisconnect, RuntimeError):
        return  # the reader left while we were sending
    finally:
        subscription.close()
        await _drop(closed)


def _exists(database: Database, server_id: str) -> bool:
    if not _SERVER_ID.fullmatch(server_id):
        return False
    with database.session() as session:
        return session.get(Server, server_id) is not None


async def _drop(task: asyncio.Future[None]) -> None:
    """Cancel a task and wait for its end, whatever it is.

    ``wait`` lets our own cancellation through: suppressing ``CancelledError``
    would hide it, and ``gather`` can put the task's in its place.
    """
    task.cancel()
    await asyncio.wait({task})
    if not task.cancelled():
        task.exception()  # read, so that asyncio does not report it as lost


async def _closed(websocket: WebSocket) -> None:
    """Returns when the reader leaves; anything it sends is ignored."""
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return


async def _send(websocket: WebSocket, update: ConsoleUpdate) -> None:
    lines = [{"seq": line.seq, "text": line.text} for line in update.lines]
    chunks = [lines[start : start + MAX_BATCH] for start in range(0, len(lines), MAX_BATCH)]
    for index, chunk in enumerate(chunks or [[]]):
        last = index == len(chunks) - 1 or not chunks
        message: dict[str, Any] = {
            "type": "snapshot" if update.snapshot and index == 0 else "lines",
            "run": update.run,
            "live": update.live,
            # A reader cut off mid-update resumes from the last line it got.
            "after": update.after if last else chunk[-1]["seq"],
            "lines": chunk,
        }
        if message["type"] == "snapshot":
            message["source"] = update.source.value
        await websocket.send_json(message)
