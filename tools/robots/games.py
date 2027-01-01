"""One sheet for each game: how its players really win it, and how it ends when nobody does.

A robot is placed where a player would have walked, then the last act is a real one: it jumps into the pool, breaks the
bed, hits, shoots, writes. The places come from the bundle (``pack.py``), so that a new map needs no new sheet.

A sheet says who should have won: ``checks.py`` compares it with what MineControl counted.
"""

import re
import struct
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import pack
from jeux.dropper import puits
from lab import IN, Arena, LabError
from player import Robot

WON, STILL_IN, NOT_ARRIVED = 1, 100, 101


@dataclass
class End:
    """What the end of a game should be."""

    ranks: dict[str, int] = field(default_factory=dict)  # the only ones that are checked
    counted: bool = True  # a round of the evening
    how: str = ""
    among: list[str] = field(default_factory=list)  # exactly one of them wins, whoever it is
    exits: dict[str, int] = field(default_factory=dict)  # who left and came back: each time is a lost game


@dataclass
class Play:
    """A game that has begun, with its robots."""

    arena: Arena
    robots: list[Robot]

    def __post_init__(self) -> None:
        self.lab = self.arena.lab
        self.team = {r.name: self.lab.score(r.name, "mj_eq") or 0 for r in self.robots}

    def side(self, team: int) -> list[Robot]:
        return [r for r in self.robots if self.team[r.name] == team]

    def wait(self, ready: Callable[[], bool], seconds: float, what: str) -> None:
        self.lab.until(ready, seconds, f"{self.arena.id}: {what}")

    def over(self, seconds: float = 8) -> None:
        self.wait(lambda: self.arena.phase in (3, 0), seconds, "the game does not end")

    def step(self, wanted: int, seconds: float = 25, first: dict[int, int] | None = None) -> bool:
        """Pass what comes before a step of the game. False when the game ended first.

        ``first``: a step whose clock does something on its way, and where to put it to see that.
        """
        end, seen = time.time() + seconds, None
        while (now := self.arena.get("e")) != wanted and self.arena.phase == 2:
            if time.time() > end:
                raise LabError(f"{self.arena.id}: step {wanted} never comes, it stays at {now}")
            self.arena.put("c", (first or {}).get(now, 1) if now != seen else 1)
            seen = now
            time.sleep(0.25)
        return self.arena.phase == 2

    def take(self, robot: Robot, what: str) -> None:
        """Hold a thing: ``goat_horn``, ``*[custom_data~{te:2}]``."""
        for slot in range(9):
            if "passed" in self.lab(f"execute if items entity {robot.name} hotbar.{slot} {what}"):
                robot.hold(slot)
                time.sleep(0.12)
                return
        raise LabError(f"{self.arena.id}: {robot.name} has no {what}")

    def click(self, robot: Robot, what: str = "", length: float = 0.12) -> None:
        if what:
            self.take(robot, what)
        robot.use()
        time.sleep(length)
        robot.release()
        time.sleep(0.15)

    def tagged(self, tag: str) -> list[Robot]:
        """Our robots that wear a tag, asked in one go."""
        said = set(re.findall(r"\w+", self.lab(f"execute as @a[tag={tag}] run scoreboard players get @s mj_lieu")))
        return [r for r in self.robots if r.name in said]

    def together(self, robots: list[Robot], x: float, y: float, z: float) -> None:
        """All of them, from where they are, in the very same tick."""
        for robot in robots:
            self.lab(f"tag {robot.name} add robots_ensemble")
        self.lab(f"execute as @a[tag=robots_ensemble] at @s run tp @s ~{x} ~{y} ~{z}")
        self.lab("tag @a remove robots_ensemble")
        time.sleep(0.1)
        for robot in robots:  # they stand there now
            robot.ground = True
            robot.move()


    def gather(self, robots: list[Robot], x: float, y: float, z: float, seat: bool = False) -> None:
        """All of them at one place, in the very same tick. ``seat``: with what they sit in."""
        for robot in robots:
            self.lab(f"tag {robot.name} add robots_ensemble")
        who = "execute as @a[tag=robots_ensemble] on vehicle run tp @s" if seat else "tp @a[tag=robots_ensemble]"
        self.lab(f"{IN}{who} {self.arena.x + x:.2f} {y:.2f} {z:.2f}")
        self.lab("tag @a remove robots_ensemble")


