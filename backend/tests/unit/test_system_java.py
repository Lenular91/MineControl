"""The Java of the Linux packages, used where it is (ADR 0066)."""

import os
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_java_selection import install_fake_runtime

from minecontrol.core.system import JAVA_FILE
from minecontrol.services import java_runtimes
from minecontrol.services.errors import NotFoundError
from minecontrol.services.java_runtimes import RuntimeStore, only_root_writes

RUNTIME_ID = "system-java-25"


def package(jvm: Path, major: int = 25, version: str = "25.0.5.1", arch: str = "x86_64") -> Path:
    """What ``openjdk-<major>-jre-headless`` leaves in /usr/lib/jvm."""
    home = jvm / f"java-{major}-openjdk-amd64"
    (home / "bin").mkdir(parents=True, exist_ok=True)
    (home / "bin" / JAVA_FILE).write_bytes(b"ELF")
    (home / "release").write_text(
        f'IMPLEMENTOR="Debian"\nJAVA_VERSION="{version}"\nOS_ARCH="{arch}"\n', encoding="utf-8"
    )
    return home


@pytest.fixture
def jvm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "jvm"
    directory.mkdir()
    monkeypatch.setattr(java_runtimes, "only_root_writes", lambda path: True)
    monkeypatch.setattr(java_runtimes, "machine_architecture", lambda: "x64")
    return directory


@pytest.fixture
def store(tmp_path: Path, jvm: Path) -> RuntimeStore:
    return RuntimeStore(tmp_path / "runtimes", system_directory=jvm)


def test_used_where_it_is(store: RuntimeStore, jvm: Path) -> None:
    home = package(jvm)

    runtime = store.use_system(25)

    assert (runtime.id, runtime.major, runtime.version) == (RUNTIME_ID, 25, "25.0.5.1")
    assert runtime.system
    assert runtime.java_exe == home.resolve() / "bin" / JAVA_FILE
    assert store.list() == [runtime]
    assert store.use_system(25) == runtime  # asked twice


def test_follows_the_updates_of_the_system(store: RuntimeStore, jvm: Path) -> None:
    package(jvm)
    store.use_system(25)

    package(jvm, version="25.0.6")

    assert store.get(RUNTIME_ID).version == "25.0.6"


def test_disappears_with_its_package_and_comes_back(store: RuntimeStore, jvm: Path) -> None:
    home = package(jvm)
    store.use_system(25)

    shutil.rmtree(home)
    assert store.list() == []

    package(jvm)
    assert store.use_system(25).id == RUNTIME_ID


def test_removing_it_never_touches_the_system(store: RuntimeStore, jvm: Path) -> None:
    home = package(jvm)
    store.use_system(25)

    store.remove(RUNTIME_ID)

    assert store.list() == []
    assert (home / "bin" / JAVA_FILE).is_file()


@pytest.mark.parametrize("wanted", [21, 8])
def test_a_version_that_is_not_there(store: RuntimeStore, jvm: Path, wanted: int) -> None:
    package(jvm)
    with pytest.raises(NotFoundError) as error:
        store.use_system(wanted)
    assert error.value.code == "system_java_not_found"


def test_another_architecture_is_refused(store: RuntimeStore, jvm: Path) -> None:
    package(jvm, arch="aarch64")
    assert store.system_homes() == {}


def test_a_java_others_can_change_is_refused(
    store: RuntimeStore, jvm: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package(jvm)
    store.use_system(25)
    monkeypatch.setattr(java_runtimes, "only_root_writes", lambda path: path.name != JAVA_FILE)

    assert store.system_homes() == {}
    assert store.list() == []


def test_the_sheet_names_no_folder(store: RuntimeStore, jvm: Path) -> None:
    """Nothing in MineControl's data can lead servers to another program."""
    home = package(jvm)
    store.use_system(25)
    sheet = store.directory / RUNTIME_ID / java_runtimes.METADATA_FILE
    assert home.name not in sheet.read_text(encoding="utf-8")


def test_a_link_out_of_the_folder_is_ignored(store: RuntimeStore, jvm: Path) -> None:
    outside = package(jvm.parent / "elsewhere")
    try:
        (jvm / "java-25-openjdk-amd64").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("no right to create links on this Windows")
    assert store.system_homes() == {}


def test_no_system_java_on_windows(tmp_path: Path, jvm: Path) -> None:
    package(jvm)
    assert RuntimeStore(tmp_path / "runtimes", system_directory=None).system_homes() == {}


def test_the_newest_choice_wins(store: RuntimeStore, jvm: Path) -> None:
    """Chosen after a Temurin, or before: the last one the user asked for is used."""
    package(jvm)
    install_fake_runtime(store.directory, "temurin-25", 25, "2026-12-01T00:00:00+00:00")
    store.use_system(25)
    newest = max(store.list(), key=lambda runtime: runtime.installed_at)
    assert newest.id == RUNTIME_ID


@pytest.mark.skipif(os.name == "nt", reason="Linux owners and rights")
def test_only_root_writes(tmp_path: Path) -> None:
    assert only_root_writes(Path("/usr/lib"))
    mine = tmp_path / "java"
    mine.write_bytes(b"")
    mine.chmod(0o777)
    assert not only_root_writes(mine)
    assert not only_root_writes(tmp_path / "missing")


# --------------------------------------------------------------------------- API


@pytest.fixture
def api(client: TestClient, jvm: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    app: Any = client.app
    app.state.runtimes.system_directory = jvm

    class Down:
        def releases(self) -> object:
            from minecontrol.services.errors import UnavailableError

            raise UnavailableError("source_unavailable", "Adoptium is down.")

    from minecontrol.api.deps import get_adoptium

    app.dependency_overrides[get_adoptium] = Down
    for name in ("JAVA_HOME", "ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr("minecontrol.services.java_detection.registry_homes", list)
    return client


def test_api_uses_it_while_adoptium_is_down(api: TestClient, jvm: Path) -> None:
    home = package(jvm)
    before = api.get("/api/v1/java").json()
    assert before["adoptium_available"] is False
    [found] = [java for java in before["detected"] if java["path"] == str(home.resolve())]
    assert found["usable"] is True
    assert found["sources"] == ["system_packages"]

    response = api.post("/api/v1/java/system", json={"major": 25})

    assert response.status_code == 201, response.text
    assert response.json()["id"] == RUNTIME_ID
    after = api.get("/api/v1/java").json()
    assert [(item["id"], item["system"]) for item in after["runtimes"]] == [(RUNTIME_ID, True)]
    assert str(home.resolve()) not in [java["path"] for java in after["detected"]]
    event = api.get("/api/v1/events").json()["items"][0]
    assert event["message"] == "Java 25 de Linux utilisé par les serveurs (25.0.5.1)"


def test_api_without_it(api: TestClient) -> None:
    response = api.post("/api/v1/java/system", json={"major": 25})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "system_java_not_found"


def test_api_refuses_a_version_without_long_support(api: TestClient, jvm: Path) -> None:
    home = package(jvm, 24, "24.0.2")
    detected = api.get("/api/v1/java").json()["detected"]
    [found] = [java for java in detected if java["path"] == str(home.resolve())]
    assert found["usable"] is False
    response = api.post("/api/v1/java/system", json={"major": 24})
    assert response.json()["error"]["code"] == "java_not_lts"
