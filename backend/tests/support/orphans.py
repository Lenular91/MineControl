"""Servers still running when MineControl starts again."""

import json
import subprocess
import sys
import threading
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import psutil
from websockets.sync.server import ServerConnection, serve

from minecontrol.db.models import ServerRun
from minecontrol.db.types import utc_now
from minecontrol.services.msmp import MsmpEndpoint
from minecontrol.services.orphans import OrphanManager
from support.processes import FAKE, World, until

SECRET = "s" * 40


class Orphans:
    """Servers whose process outlived a (simulated) MineControl crash."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.processes: list[subprocess.Popen[bytes]] = []
        self.graceful: list[MsmpEndpoint] = []
        self.on_graceful: Callable[[MsmpEndpoint], None] = lambda endpoint: None
        self.manager = self.build()

    def build(self, stop_timeout: float = 0.5) -> OrphanManager:
        def graceful(endpoint: MsmpEndpoint) -> None:
            self.graceful.append(endpoint)
            self.on_graceful(endpoint)

        return OrphanManager(
            self.world.setup.database,
            self.world.client.app.state.layout,  # type: ignore[attr-defined]
            system_memory_mb=10**6,
            stop_timeout=stop_timeout,
            graceful_stop=graceful,
        )

    def crash_leaving(self, server_id: str, **run: Any) -> subprocess.Popen[bytes]:
        """A server process with an open run, as a MineControl crash leaves it."""
        process = subprocess.Popen(  # noqa: S603 - test helper, fixed arguments
            [sys.executable, str(FAKE), "-jar", "server.jar", "nogui"],
            cwd=self.world.folder(server_id),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
        )
        self.processes.append(process)
        until(lambda: (self.world.folder(server_id) / "launch.txt").exists())
        values = {
            "pid": process.pid,
            "process_created_at": psutil.Process(process.pid).create_time(),
            **run,
        }
        with self.world.setup.database.session() as session:
            session.add(
                ServerRun(
                    server_id=server_id, started_at=utc_now() - timedelta(minutes=5), **values
                )
            )
            session.commit()
        return process

    def stop_gracefully(self, process: subprocess.Popen[bytes]) -> Callable[[MsmpEndpoint], None]:
        def stop(endpoint: MsmpEndpoint) -> None:
            assert process.stdin is not None
            process.stdin.write(b"stop\n")
            process.stdin.flush()

        return stop


class FakeMsmp:
    """A real local WebSocket server speaking the bits of MSMP MineControl uses."""

    def __init__(self, secret: str = SECRET, answer: dict[str, Any] | None = None) -> None:
        self.secret = secret
        self.answer = answer
        self.methods: list[str] = []
        self.server = serve(self.handle, "127.0.0.1", 0, process_request=self.authorize)
        self.port: int = self.server.socket.getsockname()[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def authorize(self, connection: ServerConnection, request: Any) -> Any:
        if request.headers.get("Authorization") != f"Bearer {self.secret}":
            return connection.respond(401, "Unauthorized\n")
        return None

    def handle(self, connection: ServerConnection) -> None:
        for raw in connection:
            message = json.loads(raw)
            self.methods.append(message["method"])
            connection.send(
                json.dumps({"jsonrpc": "2.0", "id": 7, "method": "notification:server/stopping"})
            )
            connection.send(
                json.dumps(self.answer or {"jsonrpc": "2.0", "id": message["id"], "result": True})
            )

    def close(self) -> None:
        self.server.shutdown()
        self.thread.join(5)
