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
import time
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
from minecontrol.services.fk_watch import Sample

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
# The plugin forgets a lock chest at once but rewrites save.yml later.
_CHEST_REMOVED = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): \[Fk\] "
    r"(?:Le coffre à crocheter (.{1,32}) a été supprimé"
    r"|The hookable chest (.{1,32}) has been removed)\.$"
)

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
    "La partie est déjà commencée.": FkPhase.STARTED,
}
_SAVED_STATES = {
    "BEFORE_STARTING": FkPhase.WAITING,
    "STARTING": FkPhase.STARTING,
    "STARTED": FkPhase.STARTED,
    "PAUSE": FkPhase.PAUSED,
}
_PLAYING = (FkPhase.STARTED, FkPhase.PAUSED)
# How long a sent action may lock the controls without an answer. A stop is only
# confirmed by the plugin's next save, which can come a minute later.
_PATIENCE = {
    "pause": timedelta(seconds=10),
    "resume": timedelta(seconds=10),
    "stop": timedelta(minutes=2),
}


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


def _save_text(directory: Path) -> str | None:
    try:
        path = locate(directory, FK_SAVE)
        stat = path.stat()
        if stat.st_size > MAX_SAVE:
            return None
        with path.open("rb") as stream:
            data = stream.read(MAX_SAVE + 1)
        if len(data) > MAX_SAVE:
            return None
        return data.decode("utf-8-sig")
    except (OSError, UnicodeError, RuleViolationError, ValueError):
        return None


PluginRule = int | bool | str | list[str] | dict[str, int | bool]

# save.yml rule name -> MineControl rule name, for plain values.
_SAVED_INTS = {
    "PvpCap": "pvpCap",
    "NetherCap": "netherCap",
    "TntCap": "tntCap",
    "EndCap": "endCap",
    "ChestLimit": "chestLimit",
    "CaptureRate": "captureRate",
    "DeathLimit": "deathLimit",
    "VerticalLimit": "verticalLimit",
}
_SAVED_FLAGS = {
    "EternalDay": "eternalDay",
    "PlaceBlockInCave": "placeBlockInCave",
    "DeepPause": "deepPause",
    "TntJump": "tntJump",
    "EnderpearlAssault": "enderpearlAssault",
    "NetherAssault": "netherAssault",
    "BucketAssault": "bucketAssault",
    "BlastProofBase": "blastProofBase",
    "FriendlyFire": "friendlyFire",
    "HealthBelowName": "healthBelowName",
    "RespawnAtHome": "respawnAtHome",
    "PrivateChests": "privateChests",
}
_ROOM = {
    "CaptureTime": "captureTime",
    "CoreHealth": "coreHealth",
    "RegenerationPerMinute": "regeneration",
    "RegenerationPerMinutePerAlly": "regenerationPerAlly",
    "Offset": "offset",
    "Enabled": "enabled",
}
_SAVED_NAME = re.compile(r"[A-Z0-9_]{1,64}")
_MAX_NUMBER = 1_000_000_000


def _number(value: object) -> int | None:
    return value if type(value) is int and 0 <= value <= _MAX_NUMBER else None


def _value(rules: dict[object, object], name: str) -> object:
    entry = rules.get(name)
    return entry.get("value") if isinstance(entry, dict) else None


