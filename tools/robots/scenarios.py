"""What can happen in any game, whatever its rules: people leave, come back, come late, watch, play again, in groups.

Each scenario takes an arena and returns a report. None of them knows a game: a new one is covered at once.
"""

import time

import pack
import patience
import world
from checks import Report, state
from games import SHEETS, Play
from lab import Arena, Lab, LabError
from player import Robot


def same(lab: Lab, report: Report, robot: Robot, clean: dict[str, str], when: str) -> None:
    now = state(lab, robot)
    for key, was in clean.items():
        if now[key] != was:
            report.wrong(f"{when}, {key} of a player is {now[key][:160]!r}, it was {was[:160]!r}")


def lobby(lab: Lab, robots: list[Robot], seconds: float = 8) -> None:
    lab.until(lambda: all(lab.where(r) == 0 for r in robots), seconds, "a player is not back in the lobby")
    time.sleep(0.8)


def opened(arena: Arena, seconds: float = 30) -> None:
    arena.lab.until(lambda: arena.phase == 0, seconds, f"{arena.id}: nobody is left and it does not open again")
    time.sleep(1.5)


def _game(lab: Lab, ident: str, more: int = 0) -> tuple[Arena, list[Robot], dict[str, dict]]:
    arena = Arena(lab, ident)
    crew = lab.crowd(SHEETS[arena.game].players + more)
    clean = {r.name: state(lab, r) for r in crew}
    players = crew[: len(crew) - more]
    arena.enter(players)
    arena.begin(players)
    time.sleep(1.5)
    return arena, crew, clean


def quits(lab: Lab, ident: str, report: Report) -> None:
    """/hub in the middle of a game, one after the other."""
    arena, crew, clean = _game(lab, ident)
    first = crew[0]
    first.command("hub")
    lobby(lab, [first])
    same(lab, report, first, clean[first.name], "after /hub in a game")
    time.sleep(1)
    if arena.phase == 2 and len(crew) == 2:
        report.notes.append("the last player goes on alone")
    for robot in crew[1:]:
        robot.command("hub")
    lobby(lab, crew)
    opened(arena)
    for robot in crew[1:]:
        same(lab, report, robot, clean[robot.name], "after the last /hub")


def cut(lab: Lab, ident: str, report: Report) -> None:
    """The connection is lost in the middle of a game, then everyone's."""
    arena, crew, clean = _game(lab, ident)
    first = crew[0]
    first.leave()
    time.sleep(1.5)
    first = lab.robot(first.name)
    lobby(lab, [first])
    same(lab, report, first, clean[first.name], "after a lost connection")
    for robot in crew[1:]:
        robot.leave()
    opened(arena)
    for robot in crew[1:]:
        back = lab.robot(robot.name)
        lobby(lab, [back])
        same(lab, report, back, clean[back.name], "back after everyone was cut")
    again = [r for r in lab.robots if r.alive and r.name in clean][:1]
    arena.enter(again)
    again[0].command("hub")
    lobby(lab, again)


def visitor(lab: Lab, ident: str, report: Report) -> None:
    """Someone comes during the game, then watches it from the balcony."""
    arena, crew, clean = _game(lab, ident, more=1)
    guest, players = crew[-1], crew[:-1]
    arena.ask(guest)
    guest.wait(lambda: arena.here(guest) or arena.watches(guest), 6)
    time.sleep(1)
    if arena.here(guest):
        report.notes.append("someone who comes during the game is in the arena" + (f", mode {guest.mode}" if guest.mode else ""))
    guest.command("hub")
    lobby(lab, [guest])
    same(lab, report, guest, clean[guest.name], "after a visit")
    guest.command(f"{arena.word} spectate")
    if guest.wait(lambda: arena.watches(guest) or arena.here(guest), 5):
        time.sleep(1)
        if arena.phase != 2 and arena.game not in ("tnt_run", "spleef"):
            report.wrong("the game stopped because someone watches")
        guest.command("hub")
        lobby(lab, [guest])
        same(lab, report, guest, clean[guest.name], "after watching")
    else:
        report.wrong("nobody can watch this game")
    for robot in players:
        robot.command("hub")
    lobby(lab, players)
    opened(arena)


def again(lab: Lab, ident: str, report: Report) -> None:
    """/rejouer when the game ends: everyone is in the same arena again, clean, and a second game can be played."""
    arena, crew, _ = _game(lab, ident)
    SHEETS[arena.game].win(Play(arena, crew))
    lab.until(lambda: arena.phase == 3, 10, f"{ident}: no end")
    time.sleep(0.6)
    for robot in crew:
        robot.command("rejouer")
    lab.until(lambda: arena.phase in (0, 1) and all(arena.here(r) for r in crew), 30, f"{ident}: nobody plays again")
    arena.begin(crew)
    time.sleep(0.5)
    alive = lab.many(f"@a[tag=mj_vivant_{ident}]")
    if alive != len(crew):
        report.wrong(f"the second game has {alive} players, {len(crew)} played again")
    for robot in crew:
        robot.command("hub")
    lobby(lab, crew)
    opened(arena)


def party(lab: Lab, ident: str, report: Report) -> None:
    """A group follows its leader."""
    arena, (chief, friend) = Arena(lab, ident), lab.crowd(2)
    chief.command(f"party {friend.name}")
    time.sleep(0.5)
    friend.command("party accepter")
    time.sleep(0.5)
    arena.enter([chief])
    lab.until(lambda: arena.here(friend), 12, f"{ident}: the group does not follow")
    for robot in (chief, friend):
        robot.command("hub")
    lobby(lab, [chief, friend])
    chief.command("party dissoudre")
    opened(arena)


