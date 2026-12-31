"""How MineControl may ask a server for its vitals: RCON, on this machine only (ADR 0104).

Only Paper can keep RCON off the network (``rcon.ip``). Elsewhere it would listen on every
address of the machine, so MineControl leaves it closed and says that it does not know.

The password is random, made again at each start, never shown, and left out of backups. An
RCON that the user opened themselves is never touched: it is used as it is.
"""

import re
import secrets
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import psutil

from minecontrol.db.models import ServerSoftware
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties

OURS = "minecontrol-"  # how a password of MineControl's begins
RCON_KEYS = frozenset(
    {"enable-rcon", "rcon.port", "rcon.password", "rcon.ip", "broadcast-rcon-to-ops"}
)
CLOSED = {
    "enable-rcon": "false",
    "rcon.port": "25575",
    "rcon.password": "",
    "broadcast-rcon-to-ops": "true",
}  # as Minecraft writes them first
_SETTINGS = re.compile(r"net/minecraft/server/(?:[\w]+/)*DedicatedServerProperties\.class")
_LOOPBACK = frozenset({"127.0.0.1", "::1", "::ffff:127.0.0.1"})


@dataclass(frozen=True, slots=True)
class RconEndpoint:
    port: int
    password: str
    ours: bool


def is_ours(values: Mapping[str, str]) -> bool:
    return values.get("rcon.password", "").startswith(OURS)


def endpoint(directory: Path) -> RconEndpoint | None:
    """The one this server was started with."""
    values = read_properties(directory / PROPERTIES_FILE)
    port, password = values.get("rcon.port", ""), values.get("rcon.password", "")
    if values.get("enable-rcon") != "true" or not password:
        return None
    if not port.isascii() or not port.isdigit() or not 0 < int(port) < 65536:
        return None
    return RconEndpoint(int(port), password, is_ours(values))


def is_listening(process: psutil.Process, found: RconEndpoint) -> bool:
    """The server's own process, and for MineControl's RCON, on this machine only: the
    password is never given to another program that took the port."""
    try:
        connections = process.net_connections(kind="tcp")
    except (psutil.Error, OSError, RuntimeError):
        return False
    addresses = {
        connection.laddr.ip
        for connection in connections
        if connection.status == psutil.CONN_LISTEN and connection.laddr.port == found.port
    }
    return bool(addresses) and (not found.ours or addresses <= _LOOPBACK)


def stays_local(directory: Path) -> bool:
    """This Paper knows ``rcon.ip``. Read in the server itself, which Paper only writes at
    its first start: before that, nobody can tell."""
    for folder in ("versions", "cache"):
        for jar in (directory / folder).glob("**/*.jar"):
            try:
                with zipfile.ZipFile(jar) as archive:
                    for name in archive.namelist():
                        if _SETTINGS.fullmatch(name) and b"rcon.ip" in archive.read(name):
                            return True
            except (OSError, zipfile.BadZipFile):
                continue
    return False


def rcon_changes(
    directory: Path, software: ServerSoftware, port: int, *, wanted: bool
) -> tuple[dict[str, str], set[str]]:
    """What to write in ``server.properties`` before a start, and the keys to take away."""
    values = read_properties(directory / PROPERTIES_FILE)
    ours = is_ours(values)
    if values.get("enable-rcon") == "true" and values.get("rcon.password") and not ours:
        return {}, set()  # the user's own
    if wanted and software is ServerSoftware.PAPER and stays_local(directory):
        return {
            "enable-rcon": "true",
            "rcon.ip": "127.0.0.1",
            "rcon.port": str(port),
            "rcon.password": OURS + secrets.token_hex(24),
            "broadcast-rcon-to-ops": "false",
        }, set()
    return (dict(CLOSED), {"rcon.ip"}) if ours else ({}, set())
