from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_orphans import Orphans
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.player_actions import PlayerAction, build_command

# --------------------------------------------------------------------------- commands


@pytest.mark.parametrize(
    ("action", "target", "reason", "command"),
    [
        (PlayerAction.WHITELIST_ADD, "Alex", None, "whitelist add Alex"),
        (PlayerAction.WHITELIST_REMOVE, " Alex ", None, "whitelist remove Alex"),
        (PlayerAction.WHITELIST_ON, None, None, "whitelist on"),
        (PlayerAction.WHITELIST_OFF, "", " ", "whitelist off"),
        (PlayerAction.OP, "Steve_42", None, "op Steve_42"),
        (PlayerAction.DEOP, "Steve_42", None, "deop Steve_42"),
        (PlayerAction.BAN, "Griefer", "Destruction du spawn", "ban Griefer Destruction du spawn"),
        (PlayerAction.BAN, "Griefer", None, "ban Griefer"),
        (PlayerAction.PARDON, "Griefer", None, "pardon Griefer"),
        (PlayerAction.BAN_IP, "203.0.113.7", "Spam", "ban-ip 203.0.113.7 Spam"),
        (PlayerAction.PARDON_IP, "203.0.113.7", None, "pardon-ip 203.0.113.7"),
        (PlayerAction.KICK, "Alex", "AFK", "kick Alex AFK"),
    ],
)
def test_commands(
    action: PlayerAction, target: str | None, reason: str | None, command: str
) -> None:
    assert build_command(action, target, reason) == command


@pytest.mark.parametrize(
    ("action", "target", "reason", "code"),
    [
        (PlayerAction.OP, None, None, "invalid_player_name"),
        (PlayerAction.OP, "Alex Steve", None, "invalid_player_name"),  # two commands' worth
        (PlayerAction.OP, "@a", None, "invalid_player_name"),  # no selectors
        (PlayerAction.OP, "a" * 17, None, "invalid_player_name"),
        (PlayerAction.BAN, "Alex\nop Bob", None, "invalid_player_name"),
        (PlayerAction.BAN_IP, "Alex", None, "invalid_ip_address"),
        (PlayerAction.BAN_IP, "::1", None, "invalid_ip_address"),  # Minecraft: IPv4 only
        (PlayerAction.PARDON_IP, "203.0.113.07", None, "invalid_ip_address"),
        (PlayerAction.BAN, "Alex", "one\nop Bob", "invalid_reason"),
        (PlayerAction.KICK, "Alex", "x" * 201, "invalid_reason"),
        (PlayerAction.OP, "Alex", "why", "invalid_player_action"),
        (PlayerAction.WHITELIST_ON, "Alex", None, "invalid_player_action"),
    ],
)
def test_invalid_parts_are_refused(
    action: PlayerAction, target: str | None, reason: str | None, code: str
) -> None:
    with pytest.raises(RuleViolationError) as caught:
        build_command(action, target, reason)
    assert caught.value.code == code


# --------------------------------------------------------------------------- API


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


@pytest.fixture
def world(orphans: Orphans) -> World:
    return orphans.world


def _running(world: World) -> str:
    server_id = world.server()
    world.manager.start(server_id)
    until(lambda: any("Done" in line for line in world.manager.output(server_id)))
    return server_id


def _act(world: World, server_id: str, **body: Any) -> Any:
    return world.client.post(f"/api/v1/servers/{server_id}/players/actions", json=body)


def _events(world: World, server_id: str) -> list[str]:
    response = world.client.get("/api/v1/events", params={"server_id": server_id})
    return [event["message"] for event in response.json()["items"]]


