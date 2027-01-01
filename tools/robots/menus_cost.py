"""What the menus and the lobby cost, for several versions of the minigames on the same test server.

    menus_cost.py --data <test profile> --server <id> --attach before=old.zip after=new.zip

The server stays open (tools/dev/server.py keep) and takes each data pack in turn, with its windows: the same Java and
the same moment of the machine for all. tools/dev/catalogue.py makes the archives with 50 and 100 games. The time of a
tick comes from the game (« tick query », the last five seconds), the commands from « debug function ».

Four situations: nobody; robots in the lobby; the same with arenas awake; the same while every robot opens the home or
the page of a family twice a second. The last archive stays on the server.
"""

import argparse
import json
import re
import statistics
import sys
import threading
import time
import zipfile
from pathlib import Path

from lab import Lab  # first: it says where the other modules are

from campaign import arguments, open_lab
from soak import tick

AWAKE = ("spleef", "tnt_run", "jump", "bedwars", "rush", "towers", "gun_game", "peinture", "block_party", "bateaux")
FAMILY = "data/minijeux/function/menu/page_1101.mcfunction"


def put(lab: Lab, archive: Path) -> bool:
    """The data pack and the windows of that archive, instead of those that are there. Does it have the new menus?"""
    wanted = {}
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            inside = name.removeprefix("files/")
            if name.endswith("/") or not inside.startswith(("world/datapacks/", "plugins/zMenu/inventories/mj_", "plugins/zMenu/commands/")):
                continue
            if name.endswith(".nbt"):
                continue  # the maps are drawn already
            wanted[lab.home / inside] = bundle.read(name)
    for folder, kind in (("world/datapacks", "*.mcfunction"), ("plugins/zMenu/inventories", "mj_*.yml")):
        for file in (lab.home / folder).rglob(kind):
            if file not in wanted:
                file.unlink()
    for file, data in wanted.items():
        if not file.is_file() or file.read_bytes() != data:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
    lab("minecraft:reload")
    lab("zmenu reload")
    lab("function minijeux:deco")
    return any(file.as_posix().endswith(FAMILY) for file in wanted)


def commands(lab: Lab, function: str, who: str = "") -> int:
    """How many commands it runs, those of the functions it calls included."""
    time.sleep(1.1)  # the name of the file is the time, in seconds
    said = re.search(r"output file (\S+\.txt)", lab(f"{who}debug function minijeux:{function}"))
    if not said:
        return -1
    trace = lab.home / "debug" / said[1]
    count = len(re.findall(r"^\s*\[C\] ", trace.read_text("utf-8", "replace"), re.M))
    trace.unlink()
    return count


def measured(lab: Lab, seconds: float) -> dict[str, float]:
    java = lab.java()
    time.sleep(5)  # « tick query » looks back at five seconds
    spent, start, read = sum(java.cpu_times()[:2]), time.time(), []
    while time.time() - start < seconds:
        time.sleep(2.5)
        read.append(tick(lab))
    return {
        "ms": statistics.mean(one for one, _ in read),
        "p99": statistics.median(one for _, one in read),
        "cpu": 100 * (sum(java.cpu_times()[:2]) - spent) / (time.time() - start),
    }


class Storm:
    """Everybody opens a window twice a second, all at the same tick."""

    def __init__(self, lab: Lab, functions: list[str]):
        self.lab, self.functions, self.on, self.opened = lab, functions, True, 0
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self) -> None:
        while self.on:
            start = time.time()
            self.lab(f"execute as @a at @s run function minijeux:{self.functions[self.opened % len(self.functions)]}")
            self.opened += 1
            time.sleep(max(0, 0.5 - (time.time() - start)))

    def stop(self) -> None:
        self.on = False
        self.thread.join(5)


def main() -> int:
    parser = arguments(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter))
    parser.add_argument("archives", nargs="+", help="name=file.zip")
    parser.add_argument("--robots", type=int, default=20)
    parser.add_argument("--turns", type=int, default=2, help="how many times each archive")
    parser.add_argument("--seconds", type=float, default=10, help="for each measure")
    parser.add_argument("--out", type=Path, default=Path("menus-cost"), help=".json is added")
    args = parser.parse_args()
    archives = {name: Path(file) for name, file in (one.split("=", 1) for one in args.archives)}
    lab, found = open_lab(args), {name: [] for name in archives}
    try:
        for turn in range(args.turns):
            order = list(archives) if turn % 2 == 0 else list(archives)[::-1]
            for name in order:
                new = put(lab, archives[name])
                time.sleep(8)
                line = {"nobody": measured(lab, args.seconds)}
                robots = lab.crowd(args.robots)
                time.sleep(4)
                line["lobby"] = measured(lab, args.seconds)
                line["second"] = commands(lab, "accueil/seconde")
                wake = lambda: [lab(f'function minijeux:veille/reveille {{i:"{arena}"}}') for arena in AWAKE]
                wake()
                time.sleep(3)
                line["awake"] = measured(lab, args.seconds)
                line["second_awake"] = commands(lab, "accueil/seconde")
                wake()
                windows = ["menu/accueil", "menu/page_1101", "menu/page_1301"] if new else ["jeux"]
                storm = Storm(lab, windows)
                line["storm"] = measured(lab, args.seconds)
                storm.stop()
                for window in windows:
                    line[window] = commands(lab, window, f"execute as {robots[0].name} at @s run ")
                line["windows"] = sum(robot.window is not None for robot in robots)
                line["memory_mb"] = lab.java().memory_info().rss / 2**20
                line["troubles"] = len(lab.troubles())
                found[name].append(line)
                print(name, json.dumps(line, default=lambda v: round(v, 2)), flush=True)
                lab.dismiss()
                args.out.with_suffix(".json").write_text(json.dumps(found, indent=1), "utf-8")
    finally:
        lab.dismiss()
        if not args.attach:
            lab.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
