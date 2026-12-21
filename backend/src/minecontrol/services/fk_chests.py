"""FallenKingdom lock chests: the list from the plugin's save file (read only)."""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_console import _ANSI, FK_SAVE, MAX_SAVE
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
    return LockedChest(key, x, y, z, day, seconds, name, state if state in _STATES else "UNKNOWN")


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


def saved_at(directory: Path) -> float:
    """When the plugin last wrote its save, 0 when unknown."""
    try:
        return locate(directory, FK_SAVE).stat().st_mtime
    except (OSError, RuleViolationError, ValueError):
        return 0.0


# --------------------------------------------------------------- chest content

SLOTS = 27
MAX_DATA = 64 * 1024
_ITEM = re.compile(r"[a-z0-9_]{1,64}")
_NAMESPACED = re.compile(r"([a-z0-9_.-]{1,32}):([a-z0-9_/.-]{1,64})")


class InvalidChestDataError(ValueError):
    """Console data that does not describe a chest's items."""


class ChestSlot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    item: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    amount: int = Field(ge=1, le=99)
    protected: bool = False


class ChestContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    token: str = Field(pattern=r"^[0-9a-f]{24}$")
    slots: list[ChestSlot | None] = Field(min_length=SLOTS, max_length=SLOTS)


class _Snbt:
    """A bounded reader for the SNBT the server prints for ``data get``."""

    def __init__(self, text: str) -> None:
        if len(text) > MAX_DATA:
            raise InvalidChestDataError
        self.text = text
        self.pos = 0

    def fail(self) -> InvalidChestDataError:
        return InvalidChestDataError(f"Unexpected data at {self.pos}.")

    def skip(self) -> None:
        while self.pos < len(self.text) and self.text[self.pos] in " \t\r\n":
            self.pos += 1

    def peek(self) -> str:
        self.skip()
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def take(self, char: str) -> None:
        if self.peek() != char:
            raise self.fail()
        self.pos += 1

    def quoted(self) -> str:
        quote = self.text[self.pos]
        self.pos += 1
        out: list[str] = []
        while self.pos < len(self.text):
            char = self.text[self.pos]
            self.pos += 1
            if char == "\\" and self.pos < len(self.text):
                out.append(self.text[self.pos])
                self.pos += 1
            elif char == quote:
                return "".join(out)
            else:
                out.append(char)
        raise self.fail()

    def bare(self) -> str:
        start = self.pos
        while self.pos < len(self.text) and (
            self.text[self.pos].isalnum() or self.text[self.pos] in "_-.+"
        ):
            self.pos += 1
        if start == self.pos:
            raise self.fail()
        return self.text[start : self.pos]

    def value(self, depth: int = 0) -> object:
        if depth > 16:
            raise self.fail()
        char = self.peek()
        if char == "{":
            self.pos += 1
            fields: dict[str, object] = {}
            while self.peek() != "}":
                key = self.quoted() if self.peek() in "\"'" else self.bare()
                self.take(":")
                fields[key] = self.value(depth + 1)
                if self.peek() == ",":
                    self.pos += 1
                elif self.peek() != "}":
                    raise self.fail()
            self.pos += 1
            return fields
        if char == "[":
            self.pos += 1
            if self.text[self.pos : self.pos + 2] in ("B;", "I;", "L;"):
                self.pos += 2
            items: list[object] = []
            while self.peek() != "]":
                items.append(self.value(depth + 1))
                if self.peek() == ",":
                    self.pos += 1
                elif self.peek() != "]":
                    raise self.fail()
            self.pos += 1
            return items
        if char in ('"', "'"):
            return self.quoted()
        word = self.bare()
        number = re.fullmatch(r"(-?\d+)[bBsSlL]?", word)
        if number:
            return int(number[1])
        try:
            return float(word.rstrip("fFdD"))
        except ValueError:
            return word

    def document(self) -> object:
        result = self.value()
        if self.peek():
            raise self.fail()
        return result


def _slot(entry: object) -> tuple[int, ChestSlot]:
    if not isinstance(entry, dict):
        raise InvalidChestDataError("An item is not a compound.")
    slot = entry.get("Slot")
    count = entry.get("count", entry.get("Count"))
    name = entry.get("id")
    if type(slot) is not int or not 0 <= slot < SLOTS:
        raise InvalidChestDataError("Slot outside the chest.")
    if type(count) is not int or not 1 <= count <= 99:
        raise InvalidChestDataError("Unexpected item count.")
    match = _NAMESPACED.fullmatch(name) if isinstance(name, str) else None
    if match is None or not _ITEM.fullmatch(match[2]):
        raise InvalidChestDataError("Unexpected item id.")
    custom = "components" in entry or "tag" in entry or match[1] != "minecraft"
    return slot, ChestSlot(item=match[2], amount=count, protected=custom)


def parse_items(snbt: str) -> list[ChestSlot | None]:
    """The 27 slots of a chest from the ``Items`` list printed by the server."""
    try:
        data = _Snbt(snbt).document()
    except (IndexError, RecursionError) as exc:
        raise InvalidChestDataError("Truncated data.") from exc
    if not isinstance(data, list):
        raise InvalidChestDataError("Items is not a list.")
    slots: list[ChestSlot | None] = [None] * SLOTS
    for entry in data:
        index, item = _slot(entry)
        if slots[index] is not None:
            raise InvalidChestDataError("Two items in one slot.")
        slots[index] = item
    return slots


_ANSWER = re.compile(r"^(?:\[[^\]<>]{1,64}\] ?){1,2}: (?P<text>.*)$")
_NOTHING = "Found no elements matching Items"
_ERRORS = {
    "That position is not loaded": "unloaded",
    "The target block is not a block entity": "not_container",
}


def answer(line: str, x: int, y: int, z: int) -> str | None:
    """The server's reply to ``read_command``: SNBT, "" when empty, an error key, or None."""
    match = _ANSWER.match(_ANSI.sub("", line).strip())
    if match is None:
        return None
    text = match["text"]
    head = f"{x}, {y}, {z} has the following block data: "
    if text.startswith(head):
        return text[len(head) :]
    if text == _NOTHING:
        return ""
    return _ERRORS.get(text)


def read_command(x: int, y: int, z: int) -> str:
    return f"data get block {x} {y} {z} Items"


def write_commands(
    x: int, y: int, z: int, before: list[ChestSlot | None], after: list[ChestSlot | None]
) -> list[str]:
    """One ``item replace`` per changed slot; protected items are never written."""
    commands = []
    for index, (old, new) in enumerate(zip(before, after, strict=True)):
        if old == new or (old and old.protected) or (new and new.protected):
            continue
        target = f"minecraft:{new.item} {new.amount}" if new else "minecraft:air"
        commands.append(f"item replace block {x} {y} {z} container.{index} with {target}")
    return commands
