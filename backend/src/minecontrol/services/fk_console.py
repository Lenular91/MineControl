"""Fallen Kingdom: the game's state, read from the server's console (ADR 0042).

The plugin announces each step of a game in the chat, which the server also
writes to its console: the countdown, the start, each new day, each opening
(PvP, assaults, Nether, End), captures, eliminations and the winners. The
tracker recognises those lines (the plugin's French messages, colour codes
removed) and keeps what they say for each server's current run. Nothing is
guessed: without a recognised line the state stays « unknown ».

It also tells when a server is ready (Minecraft's « Done (…)! » line), so
rules saved while the server was stopped can be sent then.
"""

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import StrEnum

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_CODES = re.compile(r"[§&][0-9a-fk-orA-FK-OR]")
_MESSAGE = re.compile(r"^\[[^\]]*\] \[[^\]]*\]: (?:\[Fk\] )?(?P<text>.*)$")

_STARTING = re.compile(r"^La partie démarre dans \d+")
_STARTED = re.compile(r"^La partie commence, bonne chance")
_DAY = re.compile(r"^Jour (\d+)\s*$")
_OPENINGS = {
    "pvp": re.compile(r"^Le pvp est désormais actif"),
    "assault": re.compile(r"^Les assauts sont désormais actifs"),
    "nether": re.compile(r"^Le nether est désormais ouvert"),
    "end": re.compile(r"^L'end est désormais ouvert"),
}
_CAPTURE = re.compile(r"^L'équipe (\w+) a capturé la salle des coffres de l'équipe (\w+)")
_ELIMINATED = re.compile(r"^(\w{3,16}) est éliminé !")
_WINNERS = re.compile(r"^Gagnants : (.+?)\s*$")
_READY = re.compile(r"Done \([0-9.,]+s\)!")


class FkPhase(StrEnum):
    UNKNOWN = "unknown"
    STARTING = "starting"
    STARTED = "started"
    FINISHED = "finished"


@dataclass(frozen=True)
class FkLive:
    phase: FkPhase = FkPhase.UNKNOWN
    day: int | None = None
    opened: frozenset[str] = field(default_factory=frozenset)
    eliminated: tuple[str, ...] = ()
    captured: tuple[tuple[str, str], ...] = ()
    winners: str | None = None


def clean(line: str) -> str:
    """The message part of a console line, without colour codes."""
    text = _CODES.sub("", _ANSI.sub("", line)).strip()
    match = _MESSAGE.match(text)
    return match.group("text").strip() if match else text


def advance(state: FkLive, text: str) -> FkLive:
    """The state after one cleaned console message."""
    if _STARTED.match(text):
        return replace(state, phase=FkPhase.STARTED)
    if _STARTING.match(text):
        return replace(state, phase=FkPhase.STARTING)
    if match := _DAY.match(text):
        return replace(state, phase=FkPhase.STARTED, day=int(match.group(1)))
    for key, pattern in _OPENINGS.items():
        if pattern.match(text):
            return replace(state, opened=state.opened | {key})
    if match := _CAPTURE.match(text):
        return replace(state, captured=(*state.captured, (match.group(1), match.group(2))))
    if match := _ELIMINATED.match(text):
        return replace(state, eliminated=(*state.eliminated, match.group(1)))
    if match := _WINNERS.match(text):
        return replace(state, phase=FkPhase.FINISHED, winners=match.group(1))
    return state


class FkTracker:
    """A console listener keeping each server's game state for its current run."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._states: dict[str, FkLive] = {}
        self.on_ready: Callable[[str], None] | None = None

    def begin(self, server_id: str) -> None:
        with self._lock:
            self._states[server_id] = FkLive()

    def line(self, server_id: str, text: str) -> None:
        if _READY.search(text):
            callback = self.on_ready
            if callback is not None:
                callback(server_id)
            return
        message = clean(text)
        with self._lock:
            current = self._states.get(server_id, FkLive())
            updated = advance(current, message)
            if updated is not current:
                self._states[server_id] = updated

    def end(self, server_id: str) -> None:
        """The run is over: its last state stays readable until the next run."""

    def state(self, server_id: str) -> FkLive:
        with self._lock:
            return self._states.get(server_id, FkLive())
