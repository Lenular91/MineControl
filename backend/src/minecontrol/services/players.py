"""Who is connected to a server (ADR 0016).

- **MSMP** (Minecraft 1.21.9+): the exact list, asked with
  ``minecraft:players`` on one connection kept open per server (Minecraft
  logs each new connection), only if the server's own process listens on its
  management port.
- **Console** (older versions, or MSMP not answering yet): an estimate from
  the ``<name> joined the game`` / ``<name> left the game`` lines of the
  current run. It is only as good as the output MineControl saw: a run it did
  not start (an orphan) has no estimate.

Nothing is ever sent to the server's console to count players.
"""

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

import psutil

from minecontrol.core.paths import DataLayout
from minecontrol.services.errors import UnavailableError
from minecontrol.services.msmp import MsmpEndpoint, MsmpSession, listening_endpoint, msmp_players

# Only the server's own line: "[12:00:00] [Server thread/INFO]: Alex joined the game"
# (vanilla) or "[12:00:00 INFO]: Alex joined the game" (Paper). A chat message
# ("<Bob> Alex joined the game") does not match.
_PLAYER_EVENT = re.compile(
    r"^(?:\[[^\]]*\] ?){1,2}: (?P<name>[A-Za-z0-9_]{1,16}) (?P<event>joined|left) the game$"
)
# Plugins such as FallenKingdom replace or hide those messages. The server's
# own login and disconnection lines stay: "Alex[/127.0.0.1:50441] logged in
# with entity id 78 at (...)" and "Alex lost connection: Disconnected".
_SESSION_EVENT = re.compile(
    r"^(?:\[[^\]]*\] ?){1,2}: (?P<name>[A-Za-z0-9_]{1,16})"
    r"(?:\[/[^\]\s]{1,64}\] (?P<login>logged in) with entity id \d+ at \(| lost connection: )"
)


def logged_in(line: str) -> str | None:
    """The name of the player this line of the server lets in."""
    match = _SESSION_EVENT.match(line)
    return match["name"] if match is not None and match["login"] is not None else None


class PlayerSource(StrEnum):
    MSMP = "msmp"  # exact
    CONSOLE = "console"  # estimated from the console


@dataclass(frozen=True, slots=True)
class Players:
    source: PlayerSource
    names: tuple[str, ...]


class ConsolePlayers:
    """Follows the console of runs started by MineControl (a ``ConsoleHub`` listener)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._players: dict[str, list[str]] = {}

    def begin(self, server_id: str) -> None:
        with self._lock:
            self._players[server_id] = []

    def line(self, server_id: str, text: str) -> None:
        match = _PLAYER_EVENT.match(text)
        if match is not None:
            joined = match["event"] == "joined"
        elif session := _SESSION_EVENT.match(text):
            match, joined = session, session["login"] is not None
        else:
            return
        name = match["name"]
        with self._lock:
            players = self._players.get(server_id)
            if players is None:
                return
            if name in players:
                players.remove(name)
            if joined:
                players.append(name)

    def end(self, server_id: str) -> None:
        with self._lock:
            self._players.pop(server_id, None)

    def names(self, server_id: str) -> list[str] | None:
        """None: MineControl does not follow this server's console."""
        with self._lock:
            players = self._players.get(server_id)
            return list(players) if players is not None else None


class PlayerProbe:
    def __init__(
        self,
        layout: DataLayout,
        console: ConsolePlayers,
        *,
        session: Callable[[MsmpEndpoint], MsmpSession] = MsmpSession,
    ) -> None:
        self.layout = layout
        self.console = console
        self.session = session
        self._sessions: dict[str, MsmpSession] = {}  # one open connection per server

    def players(self, server_id: str, process: psutil.Process) -> Players | None:
        endpoint = listening_endpoint(process, self.layout.server_dir(server_id))
        if endpoint is not None:
            try:
                return Players(
                    PlayerSource.MSMP, tuple(msmp_players(self._session(server_id, endpoint)))
                )
            except UnavailableError:
                pass  # starting, or busy: fall back to the console
        names = self.console.names(server_id)
        return Players(PlayerSource.CONSOLE, tuple(names)) if names is not None else None

    def close(self) -> None:
        """MineControl is stopping: close every connection."""
        for session in self._sessions.values():
            session.close()
        self._sessions.clear()

    def _session(self, server_id: str, endpoint: MsmpEndpoint) -> MsmpSession:
        """The open connection to this server; a new run (new port or secret) gets a new one."""
        session = self._sessions.get(server_id)
        if session is None or session.endpoint != endpoint:
            if session is not None:
                session.close()
            session = self._sessions[server_id] = self.session(endpoint)
        return session
