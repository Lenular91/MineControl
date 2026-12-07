import json
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import psutil
import pytest
from fastapi.testclient import TestClient
from test_processes import FAKE, World, until
from test_server_create_api import Setup, _events
from websockets.sync.server import ServerConnection, serve

from minecontrol.db.models import ServerRun, StopReason
from minecontrol.db.types import utc_now
from minecontrol.services.errors import ConflictError, RuleViolationError, UnavailableError
from minecontrol.services.msmp import MsmpEndpoint, msmp_endpoint, msmp_stop
from minecontrol.services.orphans import OrphanManager, is_server_command
from minecontrol.services.server_properties import update_properties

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


@pytest.fixture
def orphans(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Orphans]:
    orphans = Orphans(World(client, Setup(client, tmp_path, monkeypatch)))
    yield orphans
    orphans.manager.shutdown()
    for process in orphans.processes:
        if process.poll() is None:
            process.kill()
        process.wait(5)
        for pipe in (process.stdin, process.stdout):
            if pipe is not None:
                pipe.close()


def _run(orphans: Orphans, server_id: str) -> ServerRun:
    [run] = orphans.world.runs(server_id)
    return run


def _with_msmp(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pretend the process listens on its management port (1.21.9+)."""
    monkeypatch.setattr(
        "minecontrol.services.orphans.listening_endpoint",
        lambda process, directory: MsmpEndpoint(25599, SECRET),
    )


# --------------------------------------------------------------------------- scan


def test_a_running_process_is_an_orphan(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    process = orphans.crash_leaving(server_id)

    orphans.manager.scan()

    info = orphans.manager.info(server_id)
    assert info is not None and info.pid == process.pid
    assert not info.graceful_stop_available  # the fake does not listen on MSMP
    assert info.can_force_stop
    assert _run(orphans, server_id).stopped_at is None
    assert process.poll() is None  # never killed automatically
    assert _events(orphans.world.client)[0] == "server.orphan_found"


@pytest.mark.parametrize(
    "run",
    [
        {"pid": 4_000_000, "process_created_at": 1.0},  # no such process
        {"process_created_at": 1.0},  # PID reused by another process
    ],
)
def test_a_gone_process_means_a_lost_run(orphans: Orphans, run: dict[str, Any]) -> None:
    server_id = orphans.world.server()
    orphans.crash_leaving(server_id, **run)

    orphans.manager.scan()

    assert orphans.manager.info(server_id) is None
    stored = _run(orphans, server_id)
    assert stored.stop_reason is StopReason.LOST and stored.stopped_at is not None
    assert _events(orphans.world.client)[0] == "server.lost"


def test_a_process_that_is_not_the_server_is_not_an_orphan(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    me = psutil.Process()  # this test process: alive, but no server.jar
    with orphans.world.setup.database.session() as session:
        session.add(
            ServerRun(
                server_id=server_id,
                started_at=utc_now(),
                pid=me.pid,
                process_created_at=me.create_time(),
            )
        )
        session.commit()

    orphans.manager.scan()

    assert orphans.manager.info(server_id) is None
    assert _run(orphans, server_id).stop_reason is StopReason.LOST


def test_an_orphan_cannot_be_started_again(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    orphans.crash_leaving(server_id)
    orphans.manager.scan()

    with pytest.raises(ConflictError) as error:
        orphans.world.manager.start(server_id)

    assert error.value.code == "server_running"


# --------------------------------------------------------------------------- stop


def test_forced_stop_without_msmp(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    process = orphans.crash_leaving(server_id)
    orphans.manager.scan()

    with pytest.raises(RuleViolationError) as error:
        orphans.manager.stop(server_id)
    assert error.value.code == "graceful_stop_unavailable"

    orphans.manager.force_stop(server_id)

    until(lambda: orphans.manager.info(server_id) is None)
    assert process.wait(5) != 0
    assert _run(orphans, server_id).stop_reason is StopReason.KILLED
    until(lambda: _events(orphans.world.client)[0] == "server.killed")


def test_graceful_stop_through_msmp(orphans: Orphans, monkeypatch: pytest.MonkeyPatch) -> None:
    _with_msmp(monkeypatch)
    server_id = orphans.world.server()
    process = orphans.crash_leaving(server_id)
    orphans.manager.scan()
    orphans.on_graceful = orphans.stop_gracefully(process)

    with pytest.raises(ConflictError) as error:
        orphans.manager.force_stop(server_id)
    assert error.value.code == "graceful_stop_pending"
    orphans.manager.stop(server_id)

    until(lambda: orphans.manager.info(server_id) is None)
    assert process.wait(5) == 0
    assert orphans.graceful == [MsmpEndpoint(25599, SECRET)]
    assert _run(orphans, server_id).stop_reason is StopReason.ORPHAN_STOPPED
    until(lambda: _events(orphans.world.client)[0] == "server.orphan_stopped")


def test_force_after_a_graceful_stop_timed_out(
    orphans: Orphans, monkeypatch: pytest.MonkeyPatch
) -> None:
    _with_msmp(monkeypatch)
    server_id = orphans.world.server()
    orphans.crash_leaving(server_id)
    orphans.manager.scan()

    info = orphans.manager.stop(server_id)  # ignored by the server
    assert not info.can_force_stop

    until(lambda: (current := orphans.manager.info(server_id)) and current.can_force_stop)
    orphans.manager.force_stop(server_id)
    until(lambda: orphans.manager.info(server_id) is None)
    assert _run(orphans, server_id).stop_reason is StopReason.KILLED


def test_unreachable_msmp_allows_a_forced_stop(
    orphans: Orphans, monkeypatch: pytest.MonkeyPatch
) -> None:
    _with_msmp(monkeypatch)
    server_id = orphans.world.server()
    orphans.crash_leaving(server_id)
    orphans.manager.scan()

    def unreachable(endpoint: MsmpEndpoint) -> None:
        raise UnavailableError("msmp_unreachable", "no answer")

    orphans.on_graceful = unreachable

    with pytest.raises(UnavailableError):
        orphans.manager.stop(server_id)

    info = orphans.manager.info(server_id)
    assert info is not None and info.can_force_stop and not info.graceful_stop_available


def test_an_orphan_that_exits_by_itself(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    process = orphans.crash_leaving(server_id)
    orphans.manager.scan()

    orphans.stop_gracefully(process)(MsmpEndpoint(1, SECRET))  # e.g. "stop" typed elsewhere

    until(lambda: orphans.manager.info(server_id) is None)
    assert _run(orphans, server_id).stop_reason is StopReason.ORPHAN_STOPPED


def test_shutdown_leaves_orphans_open(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    process = orphans.crash_leaving(server_id)
    orphans.manager.scan()

    orphans.manager.shutdown()
    process.kill()
    process.wait(5)

    assert _run(orphans, server_id).stopped_at is None  # checked again next startup


def test_not_an_orphan(orphans: Orphans) -> None:
    with pytest.raises(ConflictError) as error:
        orphans.manager.force_stop("0" * 32)
    assert error.value.code == "server_not_orphaned"


# --------------------------------------------------------------------------- MSMP


def test_msmp_endpoint_from_server_properties(tmp_path: Path) -> None:
    assert msmp_endpoint(tmp_path) is None
    update_properties(
        tmp_path,
        {
            "management-server-enabled": "true",
            "management-server-host": "127.0.0.1",
            "management-server-port": "25598",
            "management-server-secret": SECRET,
        },
    )
    assert msmp_endpoint(tmp_path) == MsmpEndpoint(25598, SECRET)

    update_properties(tmp_path, {"management-server-host": "0.0.0.0"})  # noqa: S104 - a value under test
    assert msmp_endpoint(tmp_path) is None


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


@pytest.fixture
def fake_msmp() -> Iterator[FakeMsmp]:
    server = FakeMsmp()
    yield server
    server.close()


def test_msmp_stop_sends_the_stop_method(fake_msmp: FakeMsmp) -> None:
    msmp_stop(MsmpEndpoint(fake_msmp.port, SECRET))

    assert fake_msmp.methods == ["minecraft:server/stop"]


def test_msmp_with_a_wrong_secret(fake_msmp: FakeMsmp) -> None:
    with pytest.raises(UnavailableError) as error:
        msmp_stop(MsmpEndpoint(fake_msmp.port, "w" * 40))

    assert error.value.code == "msmp_unreachable"
    assert fake_msmp.methods == []


def test_msmp_error_answer() -> None:
    server = FakeMsmp(
        answer={"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "no"}}
    )
    try:
        with pytest.raises(UnavailableError):
            msmp_stop(MsmpEndpoint(server.port, SECRET))
    finally:
        server.close()


def test_msmp_nobody_listening() -> None:
    with pytest.raises(UnavailableError):
        msmp_stop(MsmpEndpoint(1, SECRET))


@pytest.mark.parametrize(
    ("command", "server"),
    [
        (["java.exe", "-Xmx2G", "-jar", "server.jar", "nogui"], True),
        (["java.exe", "-Xmx2G", "@libraries/net/neoforged/neoforge/26.3.0.118/win_args.txt"], True),
        (["java.exe", "@libraries/net/minecraftforge/forge/1.20.1-47.4.28/win_args.txt"], True),
        (["java.exe", "-jar", "forge-1.16.5-36.2.34.jar", "nogui"], True),
        (["java.exe", "-jar", "forge-1.12.2-14.23.5.2859.jar"], False),  # never launched
        (["java.exe", "-jar", "forge-installer.jar"], False),
        (["java.exe", "-jar", "other.jar"], False),
        (["java.exe", "@libraries/elsewhere/args.txt"], False),
    ],
)
def test_server_commands(command: list[str], server: bool) -> None:
    assert is_server_command(command) is server
