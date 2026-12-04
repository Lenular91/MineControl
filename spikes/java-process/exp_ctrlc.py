"""SPIKE experiment: does a console Ctrl+C (what uvicorn --reload sends) reach Java?

Must run in its own console window. Usage: python exp_ctrlc.py <work_dir>
"""

import json
import os
import signal
import sys
import time
from pathlib import Path

from server_process import ServerProcess

work = Path(sys.argv[1])
info = json.loads((work / "info.json").read_text())
results: dict[str, object] = {}
signal.signal(signal.SIGINT, lambda *_: None)  # this script must survive its own Ctrl+C

for isolated in (False, True):
    name = "isolated" if isolated else "default_flags"
    server = ServerProcess(info["java"], str(work / "server.jar"), work / "servers" / "ctrlc", isolated)
    server.start()
    server.ready.wait(180)
    os.kill(0, signal.CTRL_C_EVENT)  # GenerateConsoleCtrlEvent to the whole console
    time.sleep(8)
    assert server.process
    alive = server.process.poll() is None
    stopped_cleanly = any("Stopping server" in line for line in server.lines)
    results[name] = {"alive_after_ctrl_c": alive, "java_ran_shutdown_hook": stopped_cleanly,
                     "exit_code": server.process.returncode}
    if alive:
        server.stop()

(work / "result-ctrlc.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
