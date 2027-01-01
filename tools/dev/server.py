"""One test server of minigames kept open, to ask it things between two changes (tools/robots/README.md).

Every command needs the test profile: --data FOLDER --server ID, or MINECONTROL_TEST_DATA and MINECONTROL_TEST_SERVER.

    server.py keep                         starts it and keeps it open: run it in the background
    server.py say "tick query" "list"      orders of the console and their answers
    server.py window imposteur imposteur/ouvre_talismans     what a function shows to a robot, in that arena
    server.py lists imposteur --players 4  the sidebars that a player of the lobby and one of the game are told to show
    server.py stop                         ends `keep`, which closes the server properly
"""

import argparse
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/robots"), str(ROOT / "tools/minigames")]

import player  # noqa: E402
from lab import Arena, Lab  # noqa: E402

PICTURES = re.compile(rb"(?:minijeux:|im/|minecraft:)[\w/.%:-]+")


def drawn_map() -> int:
    return int(re.search(r"^MAP = (\d+)", (ROOT / "tools/minigames/build.py").read_text("utf-8"), re.MULTILINE)[1])


def keep(lab: Lab, end: Path) -> None:
    end.unlink(missing_ok=True)
    lab.open_app()
    try:
        start = time.time()
        lab.start()
        lab.until(lambda: lab.score("#carte", "mj_n") == drawn_map(), 400, "the maps", 2)
        print(f"open after {time.time() - start:.0f} s", lab.troubles()[:5], flush=True)
        while not end.exists():
            time.sleep(1)
    finally:
        lab.stop()
        end.unlink(missing_ok=True)
        print("closed")


def window(lab: Lab, arena: str, functions: list[str]) -> None:
    robot, place = lab.robot(), Arena(lab, arena)
    try:
        place.enter([robot])
        place.begin([robot])
        for function in functions:
            robot.window = None
            print("==", function, lab(f"execute as {robot.name} at @s run function minijeux:{function}")[:200])
            time.sleep(1.2)
            if robot.window:
                print(robot.window[1], sorted({m.decode() for m in PICTURES.findall(robot.window[3])})[:40])
            else:
                print("no window")
    finally:
        robot.leave()


def listen() -> None:
    """Robots do not read the orders about sidebars: remember which list each slot shows."""
    heard = player.Robot._hear

    def hear(self, name, r):
        shown = self.__dict__.setdefault("sidebars", {})
        if name == "set_display_objective":
            slot = r.varint()
            shown[slot] = r.string()
        elif name == "set_objective":
            what = r.string()
            if r.bytes(1)[0] == 1:  # removed: the game forgets where it was shown
                for slot in [s for s, v in shown.items() if v == what]:
                    del shown[slot]
        else:
            heard(self, name, r)

    player.Robot._hear = hear


def lists(lab: Lab, arena: str, many: int) -> None:
    listen()

    def tell(when: str) -> None:
        time.sleep(3)
        # slots from 3 are those of the colours: a list there reaches the whole server
        print(when, *(f"{who}: {getattr(r, 'sidebars', {})}" for who, r in (("lobby", away), ("game", inside[0]))), sep="\n  ")

    away, inside = lab.robot(), [lab.robot() for _ in range(many)]
    place = Arena(lab, arena)
    try:
        tell("before")
        place.enter(inside)
        tell("waiting room")
        place.begin(inside)
        tell("playing")
    finally:
        for robot in inside:
            robot.leave()
        time.sleep(3)
        print("after\n  lobby:", getattr(away, "sidebars", {}))
        away.leave()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["keep", "say", "window", "lists", "stop"])
    parser.add_argument("words", nargs="*")
    parser.add_argument("--data", type=Path, default=os.environ.get("MINECONTROL_TEST_DATA"))
    parser.add_argument("--server", default=os.environ.get("MINECONTROL_TEST_SERVER"))
    parser.add_argument("--port", type=int, default=8797)
    parser.add_argument("--memory", type=int, default=3072)
    parser.add_argument("--players", type=int, default=4)
    args = parser.parse_args()
    if not args.data or not args.server:
        parser.error("give --data and --server (see tools/robots/README.md)")
    if args.what in ("window", "lists") and not args.words:
        parser.error("name an arena")
    lab, end = Lab(Path(args.data), args.server, args.port, args.memory), Path(args.data) / "stop-test-server"
    if args.what == "keep":
        keep(lab, end)
    elif args.what == "stop":
        end.touch()
    else:
        lab.attach()
        if args.what == "say":
            for order in args.words:
                print(order, "->", lab(order)[:600])
        elif args.what == "window":
            window(lab, args.words[0], args.words[1:])
        else:
            lists(lab, args.words[0], args.players)


if __name__ == "__main__":
    main()
