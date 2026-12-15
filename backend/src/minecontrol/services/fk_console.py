"""Fallen Kingdom: the game's state, from the plugin's save file and the console (ADR 0042).

The plugin's announcements during a game (countdown, days, PvP, eliminations)
go to connected players only, never to the console. Two sources remain:

- its save file, plugins/FallenKingdom/save.yml, read only: the phase and the
  day, written every 5 minutes and when the server stops;
- the console, right away: the answers to pause and resume (theirs go to the
  console too, whoever sent them), the plugin's errors to MineControl's
  commands, and the start and stop MineControl sends itself.

The newest of the two wins. Nothing is guessed but one thing: the plugin's
start sequence lasts about 40 seconds, so a start sent a minute ago is a game
in progress. Without any source the state stays « unknown ».

The tracker also tells when a server is ready (Minecraft's « Done (…)! »
line), so rules saved while the server was stopped can be sent then.
"""

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Literal

import yaml

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_CODES = re.compile(r"[§&][0-9a-fk-orA-FK-OR]")
# « [21:59:12 INFO]: » on the server's output, « [21:59:12] [Server thread/INFO]: » in its log.
_MESSAGE = re.compile(r"^(?:\[[^\]]*\] ?){1,2}: (?:\[Fk\] )?(?P<text>.*)$")
_READY = re.compile(r"Done \([0-9.,]+s\)!")

# The start sequence: 25 s of announcements, a 6 s countdown, the teleports.
STARTING_FOR = timedelta(seconds=60)


class FkPhase(StrEnum):
    UNKNOWN = "unknown"
    WAITING = "waiting"
    STARTING = "starting"
    STARTED = "started"
    PAUSED = "paused"


# The plugin's French answers (messages_fr.properties), colour codes removed.
_LINES = {
    "La partie est maintenant en pause.": FkPhase.PAUSED,
    "La partie est déjà en pause.": FkPhase.PAUSED,
    "La partie reprend.": FkPhase.STARTED,
    "La partie n'est pas en pause.": FkPhase.STARTED,
    "La partie n'a pas encore commencé.": FkPhase.WAITING,
}
_SAVED_STATES = {
    "BEFORE_STARTING": FkPhase.WAITING,
    "STARTING": FkPhase.STARTING,
    "STARTED": FkPhase.STARTED,
    "PAUSE": FkPhase.PAUSED,
}
_SENT = {"start": FkPhase.STARTING, "stop": FkPhase.WAITING}
_PLAYING = (FkPhase.STARTED, FkPhase.PAUSED)


@dataclass(frozen=True)
class FkSaved:
    """What the plugin last wrote in its save file, and when."""

    phase: FkPhase
    day: int | None
    at: datetime


@dataclass(frozen=True)
class FkLive:
    phase: FkPhase = FkPhase.UNKNOWN
    day: int | None = None
    read_at: datetime | None = None  # when the plugin wrote the day


@dataclass(frozen=True)
class _Event:
    phase: FkPhase
    at: datetime


def read_save(text: str, at: datetime) -> FkSaved | None:
    """The game part of save.yml; None when it cannot be read."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return None
    game = data.get("Game") if isinstance(data, dict) else None
    if not isinstance(game, dict):
        return None
    phase = _SAVED_STATES.get(str(game.get("State")))
    if phase is None:
        return None
    day = game.get("Day")
    return FkSaved(phase, day if isinstance(day, int) and not isinstance(day, bool) else None, at)


def clean(line: str) -> str:
    """The message part of a console line, without colour codes."""
    text = _CODES.sub("", _ANSI.sub("", line)).strip()
    match = _MESSAGE.match(text)
    return match.group("text").strip() if match else text


def _now() -> datetime:
    return datetime.now(UTC)


class FkTracker:
    """A console listener keeping each server's last game event for its current run."""

    def __init__(self, clock: Callable[[], datetime] = _now) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._events: dict[str, _Event] = {}
        self.on_ready: Callable[[str], None] | None = None

    def begin(self, server_id: str) -> None:
        with self._lock:
            self._events.pop(server_id, None)

    def line(self, server_id: str, text: str) -> None:
        if _READY.search(text):
            callback = self.on_ready
            if callback is not None:
                callback(server_id)
            return
        phase = _LINES.get(clean(text))
        if phase is not None:
            self._record(server_id, phase)

    def sent(self, server_id: str, action: Literal["start", "pause", "resume", "stop"]) -> None:
        """MineControl sent this game command; pause and resume answer in the console."""
        phase = _SENT.get(action)
        if phase is not None:
            self._record(server_id, phase)

    def end(self, server_id: str) -> None:
        """The run is over: the plugin's save file, written at the stop, tells the rest."""
        with self._lock:
            self._events.pop(server_id, None)

    def state(self, server_id: str, saved: FkSaved | None) -> FkLive:
        with self._lock:
            event = self._events.get(server_id)
        now = self._clock()
        if event is not None and (saved is None or event.at >= saved.at):
            phase = event.phase
            if phase is FkPhase.STARTING and now - event.at >= STARTING_FOR:
                phase = FkPhase.STARTED
            if phase in _PLAYING and saved is not None and saved.phase in _PLAYING:
                return FkLive(phase, saved.day or None, saved.at)
            return FkLive(phase)
        if saved is None:
            return FkLive()
        if saved.phase in _PLAYING:
            return FkLive(saved.phase, saved.day or None, saved.at)
        return FkLive(saved.phase)

    def _record(self, server_id: str, phase: FkPhase) -> None:
        with self._lock:
            self._events[server_id] = _Event(phase, self._clock())
