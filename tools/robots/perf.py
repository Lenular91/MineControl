"""What the server pays for its players, with the diagnosis off, essential and advanced.

    python tools/robots/perf.py --data <test profile> --server <id> --players 0,10,25,50

The same games go on with the same robots, who run and jump in circles; the diagnosis changes every few seconds, in
turn, so that a slow moment of the machine is shared between the three. The time of a tick comes from the game itself
(« tick query »), never from the diagnosis.
"""

import argparse
import json
import math
import statistics
import sys
import threading
import time
from pathlib import Path

from lab import Arena, Lab, LabError  # first: it says where the other modules are

from campaign import arguments, open_lab
from games import SHEETS
from player import Robot
from soak import tick

LONG = ("bedwars", "gun_game", "peinture", "towers", "rush", "banniere", "tours", "build_battle", "hikabrain", "bedwars_s2",
        "peinture_s2", "towers_s2", "banniere_s2")  # a game goes on as long as nobody wins
LEVELS = ("off", "essential", "advanced")  # the last one with its page open, as somebody who looks at it


class Runners:
    """Robots who never stop: circles, jumps and blows."""

    def __init__(self, robots: list[Robot]):
        self.robots, self.on = robots, True
        self.threads = [threading.Thread(target=self.run, args=(robots[k::4],), daemon=True) for k in range(4)]
        for thread in self.threads:
            thread.start()

    def run(self, some: list[Robot]) -> None:
        turn = 0
        while self.on:
            turn += 1
            for k, robot in enumerate(some):
                x, y, z = robot.where[:3]
                angle = turn * 0.25 + k
                step = 0.12
                try:
                    robot.go(x + step * math.cos(angle), y, z + step * math.sin(angle), True)
                    if turn % 10 == k % 10:
                        robot.swing()
                except OSError:
                    continue
            time.sleep(0.05)

    def stop(self) -> None:
        self.on = False
        for thread in self.threads:
            thread.join(2)


def fill(lab: Lab, many: int) -> list[Robot]:
    """Real games, until that many robots play."""
    robots: list[Robot] = []
    for ident in LONG:
        left = many - len(robots)
        if left < 2:
            break
        need = SHEETS[Arena(lab, ident).game].players
        crew = lab.crowd(min(max(need, 5), left))
        arena = Arena(lab, ident)
        arena.enter(crew)
        arena.begin(crew)
        robots += crew
    return robots


def measure(lab: Lab, seconds: float, looked: bool) -> dict[str, float]:
    java, app = lab.java(), lab.python()
    before, own, start = sum(java.cpu_times()[:2]), sum(app.cpu_times()[:2]), time.time()
    time.sleep(5)  # « tick query » looks at the last five seconds
    read = [tick(lab)]
    while time.time() - start < seconds:
        if looked:
            for page in ("vitals", "vitals/details"):
                lab.call("GET", f"{lab.path}/{page}")
        time.sleep(2.5)
        read.append(tick(lab))
    spent = time.time() - start
    return {
        "average_ms": statistics.mean(a for a, _ in read),
        "p99_ms": statistics.median(w for _, w in read),
        "java_cpu": 100 * (sum(java.cpu_times()[:2]) - before) / spent,  # of one core
        "app_cpu": 100 * (sum(app.cpu_times()[:2]) - own) / spent,
    }


def main() -> int:
    parser = arguments(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter))
    parser.add_argument("--players", default="0,10,25,50")
    parser.add_argument("--turns", type=int, default=4, help="how many times each level")
    parser.add_argument("--seconds", type=float, default=15, help="for each measure")
    parser.add_argument("--out", type=Path, default=Path("robots-perf"), help=".json is added")
    args = parser.parse_args()
    lab, found = open_lab(args), []
    settings = lab.call("GET", f"{lab.path}/vitals")[1]["settings"]
    try:
        for many in map(int, args.players.split(",")):
            robots = fill(lab, many) if many else []
            runners = Runners(robots)
            time.sleep(5)
            read: dict[str, list[dict]] = {level: [] for level in LEVELS}
            for turn in range(args.turns):
                for level in LEVELS[turn % 3 :] + LEVELS[: turn % 3]:
                    lab.call("PUT", f"{lab.path}/vitals/settings", settings | {"level": level})
                    time.sleep(3)
                    read[level].append(measure(lab, args.seconds, level == "advanced"))
            runners.stop()
            alive = sum(r.alive for r in robots)
            for level in LEVELS:
                line = {"players": alive, "level": level}
                line |= {k: round(statistics.median(m[k] for m in read[level]), 2) for k in read[level][0]}
                found.append(line)
                print(json.dumps(line), flush=True)
            for robot in robots:
                robot.command("hub")
            time.sleep(3)
            lab.dismiss()
    except LabError as exc:
        print("STOP", exc)
        return 2
    finally:
        lab.call("PUT", f"{lab.path}/vitals/settings", settings)
        args.out.with_suffix(".json").write_text(json.dumps(found, indent=1), "utf-8")
        if not args.attach:
            lab.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
