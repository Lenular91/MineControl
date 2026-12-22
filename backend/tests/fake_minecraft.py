"""Stands in for a Minecraft server in tests: never a real Java process.

Writes its arguments to ``launch.txt``, prints the ready line, then obeys
``stop`` on its standard input and answers ``Received: <line>`` to any other
line, except ``fake-join <name>`` / ``fake-leave <name>``, which print the
lines a player joining or leaving the game would. The player commands
(``whitelist``, ``op``, ``deop``, ``ban``, ``pardon``, ``ban-ip``,
``pardon-ip``, ``kick``) update the JSON lists as Minecraft does; a name
starting with ``Nobody`` is an unknown player. ``save-off`` and ``save-on``
note the state in ``saving.txt``; ``save-all`` writes ``world/level.dat``
and says so (not in mode ``ignore-save``). ``tps`` and ``tick query`` answer as
Paper and Vanilla do (not in mode ``no-tps``). ``fake-mode.txt`` in its folder picks a
misbehaviour: ``crash`` (exits with 1 once ready), ``ignore-stop``, ``ignore-save``,
``slow`` (never ready), ``lost-stop`` (the first ``stop`` fails, as Paper does when
it reads it on its very first tick).
"""

import io
import json
import sys
import time
from pathlib import Path
from typing import Any

for stream in (sys.stdout, sys.stdin):  # Java gets -Dstdout.encoding=UTF-8
    assert isinstance(stream, io.TextIOWrapper)
    stream.reconfigure(encoding="utf-8")
folder = Path.cwd()
(folder / "launch.txt").write_text("\n".join(sys.argv[1:]), encoding="utf-8")
mode_file = folder / "fake-mode.txt"
mode = mode_file.read_text(encoding="utf-8").strip() if mode_file.exists() else ""

print("[Server thread/INFO]: Starting minecraft server version fake", flush=True)
print("[Server thread/INFO]: Préparation du monde é ✓", flush=True)
if mode != "slow":
    print('[Server thread/INFO]: Done (0.042s)! For help, type "help"', flush=True)
if mode == "crash":
    print("[Server thread/ERROR]: Encountered an unexpected exception", flush=True)
    sys.exit(1)

LISTS = {
    "whitelist": ("whitelist.json", "name"),
    "op": ("ops.json", "name"),
    "ban": ("banned-players.json", "name"),
    "ban-ip": ("banned-ips.json", "ip"),
}


def update_list(kind: str, target: str, add: bool, reason: str) -> None:
    name, key = LISTS[kind]
    path = folder / name
    entries: list[dict[str, Any]] = (
        json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    )
    entries = [entry for entry in entries if entry[key].casefold() != target.casefold()]
    if add:
        entry: dict[str, Any] = {key: target}
        if kind == "op":
            entry["level"] = 4
        if kind in ("ban", "ban-ip"):
            entry |= {"source": "Server", "expires": "forever", "reason": reason or "Banned."}
        entries.append(entry)
    path.write_text(json.dumps(entries), encoding="utf-8")


def player_command(line: str) -> bool:
    words = line.split(" ", 2)
    command, rest = words[0], words[1:]
    target = rest[0] if rest else ""
    reason = rest[1] if len(rest) > 1 else ""
    if command == "whitelist" and target in ("on", "off"):
        properties = folder / "server.properties"
        text = properties.read_text(encoding="utf-8") if properties.exists() else ""
        lines = [entry for entry in text.splitlines() if not entry.startswith("white-list=")]
        enabled = "true" if target == "on" else "false"
        text = "".join(f"{entry}\n" for entry in [*lines, f"white-list={enabled}"])
        properties.write_text(text, encoding="utf-8")
        return True
    if command == "whitelist" and target in ("add", "remove"):
        command, target, add = "whitelist", reason, target == "add"
    elif command in ("op", "ban", "ban-ip"):
        add = True
    elif command in ("deop", "pardon", "pardon-ip"):
        command, add = {"deop": "op", "pardon": "ban", "pardon-ip": "ban-ip"}[command], False
    elif command == "kick":
        print(f"[Server thread/INFO]: Kicked {target}: {reason or 'Kicked by an operator'}")
        print(f"[Server thread/INFO]: {target} left the game", flush=True)
        return True
    else:
        return False
    if target.startswith("Nobody"):
        print("[Server thread/INFO]: That player does not exist", flush=True)
        return True
    update_list(command, target, add, reason if command != "whitelist" else "")
    print(f"[Server thread/INFO]: Done: {line}", flush=True)
    return True


SAVES = {
    "save-off": "Automatic saving is now disabled",
    "save-on": "Automatic saving is now enabled",
}


def save_command(line: str) -> bool:
    if line in SAVES:
        (folder / "saving.txt").write_text(line, encoding="utf-8")
        print(f"[Server thread/INFO]: {SAVES[line]}", flush=True)
        return True
    if line.split(" ")[0] != "save-all":
        return False
    print("[Server thread/INFO]: Saving the game (this may take a moment!)", flush=True)
    if mode != "ignore-save":
        (folder / "world").mkdir(exist_ok=True)
        (folder / "world" / "level.dat").write_text("saved", encoding="utf-8")
        print("[Server thread/INFO]: Saved the game", flush=True)
    return True


def tps_command(line: str) -> bool:
    if mode == "no-tps":
        return False
    if line == "tps":
        print("[10:00:00 INFO]: TPS from last 1m, 5m, 15m: 19.5, *20.0, 20.0", flush=True)
        return True
    if line == "tick query":
        # As Vanilla 26.x writes it: "System chat", then a continuation line.
        print(
            "[10:00:00] [Server thread/INFO]: System chat: The game is running normally", flush=True
        )
        print(
            "[10:00:00] [Server thread/INFO]: System chat: Target tick rate: 20.0 per second.",
            flush=True,
        )
        print("Average time per tick: 62.5ms (Target: 50.0ms)", flush=True)  # same message
        print(
            "[Server thread/INFO]: Percentiles: P50: 60.0ms P95: 70.0ms P99: 80.0ms, sample: 100",
            flush=True,
        )
        return True
    return False


for line in sys.stdin:
    if line.strip() == "stop" and mode == "lost-stop":
        mode = ""
        print("[Server thread/ERROR]: Command exception: /stop", flush=True)
        continue
    if line.strip() == "stop" and mode != "ignore-stop":
        print("[Server thread/INFO]: Stopping the server", flush=True)
        time.sleep(0.05)
        sys.exit(0)
    command, _, name = line.strip().partition(" ")
    if command in ("fake-join", "fake-leave"):
        event = "joined" if command == "fake-join" else "left"
        print(f"[Server thread/INFO]: {name} {event} the game", flush=True)
        continue
    if player_command(line.strip()):
        continue
    if save_command(line.strip()):
        continue
    if tps_command(line.strip()):
        continue
    print(f"[Server thread/INFO]: Received: {line.rstrip()}", flush=True)
while True:  # standard input closed, or stop ignored: wait to be killed
    time.sleep(0.1)