def test_changes_are_sent_then_read_back(world: World) -> None:
    server_id = _running(world)

    added = _act(world, server_id, action="whitelist_add", target="Alex")
    on = _act(world, server_id, action="whitelist_on")
    op = _act(world, server_id, action="op", target="Steve")
    ban = _act(world, server_id, action="ban", target="Griefer", reason="Grief du spawn")
    ip = _act(world, server_id, action="ban_ip", target="203.0.113.7")

    assert added.status_code == 200
    assert added.json()["command"] == "whitelist add Alex" and added.json()["applied"]
    assert added.json()["players"]["whitelist"] == [{"name": "Alex", "uuid": None}]
    assert on.json()["applied"] and on.json()["players"]["whitelist_enabled"]
    assert [o["name"] for o in op.json()["players"]["operators"]] == ["Steve"]
    [banned] = ban.json()["players"]["banned_players"]
    assert banned["target"] == "Griefer" and banned["reason"] == "Grief du spawn"
    players = ip.json()["players"]
    assert ip.json()["applied"] and players["banned_ips"][0]["target"] == "203.0.113.7"
    assert players["running"] and players["whitelist"] == [{"name": "Alex", "uuid": None}]

    output = world.manager.output(server_id)
    assert "> ban Griefer Grief du spawn" in output  # echoed in the console
    history = world.client.get(f"/api/v1/servers/{server_id}/console/commands").json()
    assert history["items"] == []  # not the user's typing
    assert "« Griefer » banni (« Survie »)" in _events(world, server_id)


def test_and_undone(world: World) -> None:
    server_id = _running(world)
    for action in ("whitelist_add", "op", "ban"):
        _act(world, server_id, action=action, target="Alex")
    _act(world, server_id, action="ban_ip", target="203.0.113.7")

    for action in ("whitelist_remove", "deop", "pardon"):
        assert _act(world, server_id, action=action, target="alex").json()["applied"]
    last = _act(world, server_id, action="pardon_ip", target="203.0.113.7").json()

    players = last["players"]
    assert last["applied"] and players["whitelist"] == [] and players["operators"] == []
    assert players["banned_players"] == [] and players["banned_ips"] == []
    off = _act(world, server_id, action="whitelist_off").json()
    assert off["applied"] and not off["players"]["whitelist_enabled"]


def test_a_change_minecraft_refused_is_only_sent(world: World) -> None:
    server_id = _running(world)

    response = _act(world, server_id, action="whitelist_add", target="Nobody")

    assert response.status_code == 200 and not response.json()["applied"]
    assert "Ajout de « Nobody » à la whitelist demandé (« Survie »)" in _events(world, server_id)


def test_a_kick_is_only_sent(world: World) -> None:
    server_id = _running(world)
    world.manager.send_command(server_id, "fake-join Alex")

    response = _act(world, server_id, action="kick", target="Alex", reason="AFK")

    assert response.json()["command"] == "kick Alex AFK" and not response.json()["applied"]
    until(lambda: "[Server thread/INFO]: Kicked Alex: AFK" in world.manager.output(server_id))


def test_invalid_requests(world: World) -> None:
    server_id = _running(world)

    name = _act(world, server_id, action="op", target="op Bob")
    unknown = _act(world, server_id, action="delete_world")

    assert name.status_code == 422 and name.json()["error"]["code"] == "invalid_player_name"
    assert unknown.status_code == 422
    assert not any("op Bob" in line for line in world.manager.output(server_id))


def test_only_a_running_server(world: World) -> None:
    server_id = world.server()

    stopped = _act(world, server_id, action="op", target="Alex")
    missing = _act(world, "0" * 32, action="op", target="Alex")

    assert stopped.status_code == 409 and stopped.json()["error"]["code"] == "server_not_running"
    assert missing.status_code == 404


def test_not_while_starting(world: World) -> None:
    server_id = world.server(mode="slow")
    world.manager.start(server_id)

    response = _act(world, server_id, action="op", target="Alex")

    assert response.status_code == 409 and response.json()["error"]["code"] == "server_not_running"


def test_not_an_orphan(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    orphans.crash_leaving(server_id)
    orphans.manager.scan()

    response = _act(orphans.world, server_id, action="op", target="Alex")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "console_unavailable"
