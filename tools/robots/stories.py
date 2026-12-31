"""The sheets of the impostor, Hanako and Kamikakushi."""

import math
import time
from collections.abc import Callable

from games import NOT_ARRIVED, SHEETS, WON, End, Play, Sheet
from lab import IN, LabError
from player import Robot


# ---------------------------------------------------------------------- the impostor
def _impostor() -> Sheet:
    def roles(play: Play) -> tuple[Robot, list[Robot]]:
        play.wait(lambda: play.arena.get("e") == 1, 8, "the roles are not given")
        time.sleep(0.5)
        hidden = play.tagged("mj_im_imposteur")
        if len(hidden) != 1:
            raise LabError(f"{play.arena.id}: {len(hidden)} impostors for {len(play.robots)} players")
        return hidden[0], [r for r in play.robots if r is not hidden[0]]

    def stab(play: Play, killer: Robot, other: Robot) -> None:
        a = play.arena
        x, y, z = other.where[0] - a.x, other.where[1], other.where[2]
        killer.hold(0)
        for turn in range(8):
            a.tp(killer, x + 1.8 * math.cos(turn * math.pi / 4), y, z + 1.8 * math.sin(turn * math.pi / 4))
            killer.aim(other.where[0], y + 1.2, z)
            play.lab.put(killer.name, "mj_im_cd", 0)
            time.sleep(0.1)
            killer.stab()
            if killer.wait(lambda: other not in play.tagged("mj_im_vivant") or a.phase == 3, 0.6):
                return
        raise LabError(f"{a.id}: the blade kills nobody")

    def kills(play: Play) -> End:
        killer, crew = roles(play)
        for victim in crew[:2]:
            stab(play, killer, victim)
        play.over()
        return End({killer.name: WON}, True, "as many impostors as sailors")

    def vote(play: Play) -> End:
        killer, crew = roles(play)
        play.lab(f"{IN}function minijeux:imposteur/reunion")
        play.step(3)
        number = play.lab.score(killer.name, "mj_im_id")
        for robot in crew:
            robot.command(f"trigger mj_im_choix set {number}")
            time.sleep(0.2)
        time.sleep(0.5)
        play.arena.put("c", 1)
        play.over(20)
        return End({r.name: WON for r in crew}, True, "the vote throws the impostor out")

    def tie(play: Play) -> End:
        """Two against two: nobody leaves, and the game goes on until the clock."""
        killer, crew = roles(play)
        play.lab(f"{IN}function minijeux:imposteur/reunion")
        play.step(3)
        ids = [play.lab.score(r.name, "mj_im_id") for r in (killer, crew[0])]
        for robot, aim in zip([*crew[1:], crew[0], killer], [ids[0], ids[1], ids[0], ids[1]], strict=True):
            robot.command(f"trigger mj_im_choix set {aim}")
            time.sleep(0.2)
        play.step(1)
        if len(play.tagged("mj_im_vivant")) != 4:
            raise LabError(f"{play.arena.id}: as many votes, and someone is thrown out")
        play.arena.put("jeu", 17998)
        play.over()
        return End({killer.name: WON}, True, "the time is up")

    def tasks(play: Play) -> End:
        killer, crew = roles(play)
        play.arena.put("faits", play.arena.get("total") or 0)
        play.over()
        return End({r.name: WON for r in crew}, True, "every task is done")

    def crisis(play: Play) -> End:
        killer, crew = roles(play)
        play.arena.put("sab", 0)
        killer.command("trigger mj_im_choix set 203")
        time.sleep(0.5)
        play.arena.put("crise", 2)
        play.over()
        return End({killer.name: WON}, True, "nobody saves the ship")

    def left(play: Play) -> End:
        killer, crew = roles(play)
        killer.leave()
        play.over()
        return End({r.name: WON for r in crew}, True, "the impostor leaves the server")

    more: dict[str, Callable[[Play], End]] = {"kills": kills, "tasks": tasks, "crisis": crisis, "left": left}
    return Sheet(vote, players=4, late=tie, more=more, patience=16)


SHEETS["imposteur"] = _impostor()