def read_rules(text: str) -> dict[str, PluginRule]:
    """Every rule the plugin saved, under MineControl's names; values of the
    wrong type are left out rather than guessed."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return {}
    fkpi = data.get("FkPI") if isinstance(data, dict) else None
    if not isinstance(fkpi, dict):
        return {}
    manager = fkpi.get("RulesManager")
    rules = manager.get("Rules") if isinstance(manager, dict) else None
    out: dict[str, PluginRule] = {}
    if isinstance(rules, dict):
        for saved, name in _SAVED_INTS.items():
            if (number := _number(_value(rules, saved))) is not None:
                out[name] = number
        for saved, name in _SAVED_FLAGS.items():
            if type(flag := _value(rules, saved)) is bool:
                out[name] = flag
        if (ticks := _number(_value(rules, "DayDuration"))) is not None:
            out["dayDuration"] = round(ticks / 1200)
        if (creepers := _number(_value(rules, "ChargedCreepers"))) is not None:
            out["creeperSpawn"] = creepers // 1_000_000
            out["creeperDrop"] = creepers // 1000 % 1000
            out["creeperTnt"] = creepers % 1000
        pause = rules.get("AutoPause")
        if isinstance(pause, dict):
            for saved, name in (
                ("after-day", "pauseAfterDay"),
                ("after-capture", "pauseAfterCapture"),
            ):
                if type(flag := pause.get(saved)) is bool:
                    out[name] = flag
        prefix = _value(rules, "GlobalChatPrefix")
        if isinstance(prefix, str) and 0 < len(prefix) <= 16 and prefix.isprintable():
            out["globalChatPrefix"] = prefix
        blocks = _value(rules, "AllowedBlocks")
        if isinstance(blocks, list):
            out["allowedBlocks"] = [
                b for b in blocks[:512] if isinstance(b, str) and _SAVED_NAME.fullmatch(b)
            ]
        potions = rules.get("DisabledPotions")
        if isinstance(potions, dict):
            out["disabledPotions"] = [
                p["Type"]
                for p in list(potions.values())[:128]
                if isinstance(p, dict)
                and isinstance(p.get("Type"), str)
                and _SAVED_NAME.fullmatch(p["Type"])
            ]
    room = fkpi.get("ChestsRoomsManager")
    if isinstance(room, dict):
        settings: dict[str, int | bool] = {}
        for saved, name in _ROOM.items():
            value = room.get(saved)
            if type(value) is bool:
                settings[name] = value
            elif (number := _number(value)) is not None:
                settings[name] = number
        out["chestsRoom"] = settings
    return out


def load_rules(directory: Path) -> dict[str, PluginRule] | None:
    """The plugin's saved rules; None when there is no readable save."""
    text = _save_text(directory)
    if text is None:
        return None
    try:
        return read_rules(text)
    except RecursionError:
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
        self._clock = clock
        self._lock = threading.Lock()
        self._events: dict[str, _Event] = {}
        self._pending: dict[str, tuple[GameAction, datetime]] = {}
        self._runs: dict[str, object] = {}
        self._samples: dict[str, Sample] = {}
        self._removed: dict[str, dict[str, float]] = {}
        self._placements: dict[str, tuple[str, str, object]] = {}
        self._waiters: dict[str, tuple[Callable[[str], str | None], queue.SimpleQueue[str]]] = {}
        self.on_ready: Callable[[str], None] | None = None

    def begin(self, server_id: str) -> None:
        with self._lock:
            self._placements.pop(server_id, None)
            self._events.pop(server_id, None)
            self._pending.pop(server_id, None)
            self._runs[server_id] = object()
            self._samples.pop(server_id, None)
            self._removed.pop(server_id, None)

    def sample(self, sid: str, names: list[str]) -> tuple[Sample, bool]:
        """Share a short observation across clients, independently of chest reads."""
        with self._lock:
            current = self._samples.get(sid)
            if current is not None and time.monotonic() - current.started < 2:
                return current, False
            sample = self._samples[sid] = Sample(names)
            return sample, True

    def removed(self, server_id: str) -> dict[str, float]:
        """Lock chest names (casefolded) removed in game, with the wall-clock time."""
        with self._lock:
            return dict(self._removed.get(server_id, {}))

    def run(self, server_id: str) -> object | None:
        with self._lock:
            return self._runs.get(server_id)

    def placement(self, sid: str) -> tuple[str, str, object] | None:
        with self._lock:
            return self._placements.get(sid)

    def expect(self, server_id: str, match: Callable[[str], str | None]) -> queue.SimpleQueue[str]:
        """Hands the first console line ``match`` accepts to the returned queue,
        until ``stop_expecting``. One waiter per server."""
        replies: queue.SimpleQueue[str] = queue.SimpleQueue()
        with self._lock:
            self._waiters[server_id] = (match, replies)
        return replies

    def stop_expecting(self, server_id: str) -> None:
        with self._lock:
            self._waiters.pop(server_id, None)

    def line(self, server_id: str, text: str) -> None:
        with self._lock:
            waiter = self._waiters.get(server_id)
            sample = self._samples.get(server_id)
        if sample is not None and "has the following entity data:" in text:
            sample.feed(_ANSI.sub("", text).strip())
        if waiter is not None and (reply := waiter[0](text)) is not None:
            with self._lock:
                if self._waiters.get(server_id) is waiter:
                    del self._waiters[server_id]
            waiter[1].put(reply)
            return
        if "[Fk]" in text and (
            gone := _CHEST_REMOVED.fullmatch(_CODES.sub("", _ANSI.sub("", text)).strip())
        ):
            with self._lock:
                if server_id in self._runs:
                    removed = self._removed.setdefault(server_id, {})
                    removed[(gone[1] or gone[2]).casefold()] = time.time()
                    while len(removed) > 256:
                        del removed[next(iter(removed))]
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
            self._events.pop(server_id, None)
            self._pending.pop(server_id, None)
            self._runs.pop(server_id, None)
            self._samples.pop(server_id, None)
            self._removed.pop(server_id, None)

    def state(self, server_id: str, saved: FkSaved | None) -> FkLive:
        with self._lock:
            event = self._events.get(server_id)
            waiting = self._pending.get(server_id)
            if waiting is not None:
                action, at = waiting
                # A pause/resume normally answers immediately. A lost answer
                # must permit a retry, but can never count as confirmation.
                if (saved and saved.at > at) or self._clock() - at >= _PATIENCE.get(
                    action, timedelta.max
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
