"""The whole campaign: every arena and every scenario, several games at the same time, and a report.

    python tools/robots/campaign.py --data <test profile> --server <id>          everything
    python tools/robots/campaign.py ... --arenas spleef,rush_s2 --what win,cut   some of it
    python tools/robots/campaign.py ... --attach                                 on a server already open
    python tools/robots/campaign.py --plan                                       only says what would be played

See README.md.
"""

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from lab import ARENAS, Lab, LabError  # first: it says where the other modules are

import checks
import patience
import scenarios
from games import SHEETS

ALONE = ("rebuilt",)  # it saves the whole world: the others would only measure the pause


class Seats:
    """The places of the server, shared between the games that run together."""

    def __init__(self, many: int):
        self.free, self.changed = many, threading.Condition()

    def take(self, many: int) -> None:
        with self.changed:
            self.changed.wait_for(lambda: self.free >= many)
            self.free -= many

    def give(self, many: int) -> None:
        with self.changed:
            self.free += many
            self.changed.notify_all()


def plan(arenas: list[str], what: list[str]) -> dict[str, list[str]]:
    """What is played in each arena, one after the other. The copies of a game do not repeat what only depends on rules."""
    found = {}
    for ident in arenas:
        game = ARENAS[ident]["game"]
        first = ident == game
        acts = [a for a in SHEETS[game].acts() if first or a in ("win", "late")]
        common = [s for s in scenarios.SCENARIOS if first or s in ("rebuilt", "naps", "cut")]
        found[ident] = [w for w in (*acts, *common) if not what or w in what]
    return {ident: list_ for ident, list_ in found.items() if list_}


def _play(lab: Lab, ident: str, what: str) -> checks.Report:
    return (scenarios.scenario if what in scenarios.SCENARIOS else checks.round_)(lab, ident, what)


def run(lab: Lab, jobs: dict[str, list[str]], together: int, say=print) -> list[checks.Report]:
    seats, reports, lock = Seats(52), [], threading.Lock()

    def one(ident: str, some: list[str]) -> None:
        need = SHEETS[ARENAS[ident]["game"]].players + 1
        for what in some:
            seats.take(need)
            try:
                report = _play(lab, ident, what)
            finally:
                seats.give(need)
            with lock:
                reports.append(report)
                say(f"{'ok ' if not report.problems else 'BAD'} {ident} {what} {report.seconds} s")
                for problem in report.problems:
                    say(f"      ! {problem[:400]}")

    for stage in (lambda w: w not in ALONE, lambda w: w in ALONE):
        share = together if stage("win") else max(1, together // 2)
        with ThreadPoolExecutor(share) as pool:
            for ident, some in jobs.items():
                pool.submit(one, ident, [w for w in some if stage(w)])
    return reports


def table(reports: list[checks.Report], troubles: list[str], again: list[tuple[checks.Report, checks.Report]]) -> str:
    """The report as a page: a line for each game, then what went wrong."""
    lines = ["| Game | Arenas | Checks | Problems | Wake |", "|---|---|---|---|---|"]
    for game in SHEETS:
        mine = [r for r in reports if ARENAS[r.arena]["game"] == game]
        if mine:
            wakes = [r.wake for r in mine if r.wake is not None]
            slow = f"{max(wakes)} s" if wakes else ""
            bad = sum(bool(r.problems) for r in mine)
            lines.append(f"| {game} | {len({r.arena for r in mine})} | {len(mine)} | {bad} | {slow} |")
    lines += ["", "## Problems", ""]
    lines += [f"- {r.arena}, {r.scenario}: {p}" for r in reports for p in r.problems] or ["None."]
    if again:
        lines += ["", "## Played again alone", "", "A success here does not clear the failure above: it only says that the load counts.", ""]
        for first, second in again:
            said = "FAILED AGAIN: " + "; ".join(second.problems) if second.problems else "passed at the second try"
            lines.append(f"- {first.arena}, {first.scenario}: {said}")
    lines += ["", "## Notes", ""]
    lines += [f"- {r.arena}, {r.scenario}: {n}" for r in reports for n in r.notes] or ["None."]
    lines += ["", "## Errors in the log", ""]
    lines += [f"- {line}" for line in troubles[:60]] or ["None."]
    return "\n".join(lines) + "\n"


def arguments(parser: argparse.ArgumentParser, needed: bool = True) -> argparse.ArgumentParser:
    parser.add_argument("--data", type=Path, required=needed, help="a test profile, never the real one")
    parser.add_argument("--server", required=needed, help="the id of its minigames server")
    parser.add_argument("--port", type=int, default=8797, help="where MineControl answers during the test")
    parser.add_argument("--memory", type=int, default=2048, help="MB for the server")
    parser.add_argument("--attach", action="store_true", help="the server is already open")
    return parser


def open_lab(args: argparse.Namespace) -> Lab:
    lab = Lab(args.data, args.server, args.port, args.memory)
    if args.attach:
        lab.attach()
    else:
        lab.open_app()
        lab.start()
    return lab


def main() -> int:
    known = "--plan" in sys.argv
    parser = arguments(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter), not known)
    parser.add_argument("--plan", action="store_true", help="say what would be played, and stop")
    parser.add_argument("--arenas", default="", help="only these ones")
    parser.add_argument("--what", default="", help="only these acts and scenarios")
    parser.add_argument("--together", type=int, default=10, help="games at the same time")
    parser.add_argument("--out", type=Path, default=Path("robots-report"), help="the report: .md and .json are added")
    args = parser.parse_args()
    chosen = [a for a in args.arenas.split(",") if a] or list(ARENAS)
    if unknown := [a for a in chosen if a not in ARENAS]:
        parser.error(f"unknown arenas: {', '.join(unknown)}")
    if args.plan:
        print(json.dumps(plan(chosen, [w for w in args.what.split(",") if w])))
        return 0
    lab, start = open_lab(args), time.time()
    try:
        reports = run(lab, plan(chosen, [w for w in args.what.split(",") if w]), args.together, lambda s: print(s, flush=True))
        again = patience.second_try(reports, lambda ident, what: _play(lab, ident, what))
        troubles = lab.troubles()
    except LabError as exc:
        print(exc)
        return 2
    finally:
        if not args.attach:
            lab.stop()
    args.out.with_suffix(".json").write_text(json.dumps([asdict(r) for r in reports], indent=1), "utf-8")
    args.out.with_suffix(".md").write_text(table(reports, troubles, again), "utf-8")
    bad = sum(bool(r.problems) for r in reports)
    passed = sum(not second.problems for _, second in again)
    print(f"{len(reports)} checks, {bad} with problems ({passed} passed at the second try, alone), {len(troubles)} errors in the log, {(time.time() - start) / 60:.1f} min")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
