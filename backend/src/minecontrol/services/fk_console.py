"""Fallen Kingdom: the game's state, from the plugin's save file and the console (ADR 0042).

The plugin's announcements during a game (countdown, days, PvP, eliminations)
go to connected players only, never to the console. Two sources remain:

- its save file, plugins/FallenKingdom/save.yml, read only: the phase and the
  day, written every 5 minutes and when the server stops;
- the console, right away: the answers to pause and resume (theirs go to the
  console too, whoever sent them), the plugin's errors to MineControl's
  commands, and the start and stop MineControl sends itself.

Only observations change the phase. Outgoing commands are tracked separately.
A version forwarding a prefixed day announcement can update the day sooner.

The tracker also tells when a server is ready (Minecraft's « Done (…)! »
line), so rules saved while the server was stopped can be sent then.
"""

import queue
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_commands import GameAction

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_CODES = re.compile(r"[§&][0-9a-fk-orA-FK-OR]")
# « [21:59:12 INFO]: » on the server's output, « [21:59:12] [Server thread/INFO]: » in its log.
_MESSAGE = re.compile(r"^(?:\[[^\]]*\] ?){1,2}: (?:\[Fk\] )?(?P<text>.*)$")
_BASE_ISSUED = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): "
    r"([a-zA-Z0-9_]{3,16}) issued server command: "
    r"(/fk team setBase [a-zA-Z0-9_]{1,16} [0-9]{1,3}(?: [a-z0-9_]{1,40})?)$",
    re.IGNORECASE | re.ASCII,
)
_READY = re.compile(r"Done \([0-9.,]+s\)!")

_DAY = re.compile(
    r"(?:\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): )?"
    r"\[(?:Fk|FallenKingdom)\] Jour ([1-9]\d{0,5})[.!]?",
    re.ASCII,
)
FK_SAVE = "plugins/FallenKingdom/save.yml"
MAX_SAVE = 4 * 1024**2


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
    read_at: datetime | None = None
    day_source: Literal["console", "save"] | None = None
    pending: GameAction | None = None
    last_phase: FkPhase | None = None  # offline history, never a live phase


@dataclass(frozen=True)
class _Event:
    phase: FkPhase
    at: datetime
    day: int | None = None
    day_at: datetime | None = None


