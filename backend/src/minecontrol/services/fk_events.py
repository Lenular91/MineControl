"""Per-run FK chat and timed prizes. No plugin files, no commands supplied by users."""

import json
import math
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.fk_console import FkLive, FkPhase
from minecontrol.services.fk_maps import Arena


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Announcement(Payload):
    text: str = Field(
        min_length=1, max_length=180, pattern=r"^[a-zA-ZÀ-ÖØ-öø-ÿ0-9 _.,!?%():+'\u2019\-]+$"
    )
    tone: Literal["gold", "aqua", "red"] = "gold"

    @model_validator(mode="after")
    def meaningful(self) -> "Announcement":
        if not self.text.strip():
            raise ValueError("Message required.")
        return self


class Automatic(Payload):
    enabled: bool


class Reward(Payload):
    item: Literal[
        "diamond",
        "golden_apple",
        "ender_pearl",
        "iron_ingot",
        "arrow",
        "obsidian",
        "cooked_beef",
        "experience_bottle",
        "emerald",
        "gold_ingot",
        "tnt",
    ]
    count: int = Field(ge=1, le=64)

    @model_validator(mode="after")
    def stack(self) -> "Reward":
        if self.item == "ender_pearl" and self.count > 16:
            raise ValueError("At most 16 pearls per stack.")
        return self


class Prize(Payload):
    world: str = Field(min_length=1, max_length=255)
    x: int = Field(ge=-29999984, le=29999984)
    z: int = Field(ge=-29999984, le=29999984)
    y: int | None = Field(default=None, ge=-63, le=318)
    spawn: int = Field(ge=0, le=7200)
    reveal: int = Field(ge=0, le=7200)
    cooldown: int = Field(ge=5, le=1800)
    rewards: list[Reward] = Field(min_length=1, max_length=9)
    message: Announcement

    @model_validator(mode="after")
    def timing(self) -> "Prize":
        if self.reveal > self.spawn + self.cooldown:
            raise ValueError("Reveal coordinates before unlocking.")
        return self


@dataclass(frozen=True)
class Spot:
    x: int
    z: int
    nearest: int
    farthest: int


def evaluate(area: Arena, bases: list[tuple[int, int, int]], x: int, z: int) -> Spot | None:
    if 2 * (max(abs(x - area.x), abs(z - area.z)) + 2) >= area.side or len(bases) < 2:
        return None
    if any(max(abs(x - bx), abs(z - bz)) <= r + 5 for bx, bz, r in bases):
        return None
    distances = [math.hypot(x - bx, z - bz) for bx, bz, _ in bases]
    return Spot(x, z, round(min(distances)), round(max(distances)))