@dataclass
class Sheet:
    win: Callable[[Play], End]
    players: int = 2
    both: Callable[[Play], End] | None = None  # two sides reach the end in the same tick
    late: Callable[[Play], End] | None = None  # the time is up
    alone: Callable[[Play], End] | None = None  # everyone else leaves: None, the one who stays wins
    more: dict[str, Callable[[Play], End]] = field(default_factory=dict)  # the other ways to win
    patience: float = 14  # from the end to the lobby

    def acts(self) -> dict[str, Callable[[Play], End]]:
        known = {"win": self.win, "both": self.both, "late": self.late, "alone": self.alone, **self.more}
        return {name: act for name, act in known.items() if act}


SHEETS: dict[str, Sheet] = {}


def teams(winner: list[Robot], losers: list[Robot], how: str) -> End:
    return End({r.name: WON for r in winner} | {r.name: NOT_ARRIVED for r in losers}, True, how)


def draw(robots: list[Robot], how: str) -> End:
    return End({r.name: NOT_ARRIVED for r in robots}, False, how)


# ---------------------------------------------------------------------- the duels: points
def _pool(play: Play, team: int) -> tuple[float, float, float]:
    """Where a team scores, in the arena's own coordinates."""
    a = play.arena
    for line in pack.lines(f"partage/{a.game}/-/jeu", pack.given(f"partage/{a.game}/-/jeu", a.id)):
        if f"mj_eq={team}" in line and ("plonge_" in line or "mj_but" in line) and (found := pack.box(line)):
            return found[0] - a.x, found[1], found[2]
    raise LabError(f"{a.id}: no place where team {team} scores")


def _points(goal: int, seconds: int) -> Sheet:
    def score(play: Play, team: int) -> None:
        a, robot = play.arena, play.side(team)[0]
        if a.game == "hikabrain":  # a new round: the doors must be open
            play.wait(lambda: a.get("e") == 2, 12, "the round does not open")
        before = a.get(f"pts_{team}")
        x, y, z = _pool(play, team)
        a.tp(robot, x, y + 1.6, z, air=True)
        for _ in range(12):  # it falls in
            robot.go(robot.where[0], robot.where[1] - 0.25, robot.where[2], False)
            time.sleep(0.05)
        play.wait(lambda: a.get(f"pts_{team}") > before or a.phase == 3, 4, f"team {team} does not score")

    def win(play: Play) -> End:
        a = play.arena
        score(play, 1)
        score(play, 2)
        if (a.get("pts_1"), a.get("pts_2")) != (1, 1):
            raise LabError(f"{a.id}: one point each, and the scores are {a.get('pts_1')} - {a.get('pts_2')}")
        a.put("pts_2", goal - 1)
        if a.phase != 2:
            raise LabError(f"{a.id}: the game ended before the last point")
        score(play, 2)
        play.over()
        return teams(play.side(2), play.side(1), f"{goal} points")

    def both(play: Play) -> End:
        a = play.arena
        if a.game == "hikabrain":
            play.wait(lambda: a.get("e") == 2, 12, "the round does not open")
        for team in (1, 2):
            a.put(f"pts_{team}", goal - 1)
        firsts = [play.side(1)[0], play.side(2)[0]]
        for team, robot in zip((1, 2), firsts, strict=True):
            x, y, z = _pool(play, team)
            a.tp(robot, x, y + 9, z, air=True)
        play.together(firsts, 0, -9, 0)
        play.wait(lambda: a.get("pts_1") == a.get("pts_2") == goal, 4, "a last point is lost")
        time.sleep(1)
        if a.phase != 2:
            raise LabError(f"{a.id}: a tie ended the game")
        score(play, 2)
        play.over()
        return teams(play.side(2), play.side(1), "both score the last point in the same tick, then one more")

    def late(play: Play) -> End:
        a = play.arena
        score(play, 1)
        a.put("sec", seconds - 2)
        play.over()
        return teams(play.side(1), play.side(2), "ahead when the time is up")

    return Sheet(win, both=both, late=late)


SHEETS["hikabrain"] = _points(5, 720)
SHEETS["tours"] = _points(10, 1200)
SHEETS["towers"] = _points(10, 1500)


