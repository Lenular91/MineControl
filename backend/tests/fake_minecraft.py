"""Stands in for a Minecraft server in tests: never a real Java process.

Writes its arguments to ``launch.txt``, prints the ready line, then obeys
``stop`` on its standard input and answers ``Received: <line>`` to any other
line, except ``fake-join <name>`` / ``fake-leave <name>``, which print the
lines a player joining or leaving the game would. ``fake-mode.txt`` in its folder picks a
misbehaviour: ``crash`` (exits with 1 once ready), ``ignore-stop``,
``slow`` (never ready).
"""

import io
import sys
import time
from pathlib import Path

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

for line in sys.stdin:
    if line.strip() == "stop" and mode != "ignore-stop":
        print("[Server thread/INFO]: Stopping the server", flush=True)
        time.sleep(0.05)
        sys.exit(0)
    command, _, name = line.strip().partition(" ")
    if command in ("fake-join", "fake-leave"):
        event = "joined" if command == "fake-join" else "left"
        print(f"[Server thread/INFO]: {name} {event} the game", flush=True)
        continue
    print(f"[Server thread/INFO]: Received: {line.rstrip()}", flush=True)
while True:  # standard input closed, or stop ignored: wait to be killed
    time.sleep(0.1)