def load_save(directory: Path) -> FkSaved | None:
    try:
        path = locate(directory, FK_SAVE)
        stat = path.stat()
        if stat.st_size > MAX_SAVE:
            return None
        with path.open("rb") as stream:
            data = stream.read(MAX_SAVE + 1)
        if len(data) > MAX_SAVE or path.stat().st_mtime_ns != stat.st_mtime_ns:
            return None
        return read_save(data.decode("utf-8-sig"), datetime.fromtimestamp(stat.st_mtime, UTC))
    except (OSError, UnicodeError, RuleViolationError, RecursionError, ValueError):
        return None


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
    return FkSaved(phase, day if type(day) is int and day > 0 else None, at)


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
        self._pieces: dict[tuple[str, str], str] = {}
        self._responses: dict[tuple[str, str], queue.Queue[str]] = {}
        self._clock = clock
        self._lock = threading.Lock()
        self._events: dict[str, _Event] = {}
        self._pending: dict[str, tuple[GameAction, datetime]] = {}
        self._runs: dict[str, object] = {}
        self._placements: dict[str, tuple[str, str, object]] = {}
        self._markers: dict[str, str] = {}
        self.on_ready: Callable[[str], None] | None = None

    def begin(self, server_id: str) -> None:
        with self._lock:
            self._placements.pop(server_id, None)
            self._markers.pop(server_id, None)
            self._events.pop(server_id, None)
            self._pending.pop(server_id, None)
            self._runs[server_id] = object()

    def run(self, server_id: str) -> object | None:
        with self._lock:
            return self._runs.get(server_id)

    def take_marker(self, server_id: str, token: str) -> bool:
        with self._lock:
            return self._markers.pop(server_id, None) == token

    def placement(self, sid: str) -> tuple[str, str, object] | None:
        with self._lock:
            return self._placements.get(sid)

    def receive(self, sid: str, nonce: str) -> queue.Queue[str]:
        inbox: queue.Queue[str] = queue.Queue(1)
        with self._lock:
            self._responses[sid, nonce] = inbox
        return inbox

    def forget(self, sid: str, nonce: str) -> None:
        with self._lock:
            self._responses.pop((sid, nonce), None)
            self._pieces.pop((sid, nonce), None)

    def line(self, server_id: str, text: str) -> None:
        if "MCFK " in text:
            match = re.fullmatch(
                r"(?:\[[^\]\r\n]{1,64}\] ?){1,2}: \[MineControlFK\] MCFK ([a-f0-9]{24}) "
                r"([a-zA-Z0-9_|,.:;\-]+)",
                _ANSI.sub("", text).strip(),
            )
            if match:
                with self._lock:
                    key = (server_id, match[1])
                    if key not in self._responses:
                        return
                    part = re.fullmatch(r"([0-9]{1,5}):([0-9]{1,5}):(.+)", match[2])
                    if part is None:
                        return
                    prefix = self._pieces.get(key, "")
                    if int(part[1]) != len(prefix):
                        return
                    combined = prefix + part[3]
                    if len(combined) == int(part[2]):
                        self._responses.pop(key).put_nowait(combined)
                        self._pieces.pop(key, None)
                    elif len(combined) < int(part[2]) <= 50000:
                        self._pieces[key] = combined
                return
        if "issued server command:" in text:
            match = _BASE_ISSUED.fullmatch(_ANSI.sub("", text).strip())
            if match:
                with self._lock:
                    if server_id in self._runs:
                        self._placements[server_id] = (
                            match[1].casefold(),
                            match[2].casefold(),
                            object(),
                        )
                return
        # Only the response to "data get entity ... Tags", never an echoed command or chat.
        if "mcfk_" in text:
            marker = re.fullmatch(
                r"""[^<>]{1,160}:\s*\[\s*["']?(mcfk_[a-f0-9]{20})["']?\s*\]""", clean(text)
            )
            if marker:
                with self._lock:
                    self._markers[server_id] = marker.group(1)
                return
        if _READY.match(clean(text)):
            callback = self.on_ready
            if callback is not None:
                callback(server_id)
            return
        message = _CODES.sub("", _ANSI.sub("", text)).strip()
        match = _DAY.fullmatch(message)
        if match:
            self._record(server_id, FkPhase.STARTED, int(match.group(1)))
        elif (phase := _LINES.get(clean(text))) is not None:
            self._record(server_id, phase)

    def sent(self, server_id: str, action: GameAction) -> None:
        with self._lock:
            self._pending[server_id] = (action, self._clock())

    def cancel(self, server_id: str) -> None:
        with self._lock:
            self._pending.pop(server_id, None)

    def end(self, server_id: str) -> None:
        with self._lock:
            self._placements.pop(server_id, None)
            self._markers.pop(server_id, None)
            self._events.pop(server_id, None)
            self._pending.pop(server_id, None)
            self._runs.pop(server_id, None)

    def state(self, server_id: str, saved: FkSaved | None) -> FkLive:
        with self._lock:
            event = self._events.get(server_id)
            waiting = self._pending.get(server_id)
            if waiting is not None:
                action, at = waiting
                # A pause/resume normally answers immediately. A lost answer
                # must permit a retry, but can never count as confirmation.
                if (saved and saved.at > at) or (
                    action in ("resume", "pause") and self._clock() - at >= timedelta(seconds=10)
                ):
                    self._pending.pop(server_id, None)
                    waiting = None
        pending = waiting[0] if waiting else None
        phase = saved.phase if saved else FkPhase.UNKNOWN
        if event and (saved is None or event.at >= saved.at):
            phase = event.phase
        if phase in _PLAYING:
            if event and event.day_at and (saved is None or event.day_at >= saved.at):
                return FkLive(phase, event.day, event.day_at, "console", pending)
            if saved and saved.phase in _PLAYING and saved.day:
                return FkLive(phase, saved.day, saved.at, "save", pending)
        return FkLive(phase, pending=pending)

    def _record(self, server_id: str, phase: FkPhase, day: int | None = None) -> None:
        with self._lock:
            now = self._clock()
            self._pending.pop(server_id, None)
            previous = self._events.get(server_id)
            at = now if day else None
            if day is None and phase in _PLAYING and previous and previous.phase in _PLAYING:
                day, at = previous.day, previous.day_at
            self._events[server_id] = _Event(phase, now, day, at)