# ---------------------------------------------------------------------- the last one standing
def _fall(play: Play, robots: list[Robot]) -> None:
    """Under the last floor, all in the same tick."""
    a = play.arena
    low = min(a.sheet["layers"])
    for k, robot in enumerate(robots):
        a.tp(robot, 0.5 + k, low - 1.5, 0.5, air=True)
    play.together(robots, 0, 73.5 - low, 0)  # y = 72: under the last floor of both arenas
    end = time.monotonic() + 6  # a busy server may miss the first step
    while time.monotonic() < end and any(r.mode == "survival" for r in robots) and a.phase == 2:
        for robot in robots:
            if robot.mode == "survival":
                robot.go(robot.where[0], robot.where[1] - 0.3, robot.where[2], False)
        time.sleep(0.1)


def _last_win(play: Play) -> End:
    first, *others = play.robots
    time.sleep(1)
    for k, robot in enumerate(reversed(others)):
        _fall(play, [robot])
        if k < len(others) - 1:
            time.sleep(1)
    play.over()
    ranks = {first.name: WON} | {r.name: k for k, r in enumerate(others, 2)}
    return End(ranks, True, "the last one standing")


def _last_both(play: Play) -> End:
    time.sleep(1)
    _fall(play, play.robots)
    play.over()
    return End({}, True, "all fall in the same tick", among=[r.name for r in play.robots])


SHEETS["spleef"] = SHEETS["tnt_run"] = Sheet(_last_win, players=3, both=_last_both)


# ---------------------------------------------------------------------- the races
def _started(play: Play) -> None:
    play.wait(lambda: (play.arena.get("t") or 0) > 62, 12, "the race does not start")


def _arrived(play: Play, robot: Robot) -> bool:
    return "mj_arrive" in play.lab.tags(robot)


def _step(play: Play, robot: Robot) -> int:
    return play.lab.score(robot.name, "mj_etape") or 0


def _race(run: Callable[[Play, list[Robot], bool], None]) -> Sheet:
    """``run`` takes robots from the start to the finish; the last act only if it is asked."""

    def win(play: Play) -> End:
        _started(play)
        first, second, third = play.robots
        run(play, [first], True)
        run(play, [second], True)
        play.arena.put("f", 2)  # the last minute is over
        play.over()
        return End({first.name: 1, second.name: 2, third.name: NOT_ARRIVED}, True, "two at the finish, one is late")

    def both(play: Play) -> End:
        _started(play)
        run(play, play.robots, False)
        play.over()
        return End({r.name: WON for r in play.robots}, True, "both cross the line in the same tick")

    def late(play: Play) -> End:
        _started(play)
        name = f"partage/{play.arena.game}/-/course"
        lines = pack.lines(name, pack.given(name, play.arena.id)) if pack.has(name) else pack.lines(f"{play.arena.id}/course")
        limit = next(re.search(r"_t mj_n matches (\d+)\.\.", line) for line in lines if "/derniere" in line)
        play.arena.put("t", int(limit[1]) - 2)
        play.wait(lambda: (play.arena.get("f") or 0) > 0, 5, "no last minute")
        play.arena.put("f", 2)
        play.over()
        return End({r.name: NOT_ARRIVED for r in play.robots}, False, "nobody at the finish")

    return Sheet(win, players=3, both=both, late=late)


def _climb(play: Play, robots: list[Robot], really: bool) -> None:
    """Each torii in its order, then the summit."""
    a = play.arena
    name = f"partage/{a.game}/-/joueur"
    lines = pack.lines(name, pack.given(name, a.id))
    gates = [pack.box(line) for line in lines if "etape_" in line and "dx=" in line]
    summit = next(pack.middle(line) for line in lines if "/arrivee" in line)
    for robot in robots:
        for step, (x, y, z) in enumerate(gates, 1):
            a.tp(robot, x - a.x, y + 0.6, z)
            play.wait(lambda r=robot, s=step: _step(play, r) >= s, 3, f"torii {step} is not seen")
    x, y, z = summit[0] - a.x, summit[1], summit[2]
    if really:
        for robot in robots:
            a.tp(robot, x, y, z)
            play.wait(lambda r=robot: _arrived(play, r), 4, "the summit is not seen")
        return
    for robot in robots:
        robot.ground = True
    play.gather(robots, x, y, z)


SHEETS["jump"] = _race(_climb)


def _pools(play: Play) -> list[tuple[float, float, float]]:
    """The water at the bottom of each well, in the order in which one falls into them."""
    a = play.arena
    if (known := getattr(a, "pools", None)) is None:
        import world

        water = world.Map(play.lab, a, 60).find("water", 40, 90)
        known = []
        for x, z in puits.PLACES:  # each well has its own depth
            under = [y for wx, y, wz in water if abs(wx - x) <= 2 and abs(wz - z) <= 2]
            if not under:
                raise LabError(f"{a.id}: no water under {x}, {z}")
            known.append((x + 0.5, max(under) + 1, z + 0.5))
        a.pools = known
    return known


