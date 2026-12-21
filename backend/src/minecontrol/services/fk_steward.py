"""Console-only protocol with MineControl's optional, independent Paper adapter."""

import queue
import re
import secrets
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_console import FkTracker
from minecontrol.services.lifecycle import Lifecycle

JAR = Path(__file__).parents[1] / "MineControlFK.jar"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Pos(BaseModel):
    x: int
    y: int
    z: int


class Player(Pos):
    name: str = Field(pattern=r"^[a-zA-Z0-9_]{3,16}$")
    dimension: str = Field(pattern=r"^[a-zA-Z_]{1,32}$")


class Chest(Pos):
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    day: int
    seconds: int
    name: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,32}$")
    owner: str = Field(pattern=r"^[a-zA-Z0-9_]{3,16}$")


class Scan(BaseModel):
    players: list[Player]
    chests: list[Chest]


class Teleport(Strict):
    player: str = Field(pattern=r"^[a-zA-Z0-9_]{3,16}$")


class Lock(Strict):
    day: int = Field(ge=1, le=99)
    seconds: int = Field(ge=1, le=3600)
    name: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,32}$")


class Slot(Strict):
    item: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    amount: int = Field(ge=1, le=99)
    protected: bool = False


class Inventory(Strict):
    token: str = Field(pattern=r"^[0-9a-f]{24}$")
    slots: list[Slot | None] = Field(min_length=27, max_length=27)


class Module(BaseModel):
    built: bool
    installed: bool
    supported: bool
    items: dict[str, int]


def _items(directory: Path) -> dict[str, int]:
    path = locate(directory, "plugins/MineControlFK/items.txt")
    try:
        if not path.is_file():
            return {}
        with path.open("rb") as stream:
            raw = stream.read(256001)
        if len(raw) > 256000:
            return {}
        result = {}
        for line in raw.decode("ascii").splitlines():
            if match := re.fullmatch(r"([a-z0-9_]{1,64}):([1-9][0-9]?)", line):
                result[match[1]] = int(match[2])
        return result
    except (OSError, ValueError):
        return {}


def info(directory: Path, version: str) -> Module:
    major = tuple(int(x) for x in re.findall(r"\d+", version)[:2])
    return Module(
        built=JAR.is_file(),
        installed=locate(directory, "plugins/" + JAR.name).is_file(),
        supported=major >= (1, 18),
        items=_items(directory),
    )


def install(directory: Path, version: str) -> None:
    status = info(directory, version)
    if not status.supported or not status.built or status.installed:
        raise ConflictError("fk_bridge", "Adapter unavailable or already installed.")
    target = locate(directory, "plugins/" + JAR.name)
    target.parent.mkdir(exist_ok=True)
    data = JAR.read_bytes()
    try:
        with target.open("xb") as file:
            file.write(data)
    except OSError as exc:
        raise ConflictError("server_files_in_use", "Cannot install module.") from exc


def slot_arg(slot: Slot | None) -> str:
    if slot is None:
        return "-"
    if slot.protected:
        return "keep"
    return f"{slot.item}:{slot.amount}"


def request(
    tracker: FkTracker,
    lifecycle: Lifecycle,
    sid: str,
    action: Literal["scan", "open", "save"],
    chest_id: str = "",
    inventory: Inventory | None = None,
) -> Scan | Inventory:
    nonce = secrets.token_hex(12)
    run = tracker.run(sid)
    if run is None:
        raise ConflictError("server_not_running", "No live console.")
    command = f"minecontrolfk:mcfk {nonce} {action}"
    if action != "scan":
        if not re.fullmatch("[a-f0-9]{32}", chest_id):
            raise RuleViolationError("fk_lock", "Unknown chest.")
        command += " " + chest_id
    if inventory:
        command += " " + inventory.token + " " + ";".join(map(slot_arg, inventory.slots))
    inbox = tracker.receive(sid, nonce)
    try:
        lifecycle.send_internal(sid, command)
        response = inbox.get(timeout=2.5)
        if tracker.run(sid) is not run:
            raise ConflictError("fk_run_changed", "Server restarted.")
    except queue.Empty as exc:
        raise ConflictError("fk_bridge", "No adapter response.") from exc
    finally:
        tracker.forget(sid, nonce)
    return parse(response, nonce, action == "scan")


def parse(response: str, nonce: str, scan: bool) -> Scan | Inventory:
    if response in {"unloaded", "busy", "missing", "changed", "invalid"}:
        raise ConflictError("fk_chest_" + response, "Chest unavailable.")
    try:
        if scan and response.startswith("live:"):
            online, targets = response[5:].split("|")
            players = []
            for row in filter(None, online.split(";")):
                name, x, y, z, dimension = row.split(",")
                players.append(Player(name=name, x=int(x), y=int(y), z=int(z), dimension=dimension))
            chests = []
            for row in filter(None, targets.split(";")):
                key, x, y, z, day, duration, title, owner = row.split(",")
                chests.append(
                    Chest(
                        id=key,
                        x=int(x),
                        y=int(y),
                        z=int(z),
                        day=int(day),
                        seconds=int(duration),
                        name=title,
                        owner=owner,
                    )
                )
            return Scan(players=players, chests=chests)
        if not scan and response.startswith("items:"):
            slots: list[Slot | None] = []
            for cell in response[6:].split(";"):
                if cell == "-":
                    slots.append(None)
                else:
                    item, amount, *extra = cell.split(":")
                    slots.append(Slot(item=item, amount=int(amount), protected=bool(extra)))
            return Inventory(token=nonce, slots=slots)
    except ValueError as exc:
        raise ConflictError("fk_bridge", "Invalid adapter response.") from exc
    raise ConflictError("fk_bridge", "Adapter unavailable.")
