"""The sheets of the games where people jump one after the other, dance, hide, lie, build and draw."""

import math
import re
import time
from collections.abc import Callable

import pack
from games import SHEETS, WON, End, Play, Sheet, teams
from jeux.block_party import motifs
from jeux.de_a_coudre import bassin
from lab import LabError
from player import Robot


# ---------------------------------------------------------------------- dé à coudre
def _dive(play: Play, robot: Robot, cell: tuple[int, int] | None) -> None:
    """From the tip of the board, in free fall, to a cell of the pool or beside it."""
    a, start = play.arena, (0.5, bassin.TOP + 1.0, bassin.TIP + 1.2)
    if not robot.wait(lambda: abs(robot.where[1] - start[1]) < 1.5 and robot.where[0] > a.x - 5, 3):
        raise LabError(f"{a.id}: the player is not on the board")
    floor = 82.6 if cell else 85.0
    goal = (cell[0] + 0.5, cell[1] + 0.5) if cell else (9.5, bassin.TIP + 1.2)
    y, speed, heights = start[1], 0.0, []
    while y > floor:
        speed = (speed - 0.08) * 0.98
        y = max(y + speed, floor)
        heights.append(y)
    for k, height in enumerate(heights, 1):
        part = k / len(heights)
        x, z = (start[0] + (goal[0] - start[0]) * part, start[2] + (goal[1] - start[2]) * part)
        robot.go(a.x + x, height, z, not cell and k == len(heights))
        time.sleep(0.05)


def _pool_game() -> Sheet:
    def jumper(play: Play) -> Robot:
        found: list[Robot] = []

        def ready() -> bool:
            found[:] = play.tagged("mj_dc_saute") if play.arena.get("e") == 1 else []
            return bool(found)

        play.wait(ready, 12, "nobody is called to the board")
        return found[0]

    def win(play: Play) -> End:
        a = play.arena
        cells = [c for c in bassin.cells(3) if c[1] > -1]
        seen: list[Robot] = []
        for k in range(4):  # two good turns each
            robot, water = jumper(play), a.get("libre")
            if robot is (seen or [None])[-1]:
                raise LabError(f"{a.id}: the same player jumps twice")
            seen.append(robot)
            _dive(play, robot, cells[k * 3])
            play.wait(lambda w=water: a.get("libre") == w - 1, 3, "a good jump does not fill its cell")
        loser = jumper(play)
        for _ in range(play.lab.score(loser.name, "mj_dc_vies") or 1):
            while jumper(play) is not loser:
                _dive(play, jumper(play), cells[1])
            _dive(play, loser, None)
        play.over()
        return teams([r for r in play.robots if r is not loser], [], "the last who still has a life")

    def late(play: Play) -> End:
        """Nobody jumps: the turns pass by themselves."""
        play.arena.put("c", 1)
        jumper(play)
        end = time.time() + 40
        while play.arena.phase == 2 and time.time() < end:
            play.arena.put("c", 1)
            time.sleep(0.4)
        play.over(1)
        return End({}, True, "nobody jumps", [r.name for r in play.robots])

    return Sheet(win, late=late)


SHEETS["de_a_coudre"] = _pool_game()


# ---------------------------------------------------------------------- Block Party
FLOORS = [floor[2] for floor in motifs.floors()]


