"""SPIKE experiment: the backend crashes (os._exit) while owning a server.

Does the server survive with its stdin closed? Is MSMP authentication enforced?
Usage: python exp_crash.py <work_dir>        (orchestrator)
       python exp_crash.py <work_dir> child  (the "backend" that crashes)
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil
from websockets.sync.client import connect

from server_process import MSMP_SECRET, Identity, ServerProcess

work = Path(sys.argv[1])
state_file = work / "crash-state.json"

if len(sys.argv) > 2:  # the crashing backend
    info = json.loads((work / "info.json").read_text())
    server = ServerProcess(info["java"], str(work / "server.jar"), work / "servers" / "crash")
    server.start()
    server.ready.wait(180)
    assert server.identity
    state_file.write_text(json.dumps(server.identity.__dict__))
    os._exit(1)  # crash: no shutdown, pipes closed by the OS

state_file.unlink(missing_ok=True)
child = subprocess.run([sys.executable, __file__, str(work), "child"], check=False)  # noqa: S603
identity = Identity(**json.loads(state_file.read_text()))
time.sleep(15)
result: dict[str, object] = {"backend_exit_code": child.returncode,
                             "server_alive_15s_after_crash": identity.is_alive()}


def status(headers: dict[str, str]) -> str:
    try:
        with connect("ws://127.0.0.1:25598", additional_headers=headers, open_timeout=5) as ws:
            ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "minecraft:server/status"}))
            return ws.recv(timeout=10)[:100]
    except Exception as exc:  # noqa: BLE001
        return f"rejected: {exc!r}"[:160]


result["msmp_without_secret"] = status({})
result["msmp_wrong_secret"] = status({"Authorization": "Bearer " + "x" * 40})
result["msmp_with_secret"] = status({"Authorization": f"Bearer {MSMP_SECRET}"})
with connect("ws://127.0.0.1:25598", additional_headers={"Authorization": f"Bearer {MSMP_SECRET}"}) as ws:
    ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "minecraft:server/stop"}))
    ws.recv(timeout=10)
psutil.Process(identity.pid).wait(60)
result["stopped_via_msmp"] = not identity.is_alive()
print(json.dumps(result, indent=2))
(work / "result-crash.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
