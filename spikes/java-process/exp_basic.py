"""SPIKE experiment: start, readiness, UTF-8 round trip, file locks, graceful stop.

Usage: python exp_basic.py <work_dir>
"""

import json
import shutil
import sys
import time
from pathlib import Path

from server_process import ServerProcess

work = Path(sys.argv[1])
info = json.loads((work / "info.json").read_text())
server_dir = work / "servers" / "basic"
results: dict[str, object] = {}

server = ServerProcess(info["java"], str(work / "server.jar"), server_dir)
server.start()
results["ready"] = server.ready.wait(180)
results["ready_after_s"] = round(server.ready_after or -1, 1)
print("ready", results["ready_after_s"], "s")

# UTF-8 both ways: stdin → server → stdout and logs/latest.log
text = "Bonjour é è à ç € ü ß 漢字 🎮"
server.command(f"say {text}")
echoed = server.wait_for_line("Bonjour", 10)
results["stdout_echo"] = echoed
results["stdout_utf8_ok"] = bool(echoed and text in echoed)
time.sleep(1)
log = (server_dir / "logs" / "latest.log").read_bytes().decode("utf-8", errors="replace")
results["latest_log_utf8_ok"] = text in log

# File locks while running
world = server_dir / "world"
lock = world / "session.lock"
try:
    lock.unlink()
    results["delete_session_lock_running"] = "allowed"
except OSError as exc:
    results["delete_session_lock_running"] = f"refused: {exc.__class__.__name__} {getattr(exc, 'winerror', '')}"
try:
    world.rename(server_dir / "world-renamed")
    results["rename_world_running"] = "allowed (!)"
    (server_dir / "world-renamed").rename(world)
except OSError as exc:
    results["rename_world_running"] = f"refused: WinError {getattr(exc, 'winerror', '')}"
copy_target = work / "copy-while-running"
shutil.rmtree(copy_target, ignore_errors=True)
try:
    shutil.copytree(world, copy_target)
    results["copy_world_running"] = "allowed"
except shutil.Error as exc:
    results["copy_world_running"] = f"partial: {len(exc.args[0])} file(s) failed, e.g. {exc.args[0][0]}"

# save-off / save-all flush / copy / save-on: the backup sequence
server.command("save-off")
server.command("save-all flush")
flushed = server.wait_for_line(r"Saved the game", 30)
shutil.rmtree(copy_target, ignore_errors=True)
try:
    shutil.copytree(world, copy_target, ignore=shutil.ignore_patterns("session.lock"))
    results["copy_world_after_save_off"] = "allowed" if flushed else "allowed (no save confirmation)"
except shutil.Error as exc:
    results["copy_world_after_save_off"] = f"partial: {exc.args[0][0]}"
server.command("save-on")

# Graceful stop through stdin
lines_before = len(server.lines)
code, seconds = server.stop(timeout=60)
results["stop_exit_code"] = code
results["stop_seconds"] = round(seconds, 1)
results["stop_saved_chunks"] = any("Saving" in line for line in server.lines[lines_before:])
try:
    world.rename(server_dir / "world-renamed")
    (server_dir / "world-renamed").rename(world)
    results["rename_world_after_stop"] = "allowed"
except OSError as exc:
    results["rename_world_after_stop"] = f"refused: {exc}"
results["identity_alive_after_stop"] = server.identity.is_alive() if server.identity else None

print(json.dumps(results, indent=2, ensure_ascii=False))
(work / "result-basic.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
