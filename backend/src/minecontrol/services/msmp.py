"""Minecraft Server Management Protocol (MSMP, Minecraft 1.21.9+).

JSON-RPC over a WebSocket, enabled by MineControl on 127.0.0.1 with a random
secret per server (``server.properties``, ADR 0010). Older versions ignore
these settings: nothing listens on the port.

The secret is only sent to a port the server's own process listens on
(``listening_endpoint``), never to another program that took the port.
"""

import contextlib
import json
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psutil
from websockets.exceptions import WebSocketException
from websockets.sync.client import ClientConnection, connect

from minecontrol.services.errors import UnavailableError
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties

logger = logging.getLogger(__name__)

MSMP_TIMEOUT_SECONDS = 5.0


@dataclass(frozen=True, slots=True)
class MsmpEndpoint:
    port: int
    secret: str


def msmp_endpoint(directory: Path) -> MsmpEndpoint | None:
    """The management server the process was started with, if enabled."""
    values = read_properties(directory / PROPERTIES_FILE)
    if values.get("management-server-enabled") != "true":
        return None
    if values.get("management-server-host") != "127.0.0.1":
        return None
    port, secret = (
        values.get("management-server-port", ""),
        values.get("management-server-secret", ""),
    )
    if not port.isdigit() or not 0 < int(port) < 65536 or not secret:
        return None
    return MsmpEndpoint(int(port), secret)


def listening_endpoint(process: psutil.Process, directory: Path) -> MsmpEndpoint | None:
    """MSMP only if the process really listens on its port (1.21.9+ does)."""
    endpoint = msmp_endpoint(directory)
    if endpoint is None:
        return None
    try:
        connections = process.net_connections(kind="tcp")
    except (psutil.Error, OSError, RuntimeError):
        # Restricted Windows sessions can deny GetExtendedTcpTable. Never
        # hand the management secret to a listener we could not identify.
        return None
    listening = any(
        connection.status == psutil.CONN_LISTEN
        and connection.laddr.port == endpoint.port
        and connection.laddr.ip in {"127.0.0.1", "::ffff:127.0.0.1"}
        for connection in connections
    )
    return endpoint if listening else None


class MsmpSession:
    """One connection to a server's MSMP, kept open between calls.

    Minecraft logs every connection it accepts (two lines in the console and
    ``latest.log``): polling must reuse one connection, not open a new one each
    time. A failed call closes it; the next call reconnects.
    """

    def __init__(self, endpoint: MsmpEndpoint, *, timeout: float = MSMP_TIMEOUT_SECONDS) -> None:
        self.endpoint = endpoint
        self.timeout = timeout
        self._websocket: ClientConnection | None = None
        self._stack = contextlib.ExitStack()  # keeps the connection's context open
        self._next_id = 1
        self._lock = threading.Lock()

    def call(self, method: str) -> Any:
        """The result of one JSON-RPC call; UnavailableError if it fails or is refused."""
        with self._lock:
            request_id = self._next_id
            self._next_id += 1
            try:
                websocket = self._connected()
                websocket.send(json.dumps({"jsonrpc": "2.0", "id": request_id, "method": method}))
                deadline = time.monotonic() + self.timeout
                while True:  # notifications may come first
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError
                    message = json.loads(websocket.recv(timeout=remaining))
                    if isinstance(message, dict) and message.get("id") == request_id:
                        break
            except (OSError, TimeoutError, WebSocketException, ValueError) as exc:
                self._close()
                logger.debug("MSMP %s on port %s failed: %s", method, self.endpoint.port, exc)
                raise UnavailableError(
                    "msmp_unreachable", "The server's management protocol did not answer."
                ) from exc
        if "error" in message:
            raise UnavailableError("msmp_unreachable", f"The server refused {method}.")
        return message.get("result")

    def close(self) -> None:
        with self._lock:
            self._close()

    def _connected(self) -> ClientConnection:
        if self._websocket is None:
            self._websocket = self._stack.enter_context(
                connect(
                    f"ws://127.0.0.1:{self.endpoint.port}",
                    additional_headers={"Authorization": f"Bearer {self.endpoint.secret}"},
                    open_timeout=self.timeout,
                    close_timeout=self.timeout,
                )
            )
        return self._websocket

    def _close(self) -> None:
        self._websocket = None
        with contextlib.suppress(Exception):
            self._stack.close()


def msmp_call(endpoint: MsmpEndpoint, method: str) -> Any:
    """One call on a connection of its own (for rare calls, such as a stop)."""
    session = MsmpSession(endpoint)
    try:
        return session.call(method)
    finally:
        session.close()


def msmp_stop(endpoint: MsmpEndpoint) -> None:
    """Ask the server to stop (``minecraft:server/stop``)."""
    try:
        msmp_call(endpoint, "minecraft:server/stop")
    except UnavailableError:
        logger.warning("MSMP stop on port %s failed", endpoint.port)
        raise


def msmp_players(session: MsmpSession) -> list[str]:
    """Names of the connected players (``minecraft:players``)."""
    result = session.call("minecraft:players")
    if not isinstance(result, list):
        raise UnavailableError("msmp_unreachable", "Unexpected answer to minecraft:players.")
    return [
        player["name"]
        for player in result
        if isinstance(player, dict) and isinstance(player.get("name"), str)
    ]
