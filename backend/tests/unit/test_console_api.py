from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_orphans import Orphans
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.db.models import ConsoleCommand, StopReason
from minecontrol.services.console_commands import HISTORY_LIMIT, is_stop, normalize
from minecontrol.services.errors import RuleViolationError

MISSING = "0" * 32


@pytest.fixture
def orphans(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Orphans]:
    orphans = Orphans(World(client, Setup(client, tmp_path, monkeypatch)))
    app: Any = client.app
    app.state.orphans = orphans.manager
    yield orphans
    world = orphans.world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)
    orphans.manager.shutdown()
    for process in orphans.processes:
        if process.poll() is None:
            process.kill()
        process.wait(5)
        for pipe in (process.stdin, process.stdout):
            if pipe is not None:
                pipe.close()


def _running(world: World) -> str:
    server_id = world.server()
    world.manager.start(server_id)
    until(lambda: any("Done" in line for line in world.manager.output(server_id)))
    return server_id


def _send(client: TestClient, server_id: str, command: str) -> Any:
    return client.post(f"/api/v1/servers/{server_id}/console/commands", json={"command": command})


def _history(client: TestClient, server_id: str) -> list[str]:
    body = client.get(f"/api/v1/servers/{server_id}/console/commands").json()
    return [item["command"] for item in body["items"]]


def _error(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


# --------------------------------------------------------------------------- validation


@pytest.mark.parametrize(
    ("typed", "sent"),
    [("say bonjour", "say bonjour"), ("  /time set day ", "time set day"), ("/ list", "list")],
)
def test_normalize(typed: str, sent: str) -> None:
    assert normalize(typed) == sent


@pytest.mark.parametrize(
    "typed", ["", "   ", "/", "say a\nstop", "say a\rb", "say \x1b[31m", "x" * 1001, "say a\u2028b"]
)
def test_invalid_commands(typed: str) -> None:
    with pytest.raises(RuleViolationError) as error:
        normalize(typed)
    assert error.value.code == "invalid_command"


def test_stop_commands() -> None:
    assert is_stop("stop") and is_stop("STOP") and is_stop("minecraft:stop") and is_stop("end")
    assert not is_stop("stopsound @a") and not is_stop("say stop")


# --------------------------------------------------------------------------- API


def test_a_command_reaches_the_server_and_is_kept(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = _running(world)

    response = _send(client, server_id, "/say Bonjour é ✓")

    assert response.status_code == 200
    body = response.json()
    assert body["command"]["command"] == "say Bonjour é ✓" and not body["stopping"]
    assert body["server"]["status"] == "running"
    until(
        lambda: "[Server thread/INFO]: Received: say Bonjour é ✓" in world.manager.output(server_id)
    )
    assert "> say Bonjour é ✓" in world.manager.output(server_id)  # echoed in the console
    assert _history(client, server_id) == ["say Bonjour é ✓"]


def test_stop_typed_in_the_console_is_a_normal_stop(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = _running(world)

    response = _send(client, server_id, "STOP")

    assert response.status_code == 200
    body = response.json()
    assert body["stopping"] and body["server"]["status"] in ("stopping", "stopped")
    until(lambda: world.manager.info(server_id) is None)
    [run] = world.runs(server_id)
    assert run.stop_reason is StopReason.REQUESTED
    assert _history(client, server_id) == ["STOP"]


def test_history_keeps_the_last_commands_oldest_first(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = _running(world)

    for index in range(HISTORY_LIMIT + 5):
        assert _send(client, server_id, f"say {index}").status_code == 200

    history = _history(client, server_id)
    assert len(history) == HISTORY_LIMIT
    assert history[0] == "say 5" and history[-1] == f"say {HISTORY_LIMIT + 4}"


def test_history_is_deleted_with_the_server(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = _running(world)
    _send(client, server_id, "say adieu")
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    assert (
        client.delete(f"/api/v1/servers/{server_id}", params={"confirm": "Survie"}).status_code
        == 204
    )

    with world.setup.database.session() as session:
        assert list(session.scalars(select(ConsoleCommand))) == []


def test_commands_need_a_running_server(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()

    response = _send(client, server_id, "say personne")

    assert response.status_code == 409 and _error(response) == "server_not_running"
    assert _history(client, server_id) == []


def test_no_command_while_stopping(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server(mode="ignore-stop")
    world.manager.start(server_id)
    world.manager.stop(server_id)

    response = _send(client, server_id, "say trop tard")

    assert response.status_code == 409 and _error(response) == "server_stopping"


def test_an_orphan_has_no_console(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()
    orphans.crash_leaving(server_id)
    orphans.manager.scan()

    response = _send(client, server_id, "say allo")

    assert response.status_code == 409 and _error(response) == "console_unavailable"


def test_invalid_command_and_unknown_server(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = _running(world)

    invalid = _send(client, server_id, "say a\nop moi")
    assert invalid.status_code == 422 and _error(invalid) == "invalid_command"
    too_long = _send(client, server_id, "x" * 2000)
    assert too_long.status_code == 422
    assert _history(client, server_id) == []

    for response in (
        _send(client, MISSING, "list"),
        client.get(f"/api/v1/servers/{MISSING}/console/commands"),
    ):
        assert response.status_code == 404 and _error(response) == "server_not_found"


def test_difficulty_changes_without_a_restart(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = _running(world)

    response = client.put(f"/api/v1/servers/{server_id}/difficulty", json={"difficulty": "hard"})

    assert response.status_code == 200
    assert response.json()["difficulty"] == "hard"
    until(
        lambda: (
            "[Server thread/INFO]: Received: minecraft:difficulty hard"
            in world.manager.output(server_id)
        )
    )
    assert _history(client, server_id) == []  # not typed by the user


def test_difficulty_of_a_stopped_server_is_kept_for_its_start(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()

    response = client.put(f"/api/v1/servers/{server_id}/difficulty", json={"difficulty": "easy"})

    assert response.status_code == 200
    assert client.get(f"/api/v1/servers/{server_id}").json()["difficulty"] == "easy"
    bad = client.put(f"/api/v1/servers/{server_id}/difficulty", json={"difficulty": "extreme"})
    assert bad.status_code == 422
