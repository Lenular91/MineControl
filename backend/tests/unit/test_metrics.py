import os
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.main import running_processes
from minecontrol.services.metrics import MetricsSampler, Target

NOW = datetime(2026, 12, 5, 12, tzinfo=UTC)
SERVER = "a" * 32


@pytest.fixture
def child() -> Iterator[subprocess.Popen[bytes]]:
    """A real process to measure, busy enough to use some CPU."""
    process = subprocess.Popen(
        [sys.executable, "-c", "import time\nwhile True: sum(range(10000)); time.sleep(0.001)"]
    )
    yield process
    process.kill()
    process.wait(5)


class Targets:
    def __init__(self) -> None:
        self.items: list[Target] = []

    def __call__(self) -> list[Target]:
        return list(self.items)

    def set(self, server_id: str, pid: int) -> None:
        self.items = [Target(server_id, pid, NOW)]


def _sampler(targets: Targets, **options: Any) -> MetricsSampler:
    return MetricsSampler(targets, cpu_count=2, clock=lambda: NOW, **options)


def test_measures_cpu_and_memory_of_a_process(child: subprocess.Popen[bytes]) -> None:
    targets = Targets()
    targets.set(SERVER, child.pid)
    sampler = _sampler(targets)

    sampler.sample()
    sampler.sample()

    first, second = sampler.history(SERVER)
    assert first.cpu_percent is None  # no interval yet
    assert second.cpu_percent is not None and 0 <= second.cpu_percent <= 100
    assert second.memory_bytes > 1_000_000 and second.at == NOW
    assert sampler.latest(SERVER) == second
    assert sampler.latest(SERVER, pid=child.pid) == second
    assert sampler.latest(SERVER, pid=child.pid + 1) is None  # another run


def test_the_history_is_bounded_and_reset_by_a_new_run(child: subprocess.Popen[bytes]) -> None:
    targets = Targets()
    targets.set(SERVER, child.pid)
    sampler = _sampler(targets, max_samples=3)
    for _ in range(5):
        sampler.sample()
    assert len(sampler.history(SERVER)) == 3

    targets.set(SERVER, os.getpid())  # the server was restarted: another process
    sampler.sample()

    [sample] = sampler.history(SERVER)
    assert sample.cpu_percent is None


def test_a_stopped_server_keeps_its_last_history(child: subprocess.Popen[bytes]) -> None:
    targets = Targets()
    targets.set(SERVER, child.pid)
    sampler = _sampler(targets)
    sampler.sample()
    child.kill()
    child.wait(5)
    targets.items = []

    sampler.sample()

    assert len(sampler.history(SERVER)) == 1
    sampler.forget(SERVER)
    assert sampler.history(SERVER) == [] and sampler.latest(SERVER) is None


def test_vanished_processes_and_failing_targets_are_skipped(
    child: subprocess.Popen[bytes],
) -> None:
    child.kill()
    child.wait(5)
    targets = Targets()
    targets.set(SERVER, child.pid)
    sampler = _sampler(targets)
    sampler.sample()
    assert sampler.history(SERVER) == []

    def broken() -> list[Target]:
        raise RuntimeError("boom")

    failing = MetricsSampler(broken)
    failing.sample()  # logged, not raised
    assert failing.history(SERVER) == []


def test_the_thread_samples_until_shut_down(child: subprocess.Popen[bytes]) -> None:
    targets = Targets()
    targets.set(SERVER, child.pid)
    sampler = _sampler(targets, interval=0.01)

    sampler.start()
    until(lambda: len(sampler.history(SERVER)) >= 3)
    sampler.shutdown()

    count = len(sampler.history(SERVER))
    sampler.sample()  # still usable by hand, but the thread is gone
    assert len(sampler.history(SERVER)) == count + 1


# --------------------------------------------------------------------------- wiring


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def test_running_servers_are_measured_and_deleted_ones_forgotten(world: World) -> None:
    app: Any = world.client.app
    server_id = world.server()
    world.manager.start(server_id)
    until(lambda: world.manager.info(server_id) is not None)

    [target] = running_processes(app)
    info = world.manager.info(server_id)
    assert info is not None and target == Target(server_id, info.pid, info.started_at)

    sampler: MetricsSampler = app.state.metrics
    sampler.sample()
    assert sampler.latest(server_id, pid=info.pid) is not None

    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)
    response = world.client.delete(f"/api/v1/servers/{server_id}", params={"confirm": "Survie"})
    assert response.status_code == 204
    assert sampler.history(server_id) == []