def _dive(play: Play, robots: list[Robot], really: bool) -> None:
    a, pools = play.arena, _pools(play)
    for robot in robots:
        for step, (x, y, z) in enumerate(pools, 1):
            if step == len(pools) and not really:
                continue
            for k in range(24):  # three falls: a busy server may miss the first
                if _step(play, robot) >= step or _arrived(play, robot):
                    break
                if k % 8 == 0:
                    a.tp(robot, x, y + 2, z, air=True)
                robot.go(robot.where[0], robot.where[1] - 0.5, robot.where[2], False)
                time.sleep(0.05)
            play.wait(lambda r=robot, s=step: _step(play, r) >= s or _arrived(play, r), 3, f"pool {step} is not seen")
    if not really:
        x, y, z = pools[-1]
        play.gather(robots, x, y - 0.8, z)


SHEETS["dropper"] = _race(_dive)


def _row(play: Play, robots: list[Robot], really: bool) -> None:
    """Three laps: the boat goes from gate to gate, its captain on board."""
    a, lab = play.arena, play.lab
    gates = [pack.box(line) for line in pack.lines(f"{a.id}/joueur") if "/passe" in line]
    steps = 3 * len(gates)
    for robot in robots:
        for step in range(steps if really else steps - 1):
            x, y, z = gates[step % len(gates)]
            for _ in range(6):
                lab(f"{IN}execute as {robot.name} on vehicle run tp @s {x:.1f} {y + 0.2:.1f} {z:.1f}")
                if robot.wait(lambda r=robot, s=step: _step(play, r) > s or (s == steps - 1 and _arrived(play, r)), 0.5):
                    break
            else:
                raise LabError(f"{a.id}: gate {step % len(gates)} of lap {step // len(gates) + 1} is not seen")
    if not really:
        x, y, z = gates[(steps - 1) % len(gates)]
        play.gather(robots, x - a.x, y + 0.2, z, seat=True)


SHEETS["bateaux"] = _race(_row)


def _soar(play: Play, robots: list[Robot], really: bool) -> None:
    """From ring to ring, wings open."""
    a, lab = play.arena, play.lab
    rings, k = [], 0
    while pack.has(f"{a.id}/vers_{k}"):
        rings.append(pack.middle(pack.lines(f"{a.id}/vers_{k}")[0]))
        k += 1
    steps = 2 * len(rings) if any(f"mj_etape matches {2 * len(rings)}" in line for _, line in pack.reached(f"{a.id}/passe_0")) else len(rings)
    for robot in robots:
        x, y, z = rings[0]
        a.tp(robot, x - a.x, y + 14, z, air=True)
        robot.go(robot.where[0], robot.where[1] - 0.6, robot.where[2], False)
        time.sleep(0.1)
        robot.glide()
        time.sleep(0.15)
        for step in range(steps if really else steps - 1):
            x, y, z = rings[step % len(rings)]
            for _ in range(8):
                before = robot.teleports  # a step sent before the teleport has come is refused, and wings stay shut
                lab(f"{IN}tp {robot.name} {x:.2f} {y:.2f} {z:.2f}")
                robot.wait(lambda r=robot, b=before: r.teleports > b, 1)
                robot.go(robot.where[0], robot.where[1] - 0.1, robot.where[2], False)
                robot.glide()
                if robot.wait(lambda r=robot, s=step: _step(play, r) > s or _arrived(play, r), 0.4):
                    break
            else:
                raise LabError(f"{a.id}: ring {step % len(rings)} of lap {step // len(rings) + 1} is not seen")
    if not really:
        x, y, z = rings[(steps - 1) % len(rings)]
        for _ in range(20):  # wings close while one waits for the others, and a ring only counts for who flies
            down = [r for r in robots if not lab.nbt(r, "FallFlying").startswith("1")]
            if not down:
                break
            for robot in down:
                robot.go(robot.where[0], robot.where[1] - 0.1, robot.where[2], False)
                robot.glide()
            time.sleep(0.1)
        play.gather(robots, x - a.x, y, z)


SHEETS["elytres"] = _race(_soar)


