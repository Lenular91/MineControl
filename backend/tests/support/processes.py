"""Servers that run: a real process, which plays Minecraft (fake_minecraft.py)."""

import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from minecontrol.db.models import ServerRun
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.processes import LaunchSpec, ProcessManager, java_command
from support.java import install_fake_runtime
from support.servers import Setup, _create, _wait

FAKE = Path(__file__).parent.parent / "fake_minecraft.py"
TIMEOUT = 0.5


def fake_command(spec: LaunchSpec) -> list[str]:
    return [sys.executable, str(FAKE), *java_command(spec)[1:]]


class World:
    def __init__(self, client: TestClient, setup: Setup) -> None:
        self.client = client
        self.setup = setup
        app: Any = client.app
        self.runtimes_dir: Path = app.state.layout.runtimes_dir
        self.port_free = True
        self.memory_mb = 64_000
        self.manager = ProcessManager(
            setup.database,
            app.state.layout,
            app.state.runtimes,
            setup.cdn_client,
            lambda version_id: MojangCatalog(app.state.remote).version(version_id).version,
            system_memory_mb=10**6,
            stop_timeout=TIMEOUT,
            command=fake_command,
            available_memory_mb=lambda: self.memory_mb,
            port_check=lambda port: self.port_free,
        )
        app.state.processes = self.manager

    def server(self, *, java: bool = True, mode: str = "", **overrides: Any) -> str:
        if java and not (self.runtimes_dir / "temurin-25").exists():
            install_fake_runtime(self.runtimes_dir, "temurin-25", 25)
        body = {"accept_eula": True, **overrides}
        server_id: str = _create(self.client, **body).json()["id"]
        assert _wait(self.client, server_id)["phase"] == "done"
        if mode:
            (self.folder(server_id) / "fake-mode.txt").write_text(mode, encoding="utf-8")
        return server_id

    def folder(self, server_id: str) -> Path:
        return self.setup.servers_dir / server_id

    def runs(self, server_id: str) -> list[ServerRun]:
        with self.setup.database.session() as session:
            return list(session.scalars(select(ServerRun).where(ServerRun.server_id == server_id)))


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):  # left running on purpose
        managed.process.kill()
        managed.exited.wait(5)


def until(condition: Callable[[], object], timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.02)
