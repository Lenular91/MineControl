from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_server_create_api import Setup, _create, _events, _wait

from minecontrol.db.models import Server, ServerRun
from minecontrol.db.types import utc_now
from minecontrol.services.server_management import ServerManagement


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def server(client: TestClient, setup: Setup) -> dict[str, Any]:
    created: dict[str, Any] = _create(client).json()
    _wait(client, created["id"])
    return created


def _properties(setup: Setup, server_id: str) -> str:
    return (setup.servers_dir / server_id / "server.properties").read_text(encoding="ascii")


def _start_run(setup: Setup, server_id: str) -> None:
    """An open run: the server counts as running."""
    with setup.database.session() as session:
        session.add(
            ServerRun(
                server_id=server_id,
                started_at=utc_now() - timedelta(minutes=1),
                pid=4242,
                process_created_at=1.0,
            )
        )
        session.commit()


# --------------------------------------------------------------------------- update


def test_update_rewrites_the_managed_properties(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    path = setup.servers_dir / server["id"] / "server.properties"
    path.write_text(path.read_text() + "level-seed=42\n", encoding="ascii")

    response = client.patch(
        f"/api/v1/servers/{server['id']}",
        json={"name": "Créatif", "port": 25580, "gamemode": "creative", "difficulty": "peaceful"},
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["port"], body["gamemode"]) == ("Créatif", 25580, "creative")
    properties = _properties(setup, server["id"])
    assert "server-port=25580" in properties
    assert "gamemode=1" in properties
    assert "difficulty=0" in properties
    assert "level-seed=42" in properties  # set by hand: kept
    assert _events(client)[0] == "server.updated"


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({"minecraft_version": "1.12.2"}, 422, "validation_error"),
        ({"memory_min_mb": 4096, "memory_max_mb": 1024}, 422, "invalid_memory"),
        ({"port": 80}, 422, "validation_error"),
        ({"name": " "}, 422, "invalid_name"),
    ],
)
def test_invalid_updates(
    client: TestClient, server: dict[str, Any], body: dict[str, Any], status: int, code: str
) -> None:
    response = client.patch(f"/api/v1/servers/{server['id']}", json=body)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_no_update_while_running(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    _start_run(setup, server["id"])

    response = client.patch(f"/api/v1/servers/{server['id']}", json={"max_players": 5})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "server_running"
    assert "max-players=20" in _properties(setup, server["id"])


def test_port_of_another_server(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    other = _create(client, name="Autre", port=25566).json()
    _wait(client, other["id"])

    response = client.patch(f"/api/v1/servers/{other['id']}", json={"port": 25565})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "port_taken"


# --------------------------------------------------------------------------- EULA


def test_accept_the_eula_later(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    eula = setup.servers_dir / server["id"] / "eula.txt"
    assert not eula.exists()

    response = client.post(f"/api/v1/servers/{server['id']}/eula", json={"accept": True})

    assert response.status_code == 200
    assert response.json()["eula_accepted_at"] is not None
    assert eula.read_text(encoding="ascii").splitlines()[-1] == "eula=true"


@pytest.mark.parametrize("body", [{}, {"accept": False}, {"accept": "yes"}])
def test_the_eula_needs_an_explicit_acceptance(
    client: TestClient, setup: Setup, server: dict[str, Any], body: dict[str, Any]
) -> None:
    response = client.post(f"/api/v1/servers/{server['id']}/eula", json=body)

    assert response.status_code == 422
    assert not (setup.servers_dir / server["id"] / "eula.txt").exists()


# --------------------------------------------------------------------------- delete


def test_delete_removes_the_folder(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    directory = setup.servers_dir / server["id"]
    (directory / "world").mkdir()

    response = client.delete(f"/api/v1/servers/{server['id']}", params={"confirm": "survie"})

    assert response.status_code == 204
    assert not directory.exists()
    assert list(setup.servers_dir.iterdir()) == []
    assert client.get(f"/api/v1/servers/{server['id']}").status_code == 404
    assert client.get(f"/api/v1/servers/{server['id']}/install").status_code == 404
    assert _events(client)[0] == "server.deleted"


@pytest.mark.parametrize("confirm", ["Survie entre amis", "", "Surv"])
def test_delete_needs_the_name(
    client: TestClient, setup: Setup, server: dict[str, Any], confirm: str
) -> None:
    response = client.delete(f"/api/v1/servers/{server['id']}", params={"confirm": confirm})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "confirmation_mismatch"
    assert (setup.servers_dir / server["id"] / "server.jar").exists()


def test_no_delete_while_running(client: TestClient, setup: Setup, server: dict[str, Any]) -> None:
    _start_run(setup, server["id"])

    response = client.delete(f"/api/v1/servers/{server['id']}", params={"confirm": "Survie"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "server_running"
    assert (setup.servers_dir / server["id"] / "server.jar").exists()


def test_files_in_use_keep_the_server(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked(source: Path, target: Path, *, replace: bool = False) -> None:
        raise PermissionError(32, "used by another process")

    monkeypatch.setattr("minecontrol.services.server_management.rename_with_retry", locked)

    response = client.delete(f"/api/v1/servers/{server['id']}", params={"confirm": "Survie"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "server_files_in_use"
    assert client.get(f"/api/v1/servers/{server['id']}").status_code == 200
    assert (setup.servers_dir / server["id"] / "server.jar").exists()


def test_a_failed_database_delete_puts_the_files_back(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: object, server_id: str, *, confirm_name: str) -> None:
        raise RuntimeError("database is locked")

    monkeypatch.setattr("minecontrol.services.servers.ServerService.delete", broken)

    with pytest.raises(RuntimeError):
        client.delete(f"/api/v1/servers/{server['id']}", params={"confirm": "Survie"})

    assert (setup.servers_dir / server["id"] / "server.jar").exists()
    assert [child.name for child in setup.servers_dir.iterdir()] == [server["id"]]


def test_unknown_server(client: TestClient, setup: Setup) -> None:
    unknown = "0" * 32
    assert client.patch(f"/api/v1/servers/{unknown}", json={}).status_code == 404
    assert client.post(f"/api/v1/servers/{unknown}/eula", json={"accept": True}).status_code == 404
    assert client.delete(f"/api/v1/servers/{unknown}", params={"confirm": "x"}).status_code == 404


def test_interrupted_deletions_are_cleaned_at_startup(tmp_path: Path) -> None:
    (tmp_path / ".trash-abc" / "world").mkdir(parents=True)
    (tmp_path / "keep").mkdir()

    ServerManagement.cleanup(tmp_path)

    assert [child.name for child in tmp_path.iterdir()] == ["keep"]


def test_nothing_changes_during_an_installation(
    client: TestClient, setup: Setup, server: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "minecontrol.services.server_installs.ServerInstaller.is_installing",
        lambda self, server_id: True,
    )

    patched = client.patch(f"/api/v1/servers/{server['id']}", json={"max_players": 5})
    deleted = client.delete(f"/api/v1/servers/{server['id']}", params={"confirm": "Survie"})

    for response in (patched, deleted):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "install_running"
    assert (setup.servers_dir / server["id"] / "server.jar").exists()


# --------------------------------------------------------------------------- reliability

RELIABILITY = {"restart_on_crash": True, "daily_restart_time": "04:30", "start_with_app": True}


def test_reliability_is_off_until_turned_on(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    assert server["reliability"] == {
        "restart_on_crash": False,
        "daily_restart_time": None,
        "start_with_app": False,
    }

    response = client.put(f"/api/v1/servers/{server['id']}/reliability", json=RELIABILITY)

    assert response.status_code == 200
    assert response.json()["reliability"] == RELIABILITY
    assert client.get(f"/api/v1/servers/{server['id']}").json()["reliability"] == RELIABILITY
    with setup.database.session() as session:
        stored = session.get(Server, server["id"])
        assert stored is not None
        assert stored.daily_restart_minute == 4 * 60 + 30
    assert "server.reliability_changed" in _events(client)


def test_reliability_changes_while_the_server_runs(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    _start_run(setup, server["id"])

    response = client.put(f"/api/v1/servers/{server['id']}/reliability", json=RELIABILITY)

    assert response.status_code == 200


def test_the_same_reliability_records_nothing(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    url = f"/api/v1/servers/{server['id']}/reliability"
    client.put(url, json=RELIABILITY)
    client.put(url, json=RELIABILITY)

    assert _events(client).count("server.reliability_changed") == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"daily_restart_time": "24:00"},
        {"daily_restart_time": "4:30"},
        {"daily_restart_time": "04:60"},
        {"daily_restart_time": "04:30:00"},
        {"restart_on_crash": "maybe"},
        {"extra": True},
    ],
)
def test_invalid_reliability(
    client: TestClient, setup: Setup, server: dict[str, Any], changes: dict[str, Any]
) -> None:
    response = client.put(
        f"/api/v1/servers/{server['id']}/reliability", json={**RELIABILITY, **changes}
    )

    assert response.status_code == 422


def test_all_three_settings_are_required(
    client: TestClient, setup: Setup, server: dict[str, Any]
) -> None:
    response = client.put(
        f"/api/v1/servers/{server['id']}/reliability", json={"restart_on_crash": True}
    )

    assert response.status_code == 422


def test_reliability_of_an_unknown_server(client: TestClient, setup: Setup) -> None:
    response = client.put(f"/api/v1/servers/{'f' * 32}/reliability", json=RELIABILITY)

    assert response.status_code == 404
