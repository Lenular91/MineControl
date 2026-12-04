from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from minecontrol.db.database import Database
from minecontrol.db.models import Difficulty, EventLevel, GameMode, ServerRun, ServerSoftware
from minecontrol.services.events import EventService
from minecontrol.services.servers import NewServer, ServerService

UNKNOWN_ID = "0" * 32


def _database(client: TestClient) -> Database:
    database: Database = client.app.state.database  # type: ignore[attr-defined]
    return database


def _create(client: TestClient, name: str, port: int) -> str:
    with _database(client).session() as session:
        server = ServerService(session, system_memory_mb=16_384).create(
            NewServer(
                name=name,
                software=ServerSoftware.PAPER,
                minecraft_version="26.3",
                software_build=12,
                java_major=25,
                memory_min_mb=1024,
                memory_max_mb=2048,
                port=port,
                max_players=10,
                gamemode=GameMode.SURVIVAL,
                difficulty=Difficulty.HARD,
            )
        )
        return server.id


def _start(client: TestClient, server_id: str) -> None:
    with _database(client).session() as session:
        session.add(
            ServerRun(
                server_id=server_id,
                started_at=datetime(2026, 12, 4, 18, 0, tzinfo=UTC),
                pid=1234,
                process_created_at=1_780_000_000.0,
            )
        )
        session.commit()


# --------------------------------------------------------------------------- /servers


def test_servers_empty(client: TestClient) -> None:
    response = client.get("/api/v1/servers")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "running": 0}


def test_servers_list_with_running_count(client: TestClient) -> None:
    first = _create(client, "Survie", 25565)
    second = _create(client, "Créatif", 25566)
    _start(client, second)

    body = client.get("/api/v1/servers").json()

    assert (body["total"], body["running"]) == (2, 1)
    assert [(item["id"], item["running"]) for item in body["items"]] == [
        (first, False),
        (second, True),
    ]


def test_server_detail_fields_and_no_secret(client: TestClient) -> None:
    server_id = _create(client, "Survie", 25565)

    response = client.get(f"/api/v1/servers/{server_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Survie"
    assert body["software"] == "paper"
    assert body["software_build"] == 12
    assert body["difficulty"] == "hard"
    assert body["install_state"] == "pending"
    assert body["eula_accepted_at"] is None
    assert body["running"] is False
    assert body["created_at"].endswith("Z") or body["created_at"].endswith("+00:00")
    assert "msmp_secret" not in body


def test_server_not_found(client: TestClient) -> None:
    response = client.get(f"/api/v1/servers/{UNKNOWN_ID}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "server_not_found"


@pytest.mark.parametrize("server_id", ["abc", "G" * 32, "..%2F..%2Fsecret"])
def test_server_id_is_validated(client: TestClient, server_id: str) -> None:
    response = client.get(f"/api/v1/servers/{server_id}")

    assert response.status_code in (404, 422)
    assert response.json()["error"]["code"] in ("validation_error", "not_found")


# --------------------------------------------------------------------------- /events


def test_events_newest_first_with_limit(client: TestClient) -> None:
    server_id = _create(client, "Survie", 25565)
    with _database(client).session() as session:
        EventService(session).record(EventLevel.WARNING, "app.test", "Deuxième")
        session.commit()

    body = client.get("/api/v1/events", params={"limit": 1}).json()
    assert [item["message"] for item in body["items"]] == ["Deuxième"]

    all_events = client.get("/api/v1/events").json()["items"]
    assert [item["kind"] for item in all_events] == ["app.test", "server.created"]
    assert all_events[1]["server_id"] == server_id
    assert all_events[0]["level"] == "warning"


def test_events_filtered_by_server(client: TestClient) -> None:
    first = _create(client, "Survie", 25565)
    _create(client, "Créatif", 25566)

    items = client.get("/api/v1/events", params={"server_id": first}).json()["items"]

    assert [item["message"] for item in items] == ["Serveur « Survie » créé"]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"server_id": "nope"}])
def test_events_query_is_validated(client: TestClient, params: dict[str, int | str]) -> None:
    response = client.get("/api/v1/events", params=params)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


# --------------------------------------------------------------------------- error mapping


def test_service_errors_map_to_status_codes(client: TestClient) -> None:
    from fastapi import APIRouter

    from minecontrol.services.errors import ConflictError, RuleViolationError

    router = APIRouter()

    @router.get("/_conflict")
    def conflict() -> None:
        raise ConflictError("port_taken", "Another server already uses this port.")

    @router.get("/_rule")
    def rule() -> None:
        raise RuleViolationError("invalid_memory", "Bad memory.")

    client.app.include_router(router)  # type: ignore[attr-defined]

    conflict_response = client.get("/_conflict")
    assert conflict_response.status_code == 409
    assert conflict_response.json() == {
        "error": {
            "code": "port_taken",
            "message": "Another server already uses this port.",
            "details": [],
        }
    }
    assert client.get("/_rule").status_code == 422
