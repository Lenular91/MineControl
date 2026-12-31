"""Hours of games in a row, to see whether anything is left behind: memory, entities, awake arenas, files.

    python tools/robots/soak.py --data <test profile> --server <id> --minutes 180

Random games run together, some of them left in the middle. From time to time everybody stops, the arenas fall
asleep, Java cleans its whole memory, and what is still used is written down. A leak is a line that keeps climbing
between those rests; what happens between two of them is only work in progress.
"""

import argparse
import json
import random
import re
import statistics
import sys
import threading
import time
from pathlib import Path

from lab import ARENAS, Lab, LabError  # first: it says where the other modules are

import checks
import scenarios
from campaign import Seats, arguments, open_lab
from games import SHEETS

LEFT = ("quits", "cut", "again", "naps")  # one game out of five does not end by its rules
SLEEP = 90  # the longest an empty arena takes to fall asleep


def rest(lab: Lab, start: float, played: int) -> dict:
    """What is still there once everybody left."""
    lab.until(lambda: not awake(lab), SLEEP + 60, "arenas do not fall asleep", 2)
    lab("spark heapsummary --run-gc-before --save-to-file")
    time.sleep(12)
    java = lab.java()
    vitals = lab.call("GET", f"{lab.path}/vitals")[1]
    details = lab.call("GET", f"{lab.path}/vitals/details")[1]
    heap = vitals["heap"] or {}
    found = {
        "minutes": round((time.time() - start) / 60, 1),
        "games": played,
        "heap_mb": round(heap.get("used_bytes", 0) / 2**20),
        "java_mb": round(java.memory_info().rss / 2**20),
        "threads": java.num_threads(),
        "files": java.num_handles() if hasattr(java, "num_handles") else java.num_fds(),
        "chunks": sum(w["loaded_chunks"] for w in details["worlds"]),
        "entities": sum(w["entities"] or 0 for w in details["worlds"]),
        "in_arenas": lab.many("@e"),
        "average_ms": tick(lab)[0],
        "full_gc": (vitals["gc"] or {}).get("full"),
        "app_mb": round(lab.python().memory_info().rss / 2**20),
    }
    for file in (lab.home / "plugins/spark").glob("*.sparkheap"):
        file.unlink()
    return found


def awake(lab: Lab) -> list[str]:
    arenas = lab.call("GET", f"{lab.path}/vitals/details")[1]["arenas"] or {}
    return [*arenas.get("awake", ()), *arenas.get("waking", ())]


def tick(lab: Lab) -> tuple[float, float]:
    """The average and the worst of the last five seconds, in ms, as the game itself says it."""
    said = lab("tick query")
    average = re.search(r"Average time per tick: ([\d.]+)", said)
    worst = re.search(r"P99: ([\d.]+)", said)
    return (float(average[1]) if average else 0.0, float(worst[1]) if worst else 0.0)


class Crowd:
    """Random games, always as many as asked, until they are told to stop."""

    def __init__(self, lab: Lab, together: int, seed: int):
        self.lab, self.dice, self.lock = lab, random.Random(seed), threading.Lock()
        self.seats, self.busy, self.reports = Seats(52), set(), []
        self.going = threading.Event()
        self.threads = [threading.Thread(target=self.work, daemon=True) for _ in range(together)]
        self.over, self.idle = False, 0

    def choose(self) -> tuple[str, str]:
        with self.lock:
            game = self.dice.choice([g for g in SHEETS])
            free = [a for a, s in ARENAS.items() if s["game"] == game and a not in self.busy]
            if not free:
                free = [a for a in ARENAS if a not in self.busy]
            ident = self.dice.choice(free)
            self.busy.add(ident)
            acts = list(SHEETS[ARENAS[ident]["game"]].acts())
            what = self.dice.choice(LEFT) if self.dice.random() < 0.2 else self.dice.choice(acts)
            return ident, what

    def work(self) -> None:
        while not self.over:
            if not self.going.wait(1):
                continue
            ident, what = self.choose()
            need = SHEETS[ARENAS[ident]["game"]].players + 1
            self.seats.take(need)
            try:
                play = scenarios.scenario if what in scenarios.SCENARIOS else checks.round_
                report = play(self.lab, ident, what)
            finally:
                self.seats.give(need)
                with self.lock:
                    self.busy.discard(ident)
            with self.lock:
                self.reports.append(report)
            for problem in report.problems:
                print(f"BAD {ident} {what}: {problem[:300]}", flush=True)

    def pause(self) -> None:
        self.going.clear()
        self.lab.until(lambda: not self.busy, 240, "a game never ends", 1)


def climb(values: list[float]) -> float:
    """By how much it grows between two rests, whatever the noise: the median of every slope."""
    pairs = [(b - a) / (j - i) for i, a in enumerate(values) for j, b in enumerate(values) if j > i]
    return statistics.median(pairs) if pairs else 0.0


def main() -> int:
    parser = arguments(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter))
    parser.add_argument("--minutes", type=float, default=180)
    parser.add_argument("--every", type=float, default=20, help="minutes of games between two rests")
    parser.add_argument("--together", type=int, default=6, help="games at the same time")
    parser.add_argument("--seed", type=int, default=1, help="the same games in the same order")
    parser.add_argument("--out", type=Path, default=Path("robots-soak"), help=".json is added")
    args = parser.parse_args()
    lab, start = open_lab(args), time.time()
    crowd = Crowd(lab, args.together, args.seed)
    rests: list[dict] = []
    try:
        for thread in crowd.threads:
            thread.start()
        while True:
            crowd.pause()
            rests.append(rest(lab, start, len(crowd.reports)))
            print(json.dumps(rests[-1]), flush=True)
            if time.time() - start > 60 * args.minutes:
                break
            crowd.going.set()
            time.sleep(60 * args.every)
        crowd.over = True
    except LabError as exc:
        print("STOP", exc)
        return 2
    finally:
        bad = [r for r in crowd.reports if r.problems]
        found = {
            "rests": rests,
            "games": len(crowd.reports),
            "problems": [[r.arena, r.scenario, r.problems] for r in bad],
            "log": lab.troubles(),
        }
        args.out.with_suffix(".json").write_text(json.dumps(found, indent=1), "utf-8")
        if not args.attach:
            lab.stop()
    print(f"{len(crowd.reports)} games, {len(bad)} with problems")
    for key in ("heap_mb", "java_mb", "app_mb", "threads", "files", "chunks", "entities", "in_arenas"):
        values = [r[key] for r in rests[1:]]  # the first one: nothing was ever loaded
        print(f"{key}: {values}, {climb(values):+.1f} between two rests")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
