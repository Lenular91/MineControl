"""FallenKingdom lock chests: the list from the plugin's save file (read only)."""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_console import FK_SAVE, MAX_SAVE
from minecontrol.services.fk_maps import world_name

_STATES = frozenset(("LOCKED", "UNLOCKED", "UNLOCKING"))
_NAME = re.compile(r"[^\x00-\x1f\x7f§]{1,32}")
_KEY = re.compile(r"-?\d{1,8}--?\d{1,4}--?\d{1,8}")


@dataclass(frozen=True)
class LockedChest:
    key: str
    x: int
    y: int
    z: int
    day: int
    seconds: int
    name: str
    state: str


def _number(value: object, low: int, high: int) -> int | None:
    return value if type(value) is int and low <= value <= high else None


def _chest(key: object, entry: object, world: str) -> LockedChest | None:
    if not isinstance(key, str) or not _KEY.fullmatch(key) or not isinstance(entry, dict):
        return None
    loc = entry.get("Loc")
    if not isinstance(loc, dict) or str(loc.get("World", "")).casefold() != world.casefold():
        return None
    x = _number(loc.get("x"), -30_000_000, 30_000_000)
    y = _number(loc.get("y"), -2048, 4096)
    z = _number(loc.get("z"), -30_000_000, 30_000_000)
    day = _number(entry.get("Day"), 1, 999)
    seconds = _number(entry.get("Time"), 0, 86_400)
    name = entry.get("Name")
    if x is None or y is None or z is None or day is None or seconds is None:
        return None
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        return None
    state = str(entry.get("State"))
    return LockedChest(key, x, y, z, day, seconds, name, state if state in _STATES else "LOCKED")


def read_chests(text: str, world: str) -> list[LockedChest]:
    """The lock chests of one world in save.yml; invalid entries are skipped."""
    try:
        data = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError):
        return []
    plugin = data.get("FkPI") if isinstance(data, dict) else None
    manager = plugin.get("LockedChestsManager") if isinstance(plugin, dict) else None
    chests = manager.get("LockedChests") if isinstance(manager, dict) else None
    if not isinstance(chests, dict):
        return []
    found = (_chest(key, entry, world) for key, entry in chests.items())
    return [chest for chest in found if chest is not None]


def load_chests(directory: Path) -> list[LockedChest]:
    """The active world's lock chests; none when the save is missing or unreadable."""
    try:
        path = locate(directory, FK_SAVE)
        if not path.is_file() or path.stat().st_size > MAX_SAVE:
            return []
        with path.open("rb") as stream:
            data = stream.read(MAX_SAVE + 1)
        if len(data) > MAX_SAVE:
            return []
        return read_chests(data.decode("utf-8-sig"), world_name(directory))
    except (OSError, UnicodeError, RuleViolationError, ValueError):
        return []
