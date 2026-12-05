"""Minecraft Server Management Protocol (MSMP, Minecraft 1.21.9+).

JSON-RPC over a WebSocket, enabled by MineControl on 127.0.0.1 with a random
secret per server (``server.properties``, ADR 0010). Older versions ignore
these settings: nothing listens on the port.

The secret is only sent to a port the server's own process listens on
(``listening_endpoint``), never to another program that took the port.
"""

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psutil
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from minecontrol.services.errors import UnavailableError
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties

logger = logging.getLogger(__name__)

MSMP_TIMEOUT_SECONDS = 5.0
_REQUEST_ID = 1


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
    except psutil.Error:
        return endpoint  # cannot tell: let the call decide
    listening = any(
        connection.status == psutil.CONN_LISTEN and connection.laddr.port == endpoint.port
        for connection in connections
    )
    return endpoint if listening else None


def msmp_call(endpoint: MsmpEndpoint, method: str, *, timeout: float = MSMP_TIMEOUT_SECONDS) -> Any:
    """The result of one JSON-RPC call; UnavailableError if it fails or is refused."""
    request = {"jsonrpc": "2.0", "id": _REQUEST_ID, "method": method}
    try:
        with connect(
            f"ws://127.0.0.1:{endpoint.port}",
            additional_headers={"Authorization": f"Bearer {endpoint.secret}"},
            open_timeout=timeout,
            close_timeout=timeout,
        ) as websocket:
            websocket.send(json.dumps(request))
            deadline = time.monotonic() + timeout
            while True:  # notifications may come first
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                message = json.loads(websocket.recv(timeout=remaining))
                if isinstance(message, dict) and message.get("id") == _REQUEST_ID:
                    break
    except (OSError, TimeoutError, WebSocketException, ValueError) as exc:
        logger.debug("MSMP %s on port %s failed: %s", method, endpoint.port, exc)
        raise UnavailableError(
            "msmp_unreachable", "The server's management protocol did not answer."
        ) from exc
    if "error" in message:
        raise UnavailableError("msmp_unreachable", f"The server refused {method}.")
    return message.get("result")


def msmp_stop(endpoint: MsmpEndpoint) -> None:
    """Ask the server to stop (``minecraft:server/stop``)."""
    try:
        msmp_call(endpoint, "minecraft:server/stop")
    except UnavailableError:
        logger.warning("MSMP stop on port %s failed", endpoint.port)
        raise


def msmp_players(endpoint: MsmpEndpoint, *, timeout: float = 2.0) -> list[str]:
    """Names of the connected players (``minecraft:players``)."""
    result = msmp_call(endpoint, "minecraft:players", timeout=timeout)
    if not isinstance(result, list):
        raise UnavailableError("msmp_unreachable", "Unexpected answer to minecraft:players.")
    return [
        player["name"]
        for player in result
        if isinstance(player, dict) and isinstance(player.get("name"), str)
    ]