def _dance(play: Play, safe: list[Robot], lost: list[Robot]) -> None:
    """One round: some stand on the right colour, the others do not."""
    a = play.arena
    play.wait(lambda: a.get("e") == 1, 12, "no music")
    a.put("c", 2)
    play.wait(lambda: a.get("e") == 2, 8, "no colour is called")
    floor, colour = FLOORS[(a.get("motif") or 1) - 1], (a.get("coul") or 1) - 1
    avoid = a.get("ruse") == 2
    good = [c for c, k in floor.items() if (k == colour) != avoid]
    bad = [c for c, k in floor.items() if (k == colour) == avoid]
    for robots, cells in ((safe, good), (lost, bad)):
        for k, robot in enumerate(robots):
            x, z = cells[(k * 7) % len(cells)]
            a.tp(robot, x - motifs.SIDE // 2 + 0.5, 101, z - motifs.SIDE // 2 + 0.5)
    a.put("c", 2)
    play.wait(lambda: a.get("e") != 2, 5, "the floor does not open")
    for robot in lost:
        for _ in range(14):
            robot.go(robot.where[0], robot.where[1] - 0.9, robot.where[2], False)
            time.sleep(0.05)
    a.put("c", 6)


def _party() -> Sheet:
    def win(play: Play) -> End:
        one, two = play.robots
        _dance(play, play.robots, [])
        play.wait(lambda: play.arena.get("e") == 1 and play.arena.get("manche") == 2, 6, "no second round")
        _dance(play, [one], [two])
        play.over()
        return End({one.name: WON}, True, "the last who dances")

    def both(play: Play) -> End:
        for k in range(3):
            _dance(play, [], play.robots)
            if k < 2:
                play.wait(lambda: play.arena.get("e") == 1, 6, "the last ones do not play again")
        play.over()
        return End({r.name: WON for r in play.robots}, True, "they fall together three times")

    return Sheet(win, both=both)


SHEETS["block_party"] = _party()


# ---------------------------------------------------------------------- Murder
def _murder() -> Sheet:
    def roles(play: Play) -> tuple[Robot, Robot, list[Robot]]:
        a = play.arena
        a.put("t", 196)
        play.wait(lambda: (a.get("t") or 0) > 202, 5, "the clock does not run")
        killer, shooter = play.tagged("mj_mu_tueur"), play.tagged("mj_mu_detective")
        if len(killer) != 1 or len(shooter) != 1:
            raise LabError(f"{a.id}: {len(killer)} killers and {len(shooter)} detectives")
        rest = [r for r in play.robots if r not in (killer[0], shooter[0])]
        return killer[0], shooter[0], rest

    def face(play: Play, one: Robot, other: Robot, far: float) -> None:
        play.arena.tp(other, 0.5, 86, 8.5)
        play.arena.tp(one, 0.5 - far, 86, 8.5, -90, 5)
        time.sleep(0.15)

    def alive(play: Play, robot: Robot) -> bool:
        return "mj_mu_vivant" in play.lab.tags(robot)

    def stab(play: Play, killer: Robot, other: Robot) -> None:
        face(play, killer, other, 2.4)
        killer.hold(1)
        for _ in range(5):
            time.sleep(0.4)
            killer.stab()
            if killer.wait(lambda: not alive(play, other) or play.arena.phase == 3, 1):
                return
        raise LabError(f"{play.arena.id}: the blade kills nobody")

    def shoot(play: Play, shooter: Robot, other: Robot) -> None:
        face(play, shooter, other, 4)
        play.take(shooter, "goat_horn")
        for _ in range(4):
            shooter.use()
            time.sleep(0.3)
            shooter.release()
            if shooter.wait(lambda: not alive(play, other) or play.arena.phase == 3, 2):
                return
            time.sleep(1.5)
        raise LabError(f"{play.arena.id}: the arrow kills nobody")

    def win(play: Play) -> End:
        killer, shooter, rest = roles(play)
        for victim in [*rest, shooter]:
            if play.arena.phase != 2:
                raise LabError(f"{play.arena.id}: the game ended too early")
            stab(play, killer, victim)
        play.over()
        return End({killer.name: WON}, True, "nobody is left but the killer")

    def unmasked(play: Play) -> End:
        killer, shooter, rest = roles(play)
        shoot(play, shooter, killer)
        play.over()
        return End({r.name: WON for r in [shooter, *rest]}, True, "the detective finds the killer")

    def fault(play: Play) -> End:
        """The detective shoots someone who did nothing, and pays for it."""
        killer, shooter, rest = roles(play)
        shoot(play, shooter, rest[0])
        play.wait(lambda: not alive(play, shooter), 2, "the fault costs nothing")
        play.arena.put("t", 6198)
        play.over()
        return End({rest[1].name: WON}, True, "one innocent left when the time is up")

    def late(play: Play) -> End:
        killer, shooter, rest = roles(play)
        play.arena.put("t", 6198)
        play.over()
        return End({r.name: WON for r in [shooter, *rest]}, True, "the time is up")

    def both(play: Play) -> End:
        """The last innocent and the killer die in the same tick: two blades in the air."""
        killer, shooter, rest = roles(play)
        for victim in rest:
            stab(play, killer, victim)
        play.lab("execute as @a[tag=mj_mu_vivant] at @s run function minijeux:murder/mort")
        play.over()
        return End({}, False, "the killer and the last innocent fall together")

    def left(play: Play) -> End:
        killer, shooter, rest = roles(play)
        killer.leave()
        play.over()
        return End({r.name: WON for r in [shooter, *rest]}, True, "the killer leaves the server")

    return Sheet(win, players=4, late=late, both=both, more={"unmasked": unmasked, "fault": fault, "left": left})


SHEETS["murder"] = _murder()


# ---------------------------------------------------------------------- hide and seek
def _hide() -> Sheet:
    def mark(play: Play, role: str) -> str:
        """A second map has its own tags."""
        text = "\n".join(pack.lines(f"{play.arena.id}/tirage"))
        return re.search(r"mj_hs\d*_", text)[0] + role

    def ready(play: Play) -> tuple[Robot, list[Robot]]:
        a = play.arena
        play.wait(lambda: bool(play.tagged(mark(play, "cherche"))), 6, "nobody seeks")
        a.put("t", 598)
        play.wait(lambda: (a.get("t") or 0) > 602, 4, "the doors stay closed")
        time.sleep(0.4)
        seeker = play.tagged(mark(play, "cherche"))[0]
        return seeker, [r for r in play.robots if r is not seeker]

    def find(play: Play, seeker: Robot, hider: Robot) -> None:
        a = play.arena
        x, y, z = hider.where[0] - a.x, hider.where[1], hider.where[2]
        for turn in range(8):
            dx, dz = 2.5 * math.cos(turn * math.pi / 4), 2.5 * math.sin(turn * math.pi / 4)
            a.tp(seeker, x + dx, y, z + dz)
            seeker.aim(hider.where[0], y + 0.9, z)
            play.click(seeker, "goat_horn")
            if seeker.wait(lambda: hider in play.tagged(mark(play, "cherche")) or a.phase == 3, 1.2):
                return
        raise LabError(f"{a.id}: the seeker finds nobody")

    def win(play: Play) -> End:
        seeker, hiders = ready(play)
        for hider in hiders:
            find(play, seeker, hider)
        play.over()
        return End({seeker.name: WON}, True, "everyone is found")

    def late(play: Play) -> End:
        seeker, hiders = ready(play)
        play.arena.put("t", 6597)
        play.over()
        return End({r.name: WON for r in hiders}, True, "nobody is found in time")

    return Sheet(win, players=3, late=late)


SHEETS["hide_seek"] = _hide()


# ---------------------------------------------------------------------- werewolves
HEADS = [row * 9 + column for row in (1, 2, 3) for column in range(1, 8)]


def _wolves() -> Sheet:
    def number(play: Play, robot: Robot) -> int:
        return play.lab.score(robot.name, "mj_lg_id") or 0

    def choose(play: Play, robot: Robot, other: Robot) -> None:
        if not robot.wait(lambda: robot.window is not None, 4):
            raise LabError(f"{play.arena.id}: no window to choose in at step {play.arena.get('e')}")
        time.sleep(0.2)
        robot.click(HEADS[number(play, other) - 1])
        aimed = number(play, other)
        play.wait(lambda: play.lab.score(robot.name, "mj_lg_vise") == aimed, 3, "the choice is lost")

    def village(play: Play) -> End:
        wolf = play.tagged("mj_lg_loup")
        if len(wolf) != 1:
            raise LabError(f"{play.arena.id}: {len(wolf)} wolves for {len(play.robots)} players")
        play.step(8, first={5: 101})
        for robot in play.tagged("mj_lg_vivant"):
            if robot is not wolf[0]:
                robot.where[3:] = [0, -85]  # looking at someone would be a vote
                robot.move()
                play.click(robot, "goat_horn")
                choose(play, robot, wolf[0])
        play.arena.put("c", 1)
        play.over(12)
        return End({r.name: WON for r in play.robots if r is not wolf[0]}, True, "the village votes the wolf out")

    def wolves(play: Play) -> End:
        wolf = play.tagged("mj_lg_loup")[0]
        for _ in range(6):
            play.step(3, first={5: 101})
            if play.arena.phase != 2:
                break
            prey = next(r for r in play.tagged("mj_lg_vivant") if r is not wolf)
            choose(play, wolf, prey)
            play.step(7, first={5: 101})
            if play.arena.phase == 2 and prey in play.tagged("mj_lg_vivant"):
                raise LabError(f"{play.arena.id}: the prey of the wolf is still alive")
        play.over(12)
        return End({wolf.name: WON}, True, "the wolf ate the village")

    def nobody(play: Play) -> End:
        """Everyone dies in the same night: the poison, the wolf and the grief."""
        play.step(7)
        play.lab("tag @a[tag=mj_lg_vivant] add mj_lg_meurt")
        play.lab("function minijeux:loup_garou/tombent")
        play.lab("function minijeux:loup_garou/suite")
        play.over()
        return End({}, False, "nobody survives")

    return Sheet(village, players=6, both=nobody, more={"wolves": wolves})


SHEETS["loup_garou"] = _wolves()


# ---------------------------------------------------------------------- Build Battle
def _build() -> Sheet:
    def votes(play: Play, note: Callable[[Robot, Robot], int]) -> None:
        """``note``: what a player gives to the author of a plot."""
        play.step(2)
        play.step(4)
        for turn in range(len(play.robots)):
            author = play.tagged("mj_bb_auteur")[0]
            for robot in play.robots:
                if robot is not author:
                    robot.hold(note(robot, author) - 1)
                    time.sleep(0.1)
                    play.click(robot)
            tour = play.arena.get("tour")
            play.wait(lambda t=tour: play.arena.get("tour") != t or play.arena.phase == 3, 9, f"vote {turn} does not end")
            if play.arena.phase == 2:
                play.wait(lambda: play.arena.get("e") == 4, 6, "no next plot")

    def win(play: Play) -> End:
        best = play.robots[1]
        votes(play, lambda robot, author: 5 if author is best else 2)
        play.over()
        return End({best.name: WON}, True, "the best notes")

    def both(play: Play) -> End:
        votes(play, lambda robot, author: 3)
        play.over()
        return End({r.name: WON for r in play.robots}, True, "the same notes for all")

    return Sheet(win, players=3, both=both)


SHEETS["build_battle"] = _build()


# ---------------------------------------------------------------------- Pictionary
def _drawing() -> Sheet:
    def word(play: Play) -> str:
        return re.sub(r".*contents: ", "", play.lab("data get storage minijeux:pictionary mot.n")).strip('"')

    def turns(play: Play, guesser: Robot | None) -> None:
        for _ in range(12):
            if not play.step(1):
                return
            drawer = play.tagged("mj_pi_dessine")[0]
            drawer.hold(4)
            time.sleep(0.1)
            play.click(drawer)
            play.wait(lambda: play.arena.get("e") == 2, 4, "the word that is chosen does not begin the turn")
            if guesser and guesser is not drawer:
                guesser.command("d rien du tout")
                time.sleep(0.2)
                points = play.lab.score(guesser.name, "mj_pi_pts") or 0
                guesser.command(f"d {word(play)}")
                play.wait(lambda p=points: (play.lab.score(guesser.name, "mj_pi_pts") or 0) > p, 3, "the right word is refused")
        raise LabError(f"{play.arena.id}: the turns never end")

    def win(play: Play) -> End:
        turns(play, play.robots[0])
        play.over()
        return End({play.robots[0].name: WON}, True, "the one who finds the words")

    def nothing(play: Play) -> End:
        turns(play, None)
        play.over()
        return End({}, False, "nobody finds anything: nobody wins")

    return Sheet(win, players=3, more={"nothing": nothing})


SHEETS["pictionary"] = _drawing()


# ---------------------------------------------------------------------- the telephone
def _telephone() -> Sheet:
    def stories(play: Play) -> None:
        for _ in range(12):
            step = play.arena.get("e")
            if step == 3 or play.arena.phase != 2:
                return
            past = play.arena.get("pas")
            for robot in play.robots:
                if step == 1:
                    robot.command(f"d une phrase de {robot.name}")
            time.sleep(0.4)
            play.arena.put("c", 1)
            play.wait(lambda p=past: play.arena.get("pas") != p or play.arena.get("e") == 3, 10, "the next step does not come")
        raise LabError(f"{play.arena.id}: the theatre never opens")

    def show(play: Play, loved: Robot | None) -> None:
        end = time.time() + 45
        while play.arena.phase == 2 and time.time() < end:
            if play.arena.get("e") == 3 and (play.arena.get("k") or 0) >= 1 and loved in play.tagged("mj_te_auteur"):
                for robot in play.robots:
                    if robot is not loved:
                        play.click(robot, "*[custom_data~{te:2}]")
            play.arena.put("c", 1)
            time.sleep(0.3)

    def win(play: Play) -> End:
        stories(play)
        show(play, play.robots[2])
        play.over()
        return End({play.robots[2].name: WON}, True, "the most hearts")

    def nothing(play: Play) -> End:
        stories(play)
        show(play, None)
        play.over()
        return End({}, False, "no heart: nobody wins")

    return Sheet(win, players=3, more={"nothing": nothing})


SHEETS["telephone"] = _telephone()
