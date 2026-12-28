"""Fallen Kingdom: the game's state, from the plugin's save file and the console (ADR 0042).

The plugin's announcements during a game (countdown, days, PvP, eliminations)
go to connected players only, never to the console. Two sources remain:

- its save file, plugins/FallenKingdom/save.yml, read only: the phase and the
  day, written every 5 minutes and when the server stops. Once a game was
  stopped, only the server's stop writes it: the plugin cancelled its timer;
- the console, right away: the answers to pause and resume (theirs go to the
  console too, whoever sent them), the plugin's errors to MineControl's
  commands, and the start and stop MineControl sends itself. A start says
  nothing, but the refusal of a second one tells that the game runs.

Only observations change the phase. Outgoing commands are tracked separately.
A version forwarding a prefixed day announcement can update the day sooner.

The plugin also prints every death, which completes the counters of its last
save (ADR 0068). A start or a stop typed by someone else is told by
``on_order``: whether the plugin obeyed remains to be asked.

The tracker also tells when a server is ready (Minecraft's « Done (…)! »
line), so rules saved while the server was stopped can be sent then.
"""

import queue
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_commands import GameAction
from minecontrol.services.fk_watch import Sample
from minecontrol.services.players import logged_in

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_CODES = re.compile(r"[§&][0-9a-fk-orA-FK-OR]")
# « [21:59:12 INFO]: » on the server's output, « [21:59:12] [Server thread/INFO]: » in its log.
_MESSAGE = re.compile(r"^(?:\[[^\]]*\] ?){1,2}: (?:\[Fk\] )?(?P<text>.*)$")
_BASE_ISSUED = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): "
    r"([a-zA-Z0-9_]{3,16}) issued server command: "
    r"(/fk team setBase [a-zA-Z0-9_]{1,16} [0-9]{1,3}(?: [a-z0-9_:]{1,40})?)$",
    re.IGNORECASE | re.ASCII,
)
_READY = re.compile(r"Done \([0-9.,]+s\)!")
_LINE = r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): "
# A rule typed in game; kept once the next line is the plugin's answer.
_RULE_TYPED = re.compile(
    _LINE
    + r"[a-zA-Z0-9_]{3,16} issued server command: /fk rules ([a-zA-Z]{1,32}) ([a-zA-Z0-9]{1,8})$",
    re.ASCII,
)
_PLUGIN_ANSWER = re.compile(_LINE + r"\[Fk\] ")
# Words of the plugin's own answer to each rule (messages_fr and messages_en),
# so an unrelated plugin line never counts as a confirmation.
_RULE_ANSWERS = {
    name.casefold(): re.compile(words, re.IGNORECASE)
    for name, words in {
        "pvpCap": r"Le PvP est maintenant actif|PvP is now enabled",
        "netherCap": r"Le Nether est maintenant actif|Nether is now open",
        "tntCap": r"Les assauts sont maintenant actifs|Assaults are now enabled",
        "endCap": r"L'End est maintenant actif|End is now open",
        "dayDuration": r"Un jour dure maintenant|One day now lasts",
        "eternalDay": r"La nuit est maintenant|The night is now",
        "pauseAfterDay": r"fin de chaque jour|end of each day",
        "pauseAfterCapture": r"fin de chaque capture|pause after a capture",
        "placeBlockInCave": r"en caverne|in cave",
        "creeperSpawn": r"creeper",
        "creeperDrop": r"creeper",
        "creeperTnt": r"creeper",
        "deepPause": r"La pause est désormais|The pause is now",
        "tntJump": r"sauter d'une tnt|jump on tnts",
        "enderpearlAssault": r"en se téléportant|using teleportation",
        "netherAssault": r"portails du Nether|through Nether portals",
        "bucketAssault": r"seau d'eau ou de lave|bucket of water or lava",
        "blastProofBase": r"résistants aux explosions|Explosion-resistant",
        "chestLimit": r"salles des coffres|chests? rooms?",
        "captureRate": r"capture nécessite maintenant|capture now requires",
        "friendlyFire": r"d'une même équipe|of the same team",
        "healthBelowName": r"la vie des joueurs|player's hp",
        "deathLimit": r"deathLimit|death limit",
        "respawnAtHome": r"réapparaîtront|will respawn",
        "privateChests": r"protection des coffres|protection of a team's chests",
        "verticalLimit": r"hauteur (?:minimale|des bases)|height of a base",
    }.items()
}


def _confirms(name: str, value: str, message: str) -> bool:
    """The plugin's answer to ``/fk rules name value``: its words for that rule
    and, for a number other than 0 (a removed limit), that number."""
    words = _RULE_ANSWERS.get(name.casefold())
    if words is None or not _PLUGIN_ANSWER.match(message) or not words.search(message):
        return False
    if value.isdigit() and int(value) != 0:
        return re.search(rf"(?<!\d){int(value)}(?!\d)", message) is not None
    return True


