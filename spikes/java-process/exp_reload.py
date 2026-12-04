"""SPIKE experiment: real `uvicorn --reload` owning a server, then a reload.

Must run in its own console window. Usage: python exp_reload.py <work_dir> <leave|stop>
"""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import psutil

work = Path(sys.argv[1])
mode = sys.argv[2]
here = Path(__file__).resolve().parent
events_file = work / "reload-events.jsonl"
trigger = here / "reload_trigger.py"
signal.signal(signal.SIGINT, lambda *_: None)
events_file.unlink(missing_ok=True)
(work / "reload-state.json").unlink(missing_ok=True)


def events() -> list[dict[str, object]]:
    if not events_file.exists():
        return []
    return [json.loads(line) for line in events_file.read_text(encoding="utf-8").splitlines()]


def wait_for(kind: str, count: int = 1, timeout: float = 240) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if sum(e["kind"] == kind for e in events()) >= count:
            return True
        time.sleep(0.5)
    return False


trigger.write_text("# touched to trigger a reload\n", encoding="utf-8")
uvicorn = subprocess.Popen(  # noqa: S603
    [sys.executable, "-m", "uvicorn", "spike_app:app", "--reload", "--reload-dir", str(here),
     "--reload-include", "reload_trigger.py", "--port", "8799"],
    cwd=here,
    env={**os.environ, "SPIKE_WORK": str(work), "SPIKE_SHUTDOWN": mode},
)
result: dict[str, object] = {"mode": mode, "first_start": wait_for("server_started")}
first = next(e for e in events() if e["kind"] == "server_started")

trigger.write_text(f"# reload at {time.time()}\n", encoding="utf-8")
time.sleep(25)  # reload + possible restart of the server
result["events"] = events()
result["first_java_alive_after_reload"] = psutil.pid_exists(int(first["pid"]))  # type: ignore[arg-type]
result["uvicorn_alive"] = uvicorn.poll() is None

# Clean shutdown of uvicorn (Ctrl+C equivalent of the reloader is not available: terminate)
uvicorn.terminate()
uvicorn.wait(30)
time.sleep(3)
javas = [p.info for p in psutil.process_iter(["pid", "name", "cmdline"])
         if p.info["name"] == "java.exe" and "server.jar" in " ".join(p.info["cmdline"] or [])]
result["java_processes_left"] = javas
(work / f"result-reload-{mode}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