# ---------------------------------------------------------------------- Hanako
def _hanako() -> Sheet:
    def hunt(play: Play) -> None:
        """Every charm is found: the door opens."""
        a = play.arena
        play.wait(lambda: (a.get("t") or 0) > 25, 8, "the clock does not run")
        a.put("hc", 99999)  # she stays away
        finder = play.robots[0]
        a.tp(finder, 0.5, 86, 1.5)
        time.sleep(0.4)
        play.lab(f"{IN}tp @e[tag=mj_hn_ofuda] {a.x + 0.5} 86.5 1.5")
        play.wait(lambda: a.get("e") == 2, 15, "all the charms are found and nothing opens")
        a.put("fuite", 5)
        play.wait(lambda: a.get("e") == 3, 5, "the door stays closed")

    def all_out(play: Play) -> End:
        hunt(play)
        for robot in play.robots:
            play.arena.tp(robot, 0.5, 86, 31)
        play.over()
        return End({r.name: WON for r in play.robots}, True, "both get out")

    def one_out(play: Play) -> End:
        hunt(play)
        out, lost = play.robots
        play.arena.tp(out, 0.5, 86, 31)
        play.wait(lambda: "mj_hn_sorti" in play.lab.tags(out), 4, "the way out does not count")
        play.arena.put("fuite", 3)
        play.over()
        return End({out.name: WON, lost.name: 2}, True, "one gets out, the other stays")

    def late(play: Play) -> End:
        a = play.arena
        play.wait(lambda: (a.get("t") or 0) > 25, 8, "the clock does not run")
        a.put("hc", 99999)
        a.put("t", 17997)
        play.over()
        return End({r.name: NOT_ARRIVED for r in play.robots}, False, "the night ends: everyone is lost")

    def comes_back(play: Play) -> End:
        """Leaving the school is no way out of the cell, nor a third chance."""
        a, lab = play.arena, play.lab
        play.wait(lambda: (a.get("t") or 0) > 25, 8, "the clock does not run")
        a.put("hc", 99999)
        friend, caught = play.robots

        def catch(tag: str) -> None:
            lab(f"{IN}execute as {caught.name} at @s run function minijeux:hanako/attrape")
            play.wait(lambda: tag in lab.tags(caught) or (tag == "" and "mj_hn_vivant" not in lab.tags(caught)), 8, "she catches nobody")

        def back() -> set[str]:
            caught.command("hub")
            play.wait(lambda: not a.here(caught) and "mj_hub" in lab.tags(caught), 8, "one cannot leave")
            time.sleep(1.2)
            a.put("t", 200)  # still the first minute
            a.enter([caught])
            play.wait(lambda: {"mj_hn_vivant", "mj_hn_regarde"} & set(lab.tags(caught)), 5, "who comes back is forgotten")
            return set(lab.tags(caught))

        many = a.get("joue")
        if "mj_hn_vivant" not in back():
            raise LabError(f"{a.id}: a player who was never caught cannot come back")
        if a.get("joue") != many:
            raise LabError(f"{a.id}: who comes back is counted twice ({many}, then {a.get('joue')})")
        catch("mj_hn_prise")
        if "mj_hn_prise" not in back():
            raise LabError(f"{a.id}: one leaves the cell by leaving the game")
        lab(f"{IN}function minijeux:hanako/libere")
        play.wait(lambda: "mj_hn_prise" not in lab.tags(caught), 4, "the cell does not open")
        if "mj_hn_deja" not in back():
            raise LabError(f"{a.id}: the first capture is forgotten")
        catch("")
        if "mj_hn_vivant" in back():
            raise LabError(f"{a.id}: who is lost plays again")
        hunt(play)
        a.tp(friend, 0.5, 86, 31)
        play.over()
        return End({friend.name: WON}, True, "the friend gets out", exits={caught.name: 3})

    return Sheet(all_out, late=late, more={"one": one_out, "back": comes_back}, patience=16)


SHEETS["hanako"] = _hanako()


# ---------------------------------------------------------------------- Kamikakushi
def _story() -> Sheet:
    """The whole story needs hours: the robots check that every scene opens, then both ends."""

    def scenes(play: Play, some: range) -> None:
        play.wait(lambda: (play.arena.get("t") or 0) > 25, 8, "the clock does not run")
        for k in some:
            play.lab(f"{IN}function minijeux:kamikakushi/acte_{k}")
            play.wait(lambda n=k: play.arena.get("e") == n, 3, f"scene {k} does not open")
            time.sleep(0.8)
            if len(play.tagged("mj_km_vivant")) != len(play.robots):
                raise LabError(f"{play.arena.id}: a player is lost when scene {k} opens")

    def ending(number: int) -> Callable[[Play], End]:
        def end(play: Play) -> End:
            scenes(play, range(2, 22) if number == 1 else range(21, 22))
            play.arena.put("fin_nom", number)
            play.arena.put("c", 0)
            play.over(75)
            return End({r.name: WON for r in play.robots}, True, f"ending {number}")

        return end

    return Sheet(ending(1), more={"other": ending(2)}, patience=18)


SHEETS["kamikakushi"] = _story()