_CHEST_CREATED = re.compile(
    _LINE + r"\[Fk\] (?:Un nouveau coffre à crocheter a été créé : (.{1,32}) à la position"
    r"|A new hookable chest has been placed: (.{1,32}) at)"
    r" x:(-?\d{1,8}) y:(-?\d{1,4}) z:(-?\d{1,8})$"
)
_CHEST_DETAILS = re.compile(
    r"^(?:Il sera crochetable à partir du jour|It will be hookable at day) (\d{1,4})\. "
    r"(?:La durée de crochetage est de|The hooking duration is) (\d{1,6}) (\w{1,12})\.$"
)
_UNITS = {"seconde": 1, "second": 1, "minute": 60, "heure": 3600, "hour": 3600}
# The plugin forgets a lock chest at once but rewrites save.yml later.
_CHEST_REMOVED = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): \[Fk\] "
    r"(?:Le coffre à crocheter (.{1,32}) a été supprimé"
    r"|The hookable chest (.{1,32}) has been removed)\.$"
)

# A death, told by the plugin with the game's own English message.
_DEATH = re.compile(
    _LINE + r"\[Fk\] ([A-Za-z0-9_]{1,16}) "
    r"((?:blew|burned|didn't|died|discovered|drowned|experienced|fell|froze|hit|left|starved"
    r"|suffocated|tried|walked|was|went|withered)(?: .+)?)$"
)
_KILLER = re.compile(
    r"\b(?:by|escape|fighting|hurt|as|because of|due to|from) "
    r"([A-Za-z0-9_]{1,16})(?= (?:using|wielding|with)\b|$)"
)
_ORDER = r"(?:fallenkingdom:)?fk game (start|stop)\s*$"
_ORDER_TYPED = re.compile(
    _LINE + r"([A-Za-z0-9_]{1,16}) issued server command: /" + _ORDER, re.IGNORECASE | re.ASCII
)
_ORDER_SENT = re.compile(r"^> " + _ORDER, re.IGNORECASE)
# The plugin wants a stop twice within ten seconds from a player, once from the console.
_STOP_WINDOW = timedelta(seconds=10)
_MAX_FALLS = 4096
# The countdown lasts 31 seconds, then every player is teleported.
COUNTDOWN = timedelta(seconds=40)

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
    "La partie est déjà commencée.": FkPhase.STARTING,  # or later: see _record
}
# Its two answers to fk_commands.game_question, in both languages.
_GAME_TOLD = {
    "La partie est déjà commencée, vous ne pouvez utiliser que show ou help.": "running",
    "The game has already started, you only can use show or help.": "running",
    "L'espace doit être un nombre entier compris entre 1 et 10 inclus.": "none",
    "The offset must be an integer between 1 and 10.": "none",
}
_SAVED_STATES = {
    "BEFORE_STARTING": FkPhase.WAITING,
    "STARTING": FkPhase.STARTING,
    "STARTED": FkPhase.STARTED,
    "PAUSE": FkPhase.PAUSED,
}
PLAYING = (FkPhase.STARTED, FkPhase.PAUSED)
UNDERWAY = (FkPhase.STARTING, *PLAYING)
# How long a sent action may lock the controls without an answer. The second of
# the two stops is answered « La partie n'a pas encore commencé. »; without that
# line, another stop tells.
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
    autosave: bool = True  # False once a game was stopped since the server started


@dataclass(frozen=True)
class FkFall:
    """A death heard in the console; ``killer`` may be a mob's name."""

    victim: str
    killer: str | None
    at: datetime


@dataclass(frozen=True)
class _Event:
    phase: FkPhase
    at: datetime
    day: int | None = None
    day_at: datetime | None = None


def save_text(directory: Path) -> tuple[str, datetime] | None:
    """The plugin's save and when it was written; None when it cannot be read,
    or while it is being written."""
    try:
        path = locate(directory, FK_SAVE)
        stat = path.stat()
        if stat.st_size > MAX_SAVE:
            return None
        with path.open("rb") as stream:
            data = stream.read(MAX_SAVE + 1)
        if len(data) > MAX_SAVE or path.stat().st_mtime_ns != stat.st_mtime_ns:
            return None
        return data.decode("utf-8-sig"), datetime.fromtimestamp(stat.st_mtime, UTC)
    except (OSError, UnicodeError, RuleViolationError, ValueError):
        return None


def load_save(directory: Path) -> FkSaved | None:
    found = save_text(directory)
    if found is None:
        return None
    try:
        return read_save(*found)
    except (RecursionError, ValueError):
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
    found = save_text(directory)
    if found is None:
        return None
    try:
        return read_rules(found[0])
    except RecursionError:
        return None


