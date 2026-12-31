"""The server dies in the middle of the games, as when the power goes, then starts again.

    python tools/robots/crash.py --data <test profile> --server <id>

One arena of every game is playing when Java is killed. After the restart every player must be back in the lobby
with nothing of the game on them, every arena open, and a whole game must go to its end in each of them.
"""

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from lab import ARENAS, Arena, Lab, LabError  # first: it says where the other modules are

import checks
import scenarios
from campaign import arguments, open_lab
from games import SHEETS

SEATS = 40  # robots in the games of one crash


def groups(idents: list[str]) -> list[list[str]]:
    """As many games as there are places, then the others."""
    found: list[list[str]] = [[]]
    for ident in idents:
        if sum(SHEETS[ARENAS[i]["game"]].players for i in (*found[-1], ident)) > SEATS:
            found.append([])
        found[-1].append(ident)
    return found


def crash(lab: Lab, idents: list[str]) -> list[checks.Report]:
    reports = {i: checks.Report(i, "crash") for i in idents}
    crews, clean = {}, {}
    for ident in idents:
        crews[ident] = lab.crowd(SHEETS[ARENAS[ident]["game"]].players)
        clean |= {r.name: checks.state(lab, r) for r in crews[ident]}

    def play(ident: str) -> None:
        arena = Arena(lab, ident)
        arena.enter(crews[ident])
        arena.begin(crews[ident])

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(play, idents))
    lab("save-all flush")  # the worst case: the game itself is what the files hold
    time.sleep(1)
    lab.die()
    lab.start(update=False)
    names = {i: [r.name for r in crew] for i, crew in crews.items()}
    for ident, known in names.items():
        report = reports[ident]
        try:
            back = [lab.robot(name) for name in known]
            scenarios.lobby(lab, back)
            for robot in back:
                scenarios.same(lab, report, robot, clean[robot.name], "after the crash")
                robot.leave()
            scenarios.opened(Arena(lab, ident))
        except LabError as exc:
            report.wrong(str(exc))
    lab.dismiss()
    with ThreadPoolExecutor(5) as pool:
        after = list(pool.map(lambda ident: checks.round_(lab, ident), idents))
    for ident, then in zip(idents, after, strict=True):
        for problem in then.problems:
            reports[ident].wrong(f"the next game: {problem}")
    return list(reports.values())


def main() -> int:
    parser = arguments(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter))
    parser.add_argument("--arenas", help="a list, or one arena of each game")
    args = parser.parse_args()
    lab, bad = open_lab(args), 0
    try:
        for some in groups(args.arenas.split(",") if args.arenas else list(SHEETS)):
            for report in crash(lab, some):
                bad += bool(report.problems)
                print("BAD" if report.problems else "ok ", report.arena, flush=True)
                for problem in report.problems:
                    print("      !", problem[:400], flush=True)
        for line in lab.troubles():
            print("LOG", line)
    finally:
        if not args.attach:
            lab.stop()
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