# ---------------------------------------------------------------------- the duels: beds, banner, paint
def _spot(name: str, what: str) -> tuple[int, int, int]:
    """Where a function puts a block."""
    line = next(line for line in pack.lines(name) if what in line)
    x, y, z = re.search(r"setblock (-?\d+) (-?\d+) (-?\d+)", line).groups()
    return int(x), int(y), int(z)


def _kill(play: Play, killer: Robot, victim: Robot, x: float, y: float, z: float) -> None:
    """Face to face, with real blows."""
    a, lab = play.arena, play.lab
    a.tp(victim, x, y, z)
    a.tp(killer, x - 2, y, z, -90, 0)
    killer.hold(0)  # every fighting game gives its weapon there
    before = lab.score(killer.name, "mj_pv_tues") or 0
    play.wait(lambda: killer.sees(victim) is not None, 4, "the robots do not see each other")
    lab(f"effect clear {victim.name} minecraft:resistance")
    for _ in range(40):
        if (lab.score(killer.name, "mj_pv_tues") or 0) > before or a.phase == 3:
            return
        number = killer.sees(victim)
        if number is not None:
            killer.hit(number)
        time.sleep(0.3)
    raise LabError(f"{a.id}: nobody dies of forty blows")


def _break_bed(play: Play, robot: Robot, team: int) -> None:
    """With the hands for BedWars, with a real explosion for Rush."""
    a, lab = play.arena, play.lab
    x, y, z = _spot(f"{a.id}/lit_{team}", "part=head")
    if a.game == "rush":
        whose = ",".join(str(part) for part in struct.unpack(">4i", robot.uuid.bytes))
        lab(f"{IN}summon tnt {x + 0.5} {y + 1} {z + 0.5} {{fuse:10,owner:[I;{whose}]}}")
        play.wait(lambda: a.get(f"lit_{team}") == 0, 9, f"the bed of team {team} does not blow up")
        return
    lab(f"{IN}fill {x - 1} {y} {z - 1} {x + 1} {y + 1} {z + 1} air replace #minecraft:wool")
    a.tp(robot, x - a.x - 1, y, z + 0.5)
    robot.hold(0)  # the sword: bare hands break nothing in an arena
    robot.aim(x + 0.5, y + 0.3, z + 0.5)
    for _ in range(6):
        robot.dig(x, y, z, 0.8)
        if robot.wait(lambda: a.get(f"lit_{team}") == 0, 1):
            return
    raise LabError(f"{a.id}: the bed of team {team} does not break")


def _beds(end: int) -> Sheet:
    def there(play: Play) -> None:
        play.wait(lambda: a_beds(play) >= 2, 8, "the beds are not there")
        time.sleep(1)

    def a_beds(play: Play) -> int:
        return sum(play.arena.get(f"lit_{k}") == 1 for k in (1, 2))

    def win(play: Play) -> End:
        there(play)
        killer, victim = play.side(1)[0], play.side(2)[0]
        _kill(play, killer, victim, 0.5, 101, 0.5)  # it comes back: its bed is there
        play.wait(lambda: "mj_pv_mort" not in play.lab.tags(victim), 12, "a player with a bed does not come back")
        if play.arena.phase != 2:
            raise LabError(f"{play.arena.id}: the game ended while everyone had a bed")
        _break_bed(play, killer, 2)
        time.sleep(3.2)
        _kill(play, killer, victim, 0.5, 101, 0.5)
        play.over()
        return teams([killer], [victim], "the last team alive")

    def both(play: Play) -> End:
        there(play)
        one, two = play.side(1)[0], play.side(2)[0]
        _break_bed(play, one, 2)
        _break_bed(play, two, 1)
        for robot in (one, two):
            play.lab(f"tag {robot.name} add robots_ensemble")
        play.lab(f"{IN}tp @a[tag=robots_ensemble] {play.arena.x} 10 0")
        play.lab("tag @a remove robots_ensemble")
        play.over()
        return draw(play.robots, "the last two die in the same tick")

    def late(play: Play) -> End:
        there(play)
        killer, victim = play.side(2)[0], play.side(1)[0]
        _kill(play, killer, victim, 0.5, 101, 0.5)
        play.arena.put("sec", end - 2)
        play.over()
        return teams([killer], [victim], "more kills when the time is up")

    return Sheet(win, both=both, late=late)


SHEETS["bedwars"] = _beds(1380)
SHEETS["rush"] = _beds(1800)