def read_save(text: str, at: datetime) -> FkSaved | None:
    """The game part of save.yml; None when it cannot be read."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return None
    return saved_game(data, at)


def saved_game(data: object, at: datetime) -> FkSaved | None:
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


def game_told(line: str) -> str | None:
    """« running » or « none »: the plugin's answer to fk_commands.game_question."""
    return _GAME_TOLD.get(clean(line))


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
        self._typed: dict[str, tuple[str, str]] = {}
        self._creating: dict[str, tuple[str, int, int, int]] = {}
        self._added: dict[str, dict[str, tuple[str, int, int, int, int, int, float]]] = {}
        self.on_rule: Callable[[str, str, str], None] | None = None
        self._placements: dict[str, tuple[str, str, object]] = {}
        self._waiters: dict[str, tuple[Callable[[str], str | None], queue.SimpleQueue[str]]] = {}
        self.on_ready: Callable[[str], None] | None = None
        self.on_join: Callable[[str, str], None] | None = None
        self._falls: dict[str, deque[FkFall]] = {}
        self._launched: dict[str, datetime] = {}
        self._over: dict[str, datetime] = {}
        self._unsaved: set[str] = set()
        self._stops: dict[str, tuple[str, datetime]] = {}
        self.on_order: Callable[[str, datetime], None] | None = None

    def begin(self, server_id: str) -> None:
        with self._lock:
            self._placements.pop(server_id, None)
            self._events.pop(server_id, None)
            self._pending.pop(server_id, None)
            self._runs[server_id] = object()
            self._forget_game(server_id)
            self._samples.pop(server_id, None)
            self._removed.pop(server_id, None)
            self._typed.pop(server_id, None)
            self._creating.pop(server_id, None)
            self._added.pop(server_id, None)

    def _forget_game(self, server_id: str) -> None:
        self._falls.pop(server_id, None)
        self._launched.pop(server_id, None)
        self._over.pop(server_id, None)
        self._unsaved.discard(server_id)
        self._stops.pop(server_id, None)

    def falls(self, server_id: str) -> list[FkFall]:
        """The deaths heard during this run, in order."""
        with self._lock:
            return list(self._falls.get(server_id, ()))

    def over(self, server_id: str) -> datetime | None:
        """When the plugin last said that no game runs: older saves tell a finished one."""
        with self._lock:
            return self._over.get(server_id)

    def launched(self, server_id: str) -> datetime | None:
        """When the running game was launched, if that was heard during this run."""
        with self._lock:
            return self._launched.get(server_id)

    def launch(self, server_id: str, at: datetime) -> None:
        """A game runs since then: its countdown first."""
        with self._lock:
            if server_id in self._runs:
                self._launch(server_id, at)

    def _launch(self, server_id: str, at: datetime) -> None:
        self._pending.pop(server_id, None)
        self._launched[server_id] = at
        self._events[server_id] = _Event(FkPhase.STARTING, at)

    def stopped(self, server_id: str) -> None:
        """The game that ran is over, and the plugin's own saves with it."""
        with self._lock:
            if server_id in self._runs:
                self._stopped(server_id, self._clock())

    def _stopped(self, server_id: str, now: datetime) -> None:
        self._unsaved.add(server_id)
        self._launched.pop(server_id, None)
        self._over[server_id] = now
        self._events[server_id] = _Event(FkPhase.WAITING, now)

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

    def added(self, server_id: str) -> list[tuple[str, int, int, int, int, int, float]]:
        """Lock chests created in game: name, x, y, z, day, seconds, wall-clock time."""
        with self._lock:
            return list(self._added.get(server_id, {}).values())

    def _follow_up(self, server_id: str, message: str) -> None:
        """A typed rule or a new chest is told on the line after it."""
        with self._lock:
            if server_id not in self._runs:
                return
            typed = self._typed.pop(server_id, None)
            creating = self._creating.pop(server_id, None)
            if creating and (details := _CHEST_DETAILS.fullmatch(message)):
                unit = next(
                    (n for word, n in _UNITS.items() if details[3].casefold().startswith(word)), 0
                )
                if unit:
                    name, x, y, z = creating
                    added = self._added.setdefault(server_id, {})
                    added[f"{x}-{y}-{z}"] = (
                        name,
                        x,
                        y,
                        z,
                        int(details[1]),
                        int(details[2]) * unit,
                        time.time(),
                    )
                    while len(added) > 256:
                        del added[next(iter(added))]
            if gone := _RULE_TYPED.fullmatch(message):
                self._typed[server_id] = (gone[1], gone[2])
            elif made := _CHEST_CREATED.fullmatch(message):
                self._creating[server_id] = (
                    made[1] or made[2],
                    int(made[3]),
                    int(made[4]),
                    int(made[5]),
                )
            callback = self.on_rule
        if typed and callback and _confirms(*typed, message):
            callback(server_id, *typed)

    def run(self, server_id: str) -> object | None:
        with self._lock:
            return self._runs.get(server_id)

    def runs(self) -> dict[str, object]:
        """The servers that run, each with what tells this run from the others."""
        with self._lock:
            return dict(self._runs)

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
            if (told := _LINES.get(clean(text))) is not None:
                self._record(server_id, told)
            waiter[1].put(reply)
            return
        self._follow_up(server_id, _CODES.sub("", _ANSI.sub("", text)).strip())
        if "[Fk]" in text and (
            gone := _CHEST_REMOVED.fullmatch(_CODES.sub("", _ANSI.sub("", text)).strip())
        ):
            with self._lock:
                if server_id in self._runs:
                    name = (gone[1] or gone[2]).casefold()
                    removed = self._removed.setdefault(server_id, {})
                    removed[name] = time.time()
                    # A chest made in game since the last save goes with its name.
                    added = self._added.get(server_id, {})
                    for key in [k for k, c in added.items() if c[0].casefold() == name]:
                        del added[key]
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
        if self._ordered(server_id, text):
            if self.on_order is not None:
                self.on_order(server_id, self._clock())
            return
        if (name := logged_in(text)) is not None:
            if self.on_join is not None:
                self.on_join(server_id, name)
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
        elif death := _DEATH.fullmatch(message):
            killer = _KILLER.search(death[2])
            with self._lock:
                if server_id in self._runs:
                    falls = self._falls.setdefault(server_id, deque(maxlen=_MAX_FALLS))
                    falls.append(FkFall(death[1], killer[1] if killer else None, self._clock()))

    def _ordered(self, server_id: str, text: str) -> bool:
        """A start or a complete stop of the game, typed by a player or in the console
        tab: MineControl waits for the answers to its own."""
        if "fk game st" not in text.casefold():
            return False
        with self._lock:
            if server_id not in self._runs:
                return False
            if sent := _ORDER_SENT.match(text):
                pending = self._pending.get(server_id)
                return pending is None or pending[0] != sent[1].casefold()
            typed = _ORDER_TYPED.fullmatch(_ANSI.sub("", text).strip())
            if typed is None:
                return False
            if typed[2].casefold() == "start":
                return True
            now = self._clock()
            first = self._stops.pop(server_id, None)
            if first and first[0] == typed[1] and now - first[1] <= _STOP_WINDOW:
                return True
            self._stops[server_id] = (typed[1], now)
            return False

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
            self._forget_game(server_id)
            self._samples.pop(server_id, None)
            self._removed.pop(server_id, None)
            self._typed.pop(server_id, None)
            self._creating.pop(server_id, None)
            self._added.pop(server_id, None)

    def state(self, server_id: str, saved: FkSaved | None) -> FkLive:
        with self._lock:
            event = self._events.get(server_id)
            over = self._over.get(server_id)
            if saved is not None and over is not None and saved.at <= over:
                saved = None  # it tells about a game that is over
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
            autosave = server_id not in self._unsaved
        pending = waiting[0] if waiting else None
        phase, since = (saved.phase, saved.at) if saved else (FkPhase.UNKNOWN, None)
        if event and (since is None or event.at >= since):
            phase, since = event.phase, event.at
        if phase is FkPhase.STARTING and since and self._clock() - since >= COUNTDOWN:
            phase = FkPhase.STARTED
        live = FkLive(phase, pending=pending, autosave=autosave)
        if phase in PLAYING:
            if event and event.day_at and (saved is None or event.day_at >= saved.at):
                return replace(live, day=event.day, read_at=event.day_at, day_source="console")
            if saved and saved.phase in PLAYING and saved.day:
                return replace(live, day=saved.day, read_at=saved.at, day_source="save")
        return live

    def _record(self, server_id: str, phase: FkPhase, day: int | None = None) -> None:
        with self._lock:
            now = self._clock()
            action, sent_at = self._pending.pop(server_id, (None, now))
            previous = self._events.get(server_id)
            known = previous.phase if previous else FkPhase.UNKNOWN
            if phase is FkPhase.STARTING:  # a start was refused: a game runs already
                if action == "start":
                    self._launch(server_id, sent_at)  # MineControl always sends it twice
                    return
                if known in UNDERWAY:
                    return
                phase = FkPhase.STARTED
            if phase is FkPhase.WAITING:
                if action == "stop" or known in UNDERWAY:
                    self._stopped(server_id, now)
                    return
                self._over[server_id] = now
            at = now if day else None
            if day is None and phase in PLAYING and previous and known in PLAYING:
                day, at = previous.day, previous.day_at
            self._events[server_id] = _Event(phase, now, day, at)
