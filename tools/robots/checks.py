"""What must be true before, during and after any game, whatever it is."""

import re
import time
from dataclasses import dataclass, field

import pack
import parlour  # noqa: F401 - its sheets
import stories  # noqa: F401 - its sheets
from games import SHEETS, End, Play
from lab import Arena, Lab, LabError
from player import Robot

RANK = re.compile(r": (\w{3,16}) has (\d+) \[mj_rang\]$")
KEPT = ("Inventory", "equipment", "active_effects", "playerGameType", "foodLevel", "XpLevel", "XpP")


@dataclass
class Report:
    arena: str
    scenario: str
    seconds: float = 0
    wake: float | None = None
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def wrong(self, what: str) -> None:
        self.problems.append(what)


def state(lab: Lab, robot: Robot) -> dict[str, str]:
    """What a player carries out of a game: nothing."""
    found = {key: lab.nbt(robot, key).replace("{}", "") for key in KEPT}
    found["tags"] = " ".join(sorted(t for t in lab.tags(robot) if "_deja" not in t))  # whose turn it was
    found["health"] = lab.nbt(robot, "Health")
    found["place"] = str(lab.score(robot.name, "mj_lieu") or 0)
    for name in pack.attributes():
        found[name] = lab(f"attribute {robot.name} {name} get").rpartition(" is ")[2]
    team = re.search(r"in team|\[", lab(f"execute if entity @a[name={robot.name},team=]"))
    found["team"] = "none" if team is None else "?"
    return found


class Ranks:
    """The ranks that the console said since the last question."""

    def __init__(self, lab: Lab):
        self.lab, self.at = lab, len(lab.lines())

    def read(self) -> dict[str, int]:
        lines = self.lab.lines()
        said: dict[str, int] = {}
        for line in lines[self.at :]:
            if m := RANK.search(line):
                said.setdefault(m[1], int(m[2]))  # the first one counts
        return said


def rounds(lab: Lab) -> dict:
    return lab.call("GET", f"{lab.path}/minigames")[1]


def back(play: Play, seconds: float) -> None:
    lab = play.lab
    alive = [r for r in play.robots if r.alive]
    lab.until(lambda: all(lab.score(r.name, "mj_lieu") == 0 for r in alive), seconds, f"{play.arena.id}: not back")


def verify(play: Play, end: End, ranks: Ranks, before: dict, clean: dict[str, dict], report: Report) -> None:
    """The ranks, the round that MineControl counted, and what the players carry."""
    lab, arena = play.lab, play.arena
    back(play, SHEETS[arena.game].patience)
    time.sleep(0.8)
    said = ranks.read()
    for name, rank in end.ranks.items():
        if said.get(name) != rank:
            report.wrong(f"{end.how}: {name} should be {rank}, the server says {said.get(name)}")
    if end.among and sum(said.get(name) == 1 for name in end.among) != 1:
        report.wrong(f"{end.how}: one winner expected, the server says {said}")
    time.sleep(0.4)
    known, ours = {r["id"] for r in before["rounds"]}, {r.name for r in play.robots}
    new = [r for r in rounds(lab)["rounds"] if r["id"] not in known and ours & {one["name"] for one in r["results"]}]
    if len(new) != int(end.counted):
        report.wrong(f"{end.how}: {len(new)} rounds counted, {int(end.counted)} expected")
    elif new:
        last = new[0]
        winners = {r["name"] for r in last["results"] if r["place"] == 1}
        expected = {name for name, rank in end.ranks.items() if rank in (1, 100)}
        if last["game"] != arena.game or (winners != expected and not end.among):
            report.wrong(f"{end.how}: MineControl counted {last['game']} won by {sorted(winners)}")
    for robot in play.robots:
        if not robot.alive:
            continue
        now = state(lab, robot)
        for key, was in clean.get(robot.name, {}).items():
            if now[key] != was:
                report.wrong(f"after the game, {key} of a player is {now[key][:160]!r}, it was {was[:160]!r}")
        if robot.unread:
            report.notes.append(f"{robot.unread} packets that a robot cannot read")
    lab.until(lambda: arena.phase == 0, 20, f"{arena.id}: does not open again")


def round_(lab: Lab, ident: str, what: str = "win", many: int | None = None, robots: list[Robot] | None = None) -> Report:
    """One game, from the lobby to the lobby."""
    arena, report, start = Arena(lab, ident), Report(ident, what), time.time()
    sheet = SHEETS[arena.game]
    act = sheet.acts().get(what)
    if act is None:
        report.notes.append("nothing of the kind in this game")
        return report
    crew: list[Robot] = []
    try:
        crew = robots or lab.crowd(many or sheet.players)
        clean = {r.name: state(lab, r) for r in crew}
        before, ranks, slept = rounds(lab), Ranks(lab), arena.asleep
        took = arena.enter(crew)
        report.wake = round(took, 2) if slept else None
        arena.begin(crew)
        play = Play(arena, crew)
        end = act(play)
        verify(play, end, ranks, before, clean, report)
    except (LabError, OSError, TypeError, StopIteration, IndexError) as exc:
        report.wrong(f"{type(exc).__name__}: {exc}")
        for robot in crew:
            robot.command("hub")
    if robots is None:
        for robot in crew:
            robot.leave()
    report.seconds = round(time.time() - start, 1)
    return report