def _banner() -> Sheet:
    def capture(play: Play, team: int) -> None:
        a, robot, foe = play.arena, play.side(team)[0], 3 - team
        values = pack.given(f"partage/banniere/-/veille_{foe}", a.id)
        lines = pack.lines(f"partage/banniere/-/veille_{foe}", values)
        theirs = pack.middle(next(line for line in lines if "prend_" in line and "positioned" in line))
        home = pack.middle(next(line for line in lines if "rapporte_" in line))
        before = a.get(f"pts_{team}")
        play.wait(lambda: a.get(f"ban_{foe}") == 0, 8, "the banner is not there")
        a.tp(robot, theirs[0] - a.x, theirs[1], theirs[2])
        play.wait(lambda: a.get(f"ban_{foe}") == 1, 4, "the banner is not taken")
        a.tp(robot, home[0] - a.x, home[1], home[2])
        play.wait(lambda: a.get(f"pts_{team}") > before or a.phase == 3, 4, "the banner brought home does not count")

    def win(play: Play) -> End:
        capture(play, 1)
        capture(play, 2)
        play.arena.put("pts_1", 2)
        capture(play, 1)
        play.over()
        return teams(play.side(1), play.side(2), "3 banners")

    def late(play: Play) -> End:
        capture(play, 2)
        play.arena.put("sec", 718)
        play.over()
        return teams(play.side(2), play.side(1), "ahead when the time is up")

    return Sheet(win, late=late)


SHEETS["banniere"] = _banner()


def _paint() -> Sheet:
    def splash(play: Play, robot: Robot, shots: int = 6) -> None:
        a = play.arena
        a.tp(robot, 0.5, 103, 0.5)
        robot.hold(0)
        for k in range(shots):
            robot.where[3:] = [k * 60.0, 55.0]
            robot.move()
            robot.use()
            time.sleep(0.25)
        time.sleep(0.6)

    def win(play: Play) -> End:
        a = play.arena
        play.wait(lambda: a.get("e") == 1, 12, "the battle does not start")
        one, two = play.side(1)[0], play.side(2)[0]
        splash(play, two, 8)
        if not a.get("pts_2"):
            raise LabError(f"{a.id}: eight balls of paint and nothing is painted")
        a.put("sec", 178)
        play.over()
        ahead = 1 if a.get("pts_1") > a.get("pts_2") else 2
        return teams([one, two][ahead - 1 : ahead], [one, two][2 - ahead : 3 - ahead], "the most paint")

    def both(play: Play) -> End:
        a = play.arena
        play.wait(lambda: a.get("e") == 1, 12, "the battle does not start")
        a.put("sec", 178)
        play.over()
        return draw(play.robots, "as much paint on both sides")

    return Sheet(win, both=both)


SHEETS["peinture"] = _paint()


# ---------------------------------------------------------------------- Gun Game
def _gun() -> Sheet:
    def last_weapon(play: Play, robot: Robot) -> None:
        play.lab.put(robot.name, "mj_gg_arme", 10)
        play.lab(f"execute as {robot.name} at @s run function minijeux:gun_game/arme")
        robot.hold(0)

    def ready(play: Play) -> None:
        play.wait(lambda: play.arena.get("e") == 1, 12, "the game does not start")
        time.sleep(3.2)

    def win(play: Play) -> End:
        ready(play)
        first, second, third = play.robots
        first.hold(0)
        last_weapon(play, second)
        _kill(play, second, third, 0.5, 101, -16.5)
        play.over()
        return End({second.name: WON}, True, "a kill with the last weapon")

    def late(play: Play) -> End:
        ready(play)
        play.lab.put(play.robots[1].name, "mj_gg_arme", 4)
        name = "gun_game/horloge"
        limit = max(int(n) for line in pack.lines(name) for n in re.findall(r"set #m mj_n (\d+)", line))
        play.arena.put("sec", limit - 2)
        play.over()
        return End({play.robots[1].name: WON}, True, "the best weapon when the time is up")

    def both(play: Play) -> End:
        ready(play)
        name = "gun_game/horloge"
        limit = max(int(n) for line in pack.lines(name) for n in re.findall(r"set #m mj_n (\d+)", line))
        play.arena.put("sec", limit - 2)
        play.over()
        return End({r.name: WON for r in play.robots}, True, "the same weapon and the same kills")

    return Sheet(win, players=3, late=late, both=both)


SHEETS["gun_game"] = _gun()
