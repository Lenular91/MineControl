import time
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_adoptium import Adoptium
from test_java_runtimes import GitHub, _jre, _package

from minecontrol.services.adoptium import SYSTEM, AdoptiumCatalog
from minecontrol.services.java_detection import DetectedJava, DetectionSource
from minecontrol.services.java_installs import JavaInstaller
from minecontrol.services.java_runtimes import RuntimeStore
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

RUNTIME_ID = "temurin-jdk-21.0.13.1_2-x64"


class FakeDetector:
    def __init__(self, **_: object) -> None:
        pass

    def detect(self) -> list[DetectedJava]:
        return [
            DetectedJava(
                home=Path("C:/Program Files/Java/jre1.8.0_513"),
                version="1.8.0_513",
                major=8,
                vendor=None,
                architecture="amd64",
                sources=frozenset({DetectionSource.REGISTRY, DetectionSource.PROGRAM_FILES}),
            )
        ]


class Setup:
    def __init__(self, client: TestClient, tmp_path: Path) -> None:
        self.adoptium = Adoptium()
        self.body = _jre()
        for asset in [asset for assets in self.adoptium.assets.values() for asset in assets]:
            asset["binary"]["os"] = SYSTEM  # the API asks for this machine's
        self.github = GitHub(self.body)
        app: Any = client.app
        remote = RemoteJson(
            build_http_client(transport=httpx2.MockTransport(self.adoptium)),
            JsonCache(tmp_path / "java-cache"),
        )
        app.state.remote = remote
        self.store: RuntimeStore = app.state.runtimes
        app.state.java_installer = JavaInstaller(
            self.store,
            build_http_client(transport=httpx2.MockTransport(self.github)),
            lambda major: _package(self.body),
            on_installed=app.state.java_installer.on_installed,
        )
        self.catalog = AdoptiumCatalog(remote, "x64")


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    monkeypatch.setattr("minecontrol.api.v1.java.JavaDetector", FakeDetector)
    return Setup(client, tmp_path)


def _wait(client: TestClient, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 10
    while True:
        job: dict[str, Any] = client.get(f"/api/v1/java/installs/{job_id}").json()
        if job["phase"] in {"done", "failed", "cancelled"}:
            return job
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_overview_before_any_install(client: TestClient, setup: Setup) -> None:
    body = client.get("/api/v1/java").json()

    assert body["runtimes"] == []
    assert body["adoptium_available"] is True
    assert [(item["major"], item["version"], item["installed"]) for item in body["available"]] == [
        (8, None, False),  # the fake publishes no Java 8 JRE
        (11, None, False),
        (17, None, False),
        (21, "21.0.13.1+2-LTS", False),
        (25, "25.0.5.1+2-LTS", False),
    ]
    assert body["detected"] == [
        {
            "path": str(Path("C:/Program Files/Java/jre1.8.0_513")),
            "version": "1.8.0_513",
            "major": 8,
            "vendor": None,
            "architecture": "amd64",
            "sources": ["program_files", "registry"],
            "usable": False,
        }
    ]
    assert body["installs"] == []


def test_install_runtime_end_to_end(client: TestClient, setup: Setup) -> None:
    response = client.post("/api/v1/java/installs", json={"major": 21})

    assert response.status_code == 202
    job = _wait(client, response.json()["id"])
    assert job["phase"] == "done"
    assert job["runtime_id"] == RUNTIME_ID
    assert job["downloaded_bytes"] == job["total_bytes"] == len(setup.body)

    overview = client.get("/api/v1/java").json()
    assert [runtime["id"] for runtime in overview["runtimes"]] == [RUNTIME_ID]
    assert next(item for item in overview["available"] if item["major"] == 21)["installed"]
    assert overview["installs"][0]["id"] == job["id"]

    events = client.get("/api/v1/events").json()["items"]
    assert events[0]["kind"] == "java.installed"
    assert events[0]["message"] == "Java 21 installé (21.0.13.1+2-LTS)"


@pytest.mark.parametrize(("major", "status"), [(16, 422), (12, 422), (7, 422), (100, 422)])
def test_only_lts_versions_can_be_installed(
    client: TestClient, setup: Setup, major: int, status: int
) -> None:
    response = client.post("/api/v1/java/installs", json={"major": major})

    assert response.status_code == status
    assert response.json()["error"]["code"] in {"java_not_lts", "validation_error"}


def test_cancel_an_install(client: TestClient, setup: Setup) -> None:
    import threading

    setup.github.gate = threading.Event()
    job = client.post("/api/v1/java/installs", json={"major": 21}).json()

    cancelled = client.delete(f"/api/v1/java/installs/{job['id']}")
    setup.github.gate.set()

    assert cancelled.status_code == 200
    assert _wait(client, job["id"])["phase"] == "cancelled"
    assert client.get("/api/v1/java").json()["runtimes"] == []


def test_unknown_install(client: TestClient, setup: Setup) -> None:
    response = client.get(f"/api/v1/java/installs/{'0' * 32}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "install_not_found"


def test_remove_requires_confirmation(client: TestClient, setup: Setup) -> None:
    _wait(client, client.post("/api/v1/java/installs", json={"major": 21}).json()["id"])

    refused = client.delete(f"/api/v1/java/runtimes/{RUNTIME_ID}", params={"confirm": "oops"})
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "confirmation_mismatch"

    removed = client.delete(f"/api/v1/java/runtimes/{RUNTIME_ID}", params={"confirm": RUNTIME_ID})
    assert removed.status_code == 204
    assert client.get("/api/v1/java").json()["runtimes"] == []
    assert client.get("/api/v1/events").json()["items"][0]["kind"] == "java.removed"


@pytest.mark.parametrize(
    ("runtime_id", "status"),
    [("missing", 404), ("..%2F..%2Fx", 404), ("UPPER", 422)],
)
def test_remove_unknown_runtime(
    client: TestClient, setup: Setup, runtime_id: str, status: int
) -> None:
    response = client.delete(f"/api/v1/java/runtimes/{runtime_id}", params={"confirm": runtime_id})

    assert response.status_code == status


def test_remove_without_confirm_is_invalid(client: TestClient, setup: Setup) -> None:
    assert client.delete(f"/api/v1/java/runtimes/{RUNTIME_ID}").status_code == 422


def test_adoptium_unreachable(client: TestClient, setup: Setup) -> None:
    setup.adoptium.online = False

    body = client.get("/api/v1/java").json()

    assert body["adoptium_available"] is False
    assert body["available"] == []
