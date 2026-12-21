"""Per-run FK chat: announcements, calendar milestones and the base tour."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from minecontrol.services.fk_console import FkLive, FkPhase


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


def chat(text: str, tone: str = "gold") -> str:
    body = {
        "text": "[FK] ",
        "color": tone,
        "bold": True,
        "extra": [{"text": text, "color": "white", "bold": False}],
    }
    return "minecraft:tellraw @a " + json.dumps(body, ensure_ascii=False, separators=(",", ":"))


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
    tour: Tour | None = None

    def tick(
        self,
        live: FkLive,
        rules: dict[str, int | bool],
        send: Callable[[str], None],
    ) -> None:
        if live.pending == "stop" or live.phase == FkPhase.WAITING:
            self.last_day = 0
        if live.phase != FkPhase.STARTED or live.pending:
            return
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
