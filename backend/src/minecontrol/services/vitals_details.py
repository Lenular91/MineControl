"""What takes longer to ask a server: only while somebody looks at it (ADR 0104).

The chunks and the entities of each world, the arenas that are awake, and how long the last
ones took to wake up. Several people who look at the same time share one answer.
"""

import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import VitalsLevel
from minecontrol.services.minigames import installed_arenas, minigames_bundle
from minecontrol.services.rcon import RconClient, RconError
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties
from minecontrol.services.vitals import Missing, VitalsSampler
from minecontrol.services.vitals_answers import (
    CHUNKS,
    Wake,
    read_arena,
    read_chunks,
    read_count,
    read_score,
    read_wake,
)

SHARED_SECONDS = 4.0
_MOST_WORLDS = 30
_MOST_ARENAS = 60  # awake at the same time: each is one question
_WORLD = re.compile(r"[a-z0-9_.-]{1,64}:[a-z0-9_./-]{1,64}")
_STORE = "storage minijeux:veille"
_MOST_WAKES = 20
_PLACE = re.compile(r"_([sm])(\d+)$")


@dataclass(frozen=True, slots=True)
class WorldVitals:
    world: str
    loaded: int  # chunks
    ticking: int | None  # those where creatures move
    entities: int | None


@dataclass(frozen=True, slots=True)
class ArenasVitals:
    total: int | None  # None: the arenas cannot be read
    awake: list[str]
    waking: list[str]


@dataclass(frozen=True, slots=True)
class Details:
    worlds: list[WorldVitals] = field(default_factory=list)
    worlds_missing: Missing | None = None
    arenas: ArenasVitals | None = None
    arenas_missing: Missing | None = None
    wakes: list[Wake] | None = None  # oldest first, since the server started

    @staticmethod
    def without(why: Missing) -> "Details":
        return Details(worlds_missing=why, arenas_missing=why)


def arena_name(arena: str) -> str:
    """As the players read it: « Dropper · Puits », « Rush · salle 2 »."""
    bundle = minigames_bundle()
    game_id = _PLACE.sub("", arena)
    game = next((game.name for game in bundle.games if game.id == game_id), None)
    if game is None:
        return arena
    course = next((race.map for race in bundle.races if race.id == arena), None)
    if course is not None:
        return f"{game} · {course}"
    place = _PLACE.search(arena)
    if place is None:
        return game
    return f"{game} · {'salle' if place[1] == 's' else 'carte'} {place[2]}"


def _dimension(world: str, level: str) -> str | None:
    """The name commands know: Paper used to print that of the folder."""
    if world.startswith(level) and ":" not in world:
        known = {"": "overworld", "_nether": "the_nether", "_the_end": "the_end"}
        world = known.get(world.removeprefix(level), world)
    world = world if ":" in world else f"minecraft:{world.lower()}"
    return world if _WORLD.fullmatch(world) else None


class VitalsDetails:
    def __init__(
        self,
        sampler: VitalsSampler,
        layout: DataLayout,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.sampler = sampler
        self.layout = layout
        self.monotonic = monotonic
        self._known: dict[str, tuple[int, float, Details]] = {}
        self._totals: dict[str, tuple[int, int | None]] = {}  # by run: read once
        self._lock = threading.Lock()

    def read(self, server_id: str, pid: int | None, *, minigames: bool) -> Details:
        if self.sampler.config(server_id).level is not VitalsLevel.ADVANCED:
            return Details.without(Missing.OFF)
        if pid is None:
            with self._lock:
                self._known.pop(server_id, None)
            return Details.without(Missing.STOPPED)
        client = self.sampler.client(server_id, pid)
        if isinstance(client, Missing):
            return Details.without(client)
        with self._lock:
            known = self._known.get(server_id)
            if known and known[0] == pid and self.monotonic() - known[1] < SHARED_SECONDS:
                return known[2]
            try:
                details = self._ask(server_id, pid, client, minigames=minigames)
            except RconError:
                details = Details.without(Missing.NO_ANSWER)
            self._known[server_id] = (pid, self.monotonic(), details)
            return details

    def _ask(self, server_id: str, pid: int, client: RconClient, *, minigames: bool) -> Details:
        directory = self.layout.server_dir(server_id)
        worlds = self._worlds(client, directory)
        arenas, wakes = None, None
        if minigames:
            up = self._list(client, "debout", _MOST_ARENAS, read_arena)
            if up is not None:
                states = {
                    arena: read_score(client.ask(f"scoreboard players get #{arena}_veille mj_n"))
                    for arena in up
                }
                arenas = ArenasVitals(
                    total=self._total(server_id, pid, directory),
                    awake=[arena for arena, state in states.items() if state == 2],
                    waking=[arena for arena, state in states.items() if state == 1],
                )
            wakes = self._list(client, "reveils", _MOST_WAKES, read_wake)
        return Details(
            worlds=worlds or [],
            worlds_missing=Missing.VERSION if worlds is None else None,
            arenas=arenas,
            arenas_missing=Missing.VERSION if arenas is None else None,
            wakes=wakes,
        )

    @staticmethod
    def _list[T](
        client: RconClient, name: str, most: int, read: Callable[[str], T | None]
    ) -> list[T] | None:
        """One question for each element, since a long answer is cut. None: an older server."""
        if not read_count(client.ask(f"execute if data {_STORE} {name}")):
            return None
        many = read_count(client.ask(f"execute if data {_STORE} {name}[]")) or 0
        asked = (client.ask(f"data get {_STORE} {name}[{k}]") for k in range(min(many, most)))
        return [found for text in asked if (found := read(text)) is not None]

    @staticmethod
    def _worlds(client: RconClient, directory: Path) -> list[WorldVitals] | None:
        chunks = read_chunks(client.ask(CHUNKS))
        if chunks is None:
            return None
        level = read_properties(directory / PROPERTIES_FILE).get("level-name") or "world"
        found = []
        for world in chunks[:_MOST_WORLDS]:
            name = _dimension(world.world, level)
            entities = None
            if name is not None:
                order = f"execute in {name} if entity @e[distance=0..]"
                entities = read_count(client.ask(order))
            found.append(WorldVitals(name or world.world, world.loaded, world.ticking, entities))
        return found

    def _total(self, server_id: str, pid: int, directory: Path) -> int | None:
        known = self._totals.get(server_id)
        if known is None or known[0] != pid:
            arenas = installed_arenas(directory)
            known = (pid, None if arenas is None else len(arenas.rooms))
            self._totals[server_id] = known
        return known[1]
