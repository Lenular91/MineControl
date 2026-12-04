"""SPIKE experiment: find an orphan server (PID + create_time) and stop it through
the Minecraft Server Management Protocol (JSON-RPC over WebSocket, 1.21.9+).

Usage: python exp_msmp.py <work_dir>
"""

import json
import sys
import time
from pathlib import Path

import psutil
from websockets.sync.client import connect

from server_process import MSMP_SECRET, Identity

work = Path(sys.argv[1])
state = json.loads((work / "reload-state.json").read_text())
identity = Identity(**state)
result: dict[str, object] = {"orphan_pid": identity.pid, "identity_alive": identity.is_alive()}
result["identity_wrong_create_time"] = Identity(identity.pid, identity.create_time + 1).is_alive()
process = psutil.Process(identity.pid)
result["orphan_parent_alive"] = psutil.pid_exists(process.ppid())
result["orphan_cmdline_has_server_jar"] = any("server.jar" in part for part in process.cmdline())

calls = iter(range(1, 100))


def call(ws, method: str, params: object | None = None) -> object:  # type: ignore[no-untyped-def]
    request = {"jsonrpc": "2.0", "id": next(calls), "method": method}
    if params is not None:
        request["params"] = params
    ws.send(json.dumps(request))
    while True:
        message = json.loads(ws.recv(timeout=10))
        if message.get("id") == request["id"]:
            return message


headers = {"Authorization": f"Bearer {MSMP_SECRET}"}
try:
    with connect("ws://127.0.0.1:25598", additional_headers=headers, open_timeout=5) as ws:
        discover = call(ws, "rpc.discover")
        methods = [m["name"] for m in discover.get("result", {}).get("methods", [])]  # type: ignore[union-attr]
        result["msmp_methods_count"] = len(methods)
        result["msmp_server_methods"] = [m for m in methods if "server/" in m]
        result["status"] = call(ws, "minecraft:server/status")
        begin = time.monotonic()
        result["stop_response"] = call(ws, "minecraft:server/stop")
        process.wait(60)
        result["stop_seconds"] = round(time.monotonic() - begin, 1)
except Exception as exc:  # noqa: BLE001 - spike: record whatever happens
    result["msmp_error"] = repr(exc)

result["identity_alive_after"] = identity.is_alive()
try:
    with connect("ws://127.0.0.1:25598", open_timeout=3) as ws:
        result["no_secret"] = call(ws, "minecraft:server/status")
except Exception as exc:  # noqa: BLE001
    result["no_secret_rejected"] = repr(exc)[:120]
log = (work / "servers" / "reload" / "logs" / "latest.log").read_text(encoding="utf-8", errors="replace")
result["log_tail"] = log.splitlines()[-6:]
print(json.dumps(result, indent=2, ensure_ascii=False))
(work / "result-msmp.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
