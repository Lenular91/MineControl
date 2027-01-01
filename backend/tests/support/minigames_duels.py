"""The fields of the duels, drawn from the data pack."""

import random
import re
from dataclasses import dataclass, field
from functools import cache
from operator import eq, ge, gt, le, lt

from support.minigames_pack import _data_pack

DUELS = {
    "bedwars": 4,
    "rush": 2,
    "tours": 2,
    "hikabrain": 2,
    "towers": 2,
    "peinture": 2,
    "banniere": 2,
}  # and how many teams
ROOMS = {
    "bedwars": 2,
    "rush": 3,
    "tours": 3,
    "hikabrain": 5,
    "towers": 3,
    "peinture": 3,
    "banniere": 3,
}  # games at the same time
HALLS = [
    *DUELS,
    *(f"{duel}_s{k}" for duel, count in ROOMS.items() for k in range(2, count + 1)),
]  # each room is an arena of its own, in this order
BEDS = ("bedwars", "rush")  # whoever loses their bed does not come back


@cache
def _constants() -> dict[str, int]:
    """The scores that hold a number, to divide by."""
    text = "\n".join(_data_pack().values())
    found = re.findall(r"^scoreboard players set (#\d+) mj_n (\d+)$", text, re.M)
    return {name: int(value) for name, value in found}


@dataclass
class Draw:
    """Runs the functions that make the teams: the scores of these players, and nothing else."""

    duel: str
    wishes: list[int]  # the team each player chose, 0 for none
    size: int  # of the teams they came for
    seed: int = 0
    evening: bool = False  # everybody plays, whatever the size
    scores: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.dice = random.Random(self.seed)  # noqa: S311 - a team draw, not a secret
        self.teams = list(self.wishes)
        self.pack = _data_pack()
        self.scores |= _constants()
        self.scores |= {f"#{self.duel}_mode": self.size, f"#{self.duel}_libre": int(self.evening)}
        self.run("tirage")

    def run(self, name: str, me: int | None = None) -> bool:
        """True when the function stopped at a « return »."""
        lines = self.pack[f"function/{self.duel}/{name}.mcfunction"].splitlines()
        return any(self.command(line, me) for line in lines)

    def players(self, selector: str, me: int | None) -> list[int]:
        if selector == "@s":
            assert me is not None
            return [me]
        assert f"tag=mj_vivant_{self.duel}" in selector, selector
        team = re.search(r"scores=\{mj_eq=(\d+)\}", selector)
        found = [n for n, mine in enumerate(self.teams) if not team or mine == int(team[1])]
        if "sort=random" in selector:
            self.dice.shuffle(found)
        return found[:1] if "limit=1" in selector else found

    def value(self, holder: str, objective: str, me: int | None) -> int:
        if objective == "mj_n":
            return self.scores.get(holder, 0)
        assert (holder, objective) == ("@s", "mj_eq")
        assert me is not None
        return self.teams[me]

    def command(self, line: str, me: int | None) -> bool:
        if line.startswith("execute "):
            return self.execute(line.removeprefix("execute "), me)
        if called := re.fullmatch(rf"function minijeux:{self.duel}/(\w+)", line):
            if re.match(r"excede|compte|range", called[1]):
                self.run(called[1], me)
            return False  # the others open the game: it is drawn by then
        if line.startswith("tellraw "):
            return False
        change = re.fullmatch(r"scoreboard players (set|add|remove) (\S+) (\w+) (-?\d+)", line)
        if change:
            how, holder, objective, value = change[1], change[2], change[3], int(change[4])
        else:
            both = re.fullmatch(r"scoreboard players operation (\S+) (\w+) (\S+) (\S+) (\w+)", line)
            assert both, line
            holder, objective, how = both[1], both[2], both[3]
            value = self.value(both[4], both[5], me)
        if objective == "mj_eq":
            assert how == "set", line
            for player in self.players(holder, me):
                self.teams[player] = value
            return False
        before = self.scores.get(holder, 0)
        self.scores[holder] = {
            "set": lambda: value,
            "=": lambda: value,
            "add": lambda: before + value,
            "+=": lambda: before + value,
            "remove": lambda: before - value,
            "-=": lambda: before - value,
            "*=": lambda: before * value,
            "/=": lambda: before // value,
            "%=": lambda: before % value,
            "<": lambda: min(before, value),
            ">": lambda: max(before, value),
        }[how]()
        return False

    def execute(self, line: str, me: int | None) -> bool:
        if line.startswith("run "):
            line = line.removeprefix("run ")
            if line.startswith("return run "):
                self.command(line.removeprefix("return run "), me)
                return True
            return self.command(line, me)
        if step := re.match(r"as (\S+) ", line):
            for player in self.players(step[1], me):
                self.execute(line[step.end() :], player)
            return False
        if step := re.match(r"at @s ", line):
            return self.execute(line[step.end() :], me)
        if step := re.fullmatch(r"store result score (\S+) mj_n if entity (\S+)", line):
            self.scores[step[1]] = len(self.players(step[2], me))
            return False
        if step := re.match(r"(if|unless) score (\S+) (\w+) matches (\d*)(\.\.)?(\d*) ", line):
            value = self.value(step[2], step[3], me)
            low, high = step[4], step[6] if step[5] else step[4]
            held = (not low or value >= int(low)) and (not high or value <= int(high))
        else:
            step = re.match(r"(if|unless) score (\S+) (\w+) (\S+) (\S+) (\w+) ", line)
            assert step, line
            test = {"=": eq, "<": lt, "<=": le, ">": gt, ">=": ge}[step[4]]
            held = test(self.value(step[2], step[3], me), self.value(step[5], step[6], me))
        return held is (step[1] == "if") and self.execute(line[step.end() :], me)
