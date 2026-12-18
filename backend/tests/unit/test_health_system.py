import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import psutil
import pytest
from fastapi.testclient import TestClient

from minecontrol import __version__
from minecontrol.core.config import Settings
from minecontrol.services.system_info import SystemInfoService

# --------------------------------------------------------------------------- /health


def test_health_reports_ok_with_version_and_uptime(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == __version__
    assert body["uptime_seconds"] >= 0


def test_health_uptime_increases(client: TestClient) -> None:
    first = client.get("/api/v1/health").json()["uptime_seconds"]
    second = client.get("/api/v1/health").json()["uptime_seconds"]

    assert second >= first


# --------------------------------------------------------------------------- /system


def test_system_reports_real_machine_information(client: TestClient, settings: Settings) -> None:
    response = client.get("/api/v1/system")

    assert response.status_code == 200
    body = response.json()

    assert body["cpu"]["logical_cores"] == psutil.cpu_count(logical=True)
    assert 0 <= body["cpu"]["usage_percent"] <= 100

    memory = body["memory"]
    assert memory["total_bytes"] == psutil.virtual_memory().total
    assert 0 < memory["available_bytes"] <= memory["total_bytes"]
    assert 0 <= memory["usage_percent"] <= 100

    disk = body["data_disk"]
    assert disk["path"] == str(settings.data_dir)
    assert 0 < disk["free_bytes"] <= disk["total_bytes"]
    assert disk["used_bytes"] <= disk["total_bytes"]

    assert body["python_version"] == ".".join(map(str, sys.version_info[:3]))
    assert datetime.fromisoformat(body["collected_at"]).tzinfo is not None


@pytest.mark.skipif(sys.platform != "win32", reason="Windows target")
def test_system_reports_windows(client: TestClient) -> None:
    os_info = client.get("/api/v1/system").json()["os"]

    assert os_info["name"] == "Windows"
    assert os_info["version"].startswith("10.0.")


def test_unreadable_data_disk_is_reported_as_null(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_: str) -> None:
        raise OSError("drive is not ready")

    monkeypatch.setattr(psutil, "disk_usage", fail)

    snapshot = SystemInfoService(tmp_path).snapshot()

    assert snapshot.data_disk is None
    assert snapshot.memory.total_bytes > 0


class _CpuTimes(NamedTuple):
    user: float
    system: float
    idle: float


def test_cpu_usage_is_measured_since_previous_snapshot_across_threads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # psutil.cpu_percent() keeps one reference per thread, and routes run in a
    # thread pool: the service must keep its own reference instead.
    samples = iter([_CpuTimes(10, 0, 90), _CpuTimes(25, 5, 170), _CpuTimes(25, 5, 170)])
    monkeypatch.setattr(psutil, "cpu_times", lambda: next(samples))
    service = SystemInfoService(tmp_path)

    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(service.snapshot).result()
    second = service.snapshot()

    assert first.cpu.usage_percent == 20.0  # 20 busy out of 100 elapsed
    assert second.cpu.usage_percent == 0.0  # no time elapsed: nothing to measure


def test_unresolved_recovery_folders_stay_visible_until_reviewed(
    client: TestClient, settings: Settings
) -> None:
    servers = settings.data_dir / "servers"
    recovered = servers / (".recovery-" + "a" * 32)
    recovered.mkdir()
    (servers / ".recovery-unrelated").mkdir()
    (servers / (".recovery-" + "c" * 32)).touch()
    for _ in range(2):
        body = client.get("/api/v1/health").json()
        assert body["recovery_folders"] == 1
        assert body["source_profile"] is False
        assert str(servers) not in str(body)
    recovered.rename(servers / "reviewed")
    assert client.get("/api/v1/health").json()["recovery_folders"] == 0