def fair_spot(area: Arena, bases: list[tuple[int, int, int]]) -> Spot:
    """Minimize spread, then travel, inside the bounding box of base centres."""
    if len(bases) < 2:
        raise RuleViolationError("fk_roster", "At least two teams are needed.")
    xs, zs, _ = zip(*bases, strict=True)
    lo, hi = min(xs), max(xs)
    bottom, top = min(zs), max(zs)
    # Include the barycentre for rotated layouts and the exact middle for duels.
    cx, cz = round(sum(xs) / len(xs)), round(sum(zs) / len(zs))
    best = evaluate(area, bases, cx, cz)

    def score(p: Spot) -> tuple[int, int, int]:
        return p.farthest - p.nearest, p.farthest, abs(p.x - cx) + abs(p.z - cz)

    step = max(1, max(hi - lo, top - bottom) // 40)
    while True:
        for x in range(lo, hi + 1, step):
            for z in range(bottom, top + 1, step):
                point = evaluate(area, bases, x, z)
                if point and (not best or score(point) < score(best)):
                    best = point
        if not best or step == 1:
            break
        lo, hi = max(min(xs), best.x - step), min(max(xs), best.x + step)
        bottom, top = max(min(zs), best.z - step), min(max(zs), best.z + step)
        step = max(1, step // 6)
    if not best:
        raise RuleViolationError("fk_prize_spot", "Choose another position.")
    return best


def chat(text: str, tone: str = "gold") -> str:
    body = {
        "text": "[FK] ",
        "color": tone,
        "bold": True,
        "extra": [{"text": text, "color": "white", "bold": False}],
    }
    return "minecraft:tellraw @a " + json.dumps(body, ensure_ascii=False, separators=(",", ":"))


def duration(seconds: int) -> str:
    minutes, sec = divmod(seconds, 60)
    if not minutes:
        return f"{sec} s"
    return f"{minutes} min {sec:02d} s" if sec else f"{minutes} min"


Stage = Literal["scheduled", "locating", "locked", "checking", "sent", "cancelled", "failed"]


@dataclass(frozen=True)
class PrizeStatus:
    phase: Stage
    x: int
    z: int
    y: int | None
    until_spawn: int
    until_reveal: int
    until_open: int
    revealed: bool


@dataclass
class Drop:
    prize: Prize
    token: str = field(default_factory=lambda: "mcfk_" + secrets.token_hex(10))
    phase: Stage = "scheduled"
    elapsed: float = 0
    revealed: bool = False
    next_probe: float = 0
    opened_at: float = 0
    last_count: int = 0

    @property
    def active(self) -> bool:
        return self.phase in ("scheduled", "locating", "locked", "checking")

    @property
    def target(self) -> str:
        return f"@e[type=minecraft:item_display,tag={self.token},limit=1]"

    def status(self) -> PrizeStatus:
        p = self.prize
        remaining = (
            self.opened_at - self.elapsed
            if self.phase in ("locked", "checking", "sent")
            else p.cooldown + max(0, p.spawn - self.elapsed)
        )
        return PrizeStatus(
            self.phase,
            p.x,
            p.z,
            p.y,
            max(0, math.ceil(p.spawn - self.elapsed)),
            max(0, math.ceil(p.reveal - self.elapsed)),
            max(0, math.ceil(remaining)),
            self.revealed,
        )

    def marker(self) -> list[str]:
        p = self.prize
        pos = f"{p.x} {p.y if p.y is not None else 0} {p.z}"
        surface = "positioned over motion_blocking_no_leaves " if p.y is None else ""
        display = (
            '{Tags:["'
            + self.token
            + '"],Invulnerable:1b,item:{id:"minecraft:chest",count:1},item_display:"fixed"}'
        )
        return [
            "minecraft:execute in minecraft:overworld "
            f"positioned {pos} if loaded ~ ~ ~ unless entity {self.target} {surface}"
            "if block ~ ~ ~ minecraft:air if block ~ ~1 ~ minecraft:air "
            "unless block ~ ~-1 ~ minecraft:air unless block ~ ~-1 ~ minecraft:water "
            "unless block ~ ~-1 ~ minecraft:lava "
            f"run minecraft:summon minecraft:item_display ~ ~0.5 ~ {display}",
            self.probe(),
        ]

    def probe(self) -> str:
        return (
            "minecraft:execute in minecraft:overworld run "
            f"minecraft:data get entity {self.target} Tags"
        )

    def cleanup(self) -> str:
        return f"minecraft:execute in minecraft:overworld run minecraft:kill {self.target}"

    def release(self) -> list[str]:
        # Until now the only object in the world was a non-interactive display.
        # Never touch an existing block, a nearby chest, or a marker of another drop.
        items = ",".join(
            f'{{Slot:{i}b,id:"minecraft:{item.item}",count:{item.count}}}'
            for i, item in enumerate(self.prize.rewards)
        )
        guard = " ".join(
            f"unless block {pos} minecraft:chest"
            for pos in ("~1 ~ ~", "~-1 ~ ~", "~ ~ ~1", "~ ~ ~-1")
        )
        prefix = f"minecraft:execute in minecraft:overworld as {self.target} at @s "
        return [
            prefix
            + "if block ~ ~ ~ minecraft:air if block ~ ~1 ~ minecraft:air "
            + guard
            + " store success entity @s Glowing byte 1 run "
            "minecraft:setblock ~ ~ ~ minecraft:chest{Items:[" + items + "]} keep",
            prefix + "if entity @s[nbt={Glowing:1b}] run " + chat("Le coffre est ouvert !", "aqua"),
            prefix
            + "unless entity @s[nbt={Glowing:1b}] run "
            + chat("Emplacement bloqué. Coffre annulé.", "red"),
            self.cleanup(),
        ]

    def advance(self, seconds: float, seen: bool) -> list[str]:
        if not self.active:
            return []
        self.elapsed += seconds
        p = self.prize
        commands = []
        if not self.revealed and self.elapsed >= p.reveal:
            self.revealed = True
            altitude = f" · Y {p.y}" if p.y is not None else ""
            commands.append(
                chat(f"Point de rendez-vous du coffre · X {p.x}{altitude} · Z {p.z}", "aqua")
            )
        if self.phase == "scheduled" and self.elapsed >= p.spawn:
            self.phase = "locating"
        if self.phase == "locating":
            if seen:
                self.phase = "locked"
                self.opened_at = self.elapsed + p.cooldown
                self.last_count = p.cooldown
                commands.append(chat(f"Coffre en place ! Ouverture dans {duration(p.cooldown)}."))
            elif self.elapsed > max(p.reveal, p.spawn) + 180:
                self.phase = "failed"
                commands.extend(
                    [self.cleanup(), chat("Point inaccessible. Événement annulé.", "red")]
                )
            elif self.elapsed >= self.next_probe:
                self.next_probe = self.elapsed + 5
                commands.extend(self.marker())
        # A player may have left since the marker was created. Ask for a
        # fresh observation before the single, non-repeatable placement.
        if self.phase == "checking":
            if seen:
                self.phase = "sent"
                commands.extend(self.release())
            elif self.elapsed > self.opened_at + 180:
                self.phase = "failed"
                commands.extend([self.cleanup(), chat("Zone inaccessible. Coffre annulé.", "red")])
            elif self.elapsed >= self.next_probe:
                self.next_probe = self.elapsed + 5
                commands.append(self.probe())
        if self.phase == "locked":
            remaining = math.ceil(self.opened_at - self.elapsed)
            if remaining <= 0:
                self.phase = "checking"
                self.next_probe = self.elapsed + 5
                commands.append(self.probe())
            elif remaining in (60, 30, 10, 5, 3, 2, 1) and remaining != self.last_count:
                self.last_count = remaining
                commands.append(chat(f"Ouverture du coffre dans {duration(remaining)}."))
        return commands


MILESTONES = {
    "pvpCap": "PvP activé",
    "netherCap": "Nether ouvert",
    "tntCap": "assauts autorisés",
    "endCap": "End ouvert",
}


@dataclass(frozen=True)
class VisitStatus:
    team: str
    number: int
    total: int
    state: Literal["visiting", "finished", "interrupted"]


@dataclass
class Tour:
    player: str
    world: str
    bases: tuple[tuple[str, int, int, int], ...]
    start: float
    previous: tuple[str, str, object] | None
    index: int = 0
    state: Literal["visiting", "finished", "interrupted"] = "visiting"

    def status(self) -> VisitStatus:
        return VisitStatus(self.bases[self.index][0], self.index + 1, len(self.bases), self.state)


@dataclass
class SessionEvents:
    run: object
    automatic: bool = False
    last_day: int | None = None
    last_at: float | None = None
    drop: Drop | None = None
    tour: Tour | None = None

    def tick(
        self,
        now: float,
        live: FkLive,
        rules: dict[str, int | bool],
        seen: bool,
        send: Callable[[str], None],
    ) -> None:
        drop = self.drop
        if live.pending == "stop" or live.phase == FkPhase.WAITING:
            self.last_day = 0
            if drop and drop.active:
                drop.phase = "cancelled"
                send(drop.cleanup())
        if live.phase != FkPhase.STARTED or live.pending:
            self.last_at = None
            return
        delta = max(0, now - self.last_at) if self.last_at is not None else 0
        self.last_at = now
        if self.automatic and live.day is not None:
            previous = self.last_day
            self.last_day = max(previous or 0, live.day)
            if previous is not None and live.day > previous:
                reached = [
                    name
                    for key, name in MILESTONES.items()
                    if key in rules and previous < int(rules[key]) <= live.day
                ]
                if reached:
                    send(
                        chat(
                            f"Jour {live.day} · calendrier FK · " + ", ".join(reached) + ".",
                            "aqua",
                        )
                    )
        if drop:
            for command in drop.advance(delta, seen):
                send(command)