def _things(lab: Lab, arena: Arena, report: Report, before: int | None = None) -> int:
    """How many things the arena holds once they are all there. Slow is said, never forgiven in silence."""
    found, waited = patience.settled(lambda: world.entities(lab, arena), before)
    if waited > patience.SLOW:
        report.notes.append(f"its things took {waited:.1f} s to come")
    return found


def rebuilt(lab: Lab, ident: str, report: Report) -> None:
    """After a game, the blocks and the things of the map are what they were before.

    Some games clean up when the next one starts: what still differs then is a real leftover.
    """
    arena = Arena(lab, ident)
    crew = lab.crowd(SHEETS[arena.game].players)

    def picture() -> world.Map:
        world.saved(lab)
        return world.Map(lab, arena)

    def game() -> tuple[dict, int, int]:
        """What a game changed, and how many things there were before and after it."""
        arena.enter(crew)
        things, before = _things(lab, arena, report), picture()
        if not before.sections:
            raise LabError("the map was not read")
        arena.begin(crew)
        SHEETS[arena.game].win(Play(arena, crew))
        lobby(lab, crew, SHEETS[arena.game].patience + 4)
        opened(arena)
        arena.enter(crew)
        now = _things(lab, arena, report, things)
        changes = before.changes(picture())
        if changes:
            arena.begin(crew)
            time.sleep(2)
            later = before.changes(picture())
            changes = {k: sorted(set(places) & set(later.get(k, ()))) for k, places in changes.items()}
        for robot in crew:
            robot.command("hub")
        return {k: places for k, places in changes.items() if places}, things, now

    changes, things, now = game()
    if changes:  # the first picture may show what the game before left: once more, from a known state
        lobby(lab, crew)
        opened(arena)
        changes, things, now = game()
    if changes:
        most = sorted(changes.items(), key=lambda item: -len(item[1]))[:6]
        said = "; ".join(f"{len(places)} {was} -> {is_} ({places[0]})" for (was, is_), places in most)
        report.wrong(f"{sum(map(len, changes.values()))} blocks are not the same after a game: {said}")
    if things != now:
        report.wrong(f"{things} things in the arena before a game, {now} after")


def naps(lab: Lab, ident: str, report: Report) -> None:
    """Empty, the arena falls asleep and gives its chunks back; it wakes up as it was."""
    arena, (robot,) = Arena(lab, ident), lab.crowd(1)
    arena.enter([robot])
    things = _things(lab, arena, report)
    robot.command("hub")
    lobby(lab, [robot])
    lab.until(lambda: arena.asleep, 100, f"{ident}: it never sleeps", 1)
    time.sleep(3)
    left = world.entities(lab, arena)
    if left:
        report.notes.append(f"{left} things are still loaded while it sleeps")
    report.wake = round(arena.enter([robot]), 2)
    now = _things(lab, arena, report, things)
    if now != things:
        report.wrong(f"{things} things before the nap, {now} after")
    robot.command("hub")
    lobby(lab, [robot])


ORDERS = ("op @s", "gamemode creative", "give @s diamond_sword", "tp @s 0 200 0", "function minijeux:hub", "kill @a")
VALUES = (1, 2, 3, 5, 8, 12, 21, 40, 90, 101, 112, 201, 210, 225, 300, 320, 999, 10001, 99999, -1, -7, 2147483647)


def tricks(lab: Lab, ident: str, report: Report) -> None:
    """What a client can send that the windows never do: every trigger with any value, and the orders of an operator."""
    arena, crew, clean = _game(lab, ident)
    cheat = crew[0]

    def owns() -> tuple:
        tags = {t for t in lab.tags(cheat) if "menu" not in t and "_fen" not in t}
        lives = lab(f"execute if entity @a[name={cheat.name},gamemode=creative]")
        return lab.nbt(cheat, "Inventory").count("id:"), lab.score(cheat.name, "mj_place"), tags, "passed" in lives

    was, phase = owns(), arena.phase
    for order in (*ORDERS, f"{arena.word} advance", f"{arena.word} start"):
        cheat.command(order)
        time.sleep(0.3)
    for goal in pack.triggers():
        for value in VALUES:  # as the player, but not one order for each tick: that would be spam
            lab(f"execute as {cheat.name} at @s run trigger {goal} set {value}")
    time.sleep(1)
    now = owns()
    if arena.phase != phase and arena.phase != 3:
        report.wrong(f"the game went from phase {phase} to {arena.phase}")
    for what, one, two in zip(("things in the bag", "place", "tags", "creative"), was, now, strict=True):
        if one != two:
            report.notes.append(f"{what}: {one} -> {two}")
    if now[3] and not was[3]:  # one builds in creative
        report.wrong("a player put themselves in creative")
    for robot in crew:
        robot.command("hub")
    lobby(lab, crew)
    opened(arena)
    kept = {k: v for k, v in clean[cheat.name].items()}
    same(lab, report, cheat, kept, "after the tricks")


SCENARIOS = {f.__name__: f for f in (quits, cut, visitor, again, party, rebuilt, naps, tricks)}


def scenario(lab: Lab, ident: str, what: str) -> Report:
    report, start = Report(ident, what), time.time()
    try:
        SCENARIOS[what](lab, ident, report)
    except (LabError, OSError, TypeError, StopIteration, IndexError, KeyError) as exc:
        report.wrong(f"{type(exc).__name__}: {exc}")
    finally:
        lab.dismiss()
    report.seconds = round(time.time() - start, 1)
    return report
