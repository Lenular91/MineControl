import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.services.player_lists import (
    MAX_LIST_BYTES,
    Ban,
    ListedPlayer,
    Operator,
    read_player_lists,
)
from minecontrol.services.server_properties import update_properties

ALEX = "853c80ef-3c37-49fd-aa49-938b674adae6"
STEVE = "8667ba71-b85a-4004-af54-457a9734eed7"


def _write(directory: Path, name: str, content: Any) -> None:
    text = content if isinstance(content, str) else json.dumps(content)
    (directory / name).write_text(text, encoding="utf-8")


def test_json_lists_of_recent_versions(tmp_path: Path) -> None:
    update_properties(tmp_path, {"white-list": "true"})
    _write(tmp_path, "whitelist.json", [{"uuid": ALEX, "name": "Alex"}])
    _write(
        tmp_path,
        "ops.json",
        [{"uuid": STEVE, "name": "Steve", "level": 4, "bypassesPlayerLimit": False}],
    )
    _write(
        tmp_path,
        "banned-players.json",
        [
            {
                "uuid": "1" * 32,
                "name": "Griefer",
                "created": "2026-12-05 10:00:00 +0100",
                "source": "Steve",
                "expires": "forever",
                "reason": "Destruction <b>du spawn</b>",
            }
        ],
    )
    _write(
        tmp_path,
        "banned-ips.json",
        [
            {
                "ip": "203.0.113.7",
                "created": "2026-12-05 10:00:00 +0100",
                "source": "Server",
                "expires": "2026-12-06 10:00:00 +0100",
                "reason": "Banned by an operator.",
            }
        ],
    )

    lists = read_player_lists(tmp_path)

    plus_one = timezone(timedelta(hours=1))
    assert lists.whitelist_enabled
    assert lists.whitelist == [ListedPlayer("Alex", ALEX)]
    assert lists.operators == [Operator("Steve", STEVE, 4)]
    assert lists.banned_players == [
        Ban(
            "Griefer",
            "1" * 32,
            "Destruction <b>du spawn</b>",
            "Steve",
            datetime(2026, 12, 5, 10, tzinfo=plus_one),
            None,
        )
    ]
    [ip] = lists.banned_ips
    assert ip.target == "203.0.113.7" and ip.expires == datetime(2026, 12, 6, 9, tzinfo=UTC)
    assert lists.unreadable == []


def test_text_lists_of_old_versions(tmp_path: Path) -> None:
    _write(tmp_path, "white-list.txt", "alex\n\nsteve\n")
    _write(tmp_path, "ops.txt", "steve\n")
    _write(
        tmp_path,
        "banned-players.txt",
        "# Updated 05/12/13 10:00 by Minecraft 1.5.2\n"
        "griefer|2013-12-05 10:00:00 +0100|Server|Forever|Grief\n"
        "bob\n",
    )
    _write(tmp_path, "banned-ips.txt", "# comment\n203.0.113.7|2013-12-05 10:00:00 +0100\n")

    lists = read_player_lists(tmp_path)

    assert not lists.whitelist_enabled  # no server.properties: off
    assert lists.whitelist == [ListedPlayer("alex", None), ListedPlayer("steve", None)]
    assert lists.operators == [Operator("steve", None, None)]
    assert [(ban.target, ban.reason, ban.source) for ban in lists.banned_players] == [
        ("griefer", "Grief", "Server"),
        ("bob", None, None),
    ]
    assert lists.banned_ips[0].target == "203.0.113.7"


def test_json_wins_over_text_and_missing_files_are_empty(tmp_path: Path) -> None:
    _write(tmp_path, "whitelist.json", [{"uuid": ALEX, "name": "Alex"}])
    _write(tmp_path, "white-list.txt", "ancien\n")

    lists = read_player_lists(tmp_path)

    assert lists.whitelist == [ListedPlayer("Alex", ALEX)]
    assert lists.operators == [] and lists.banned_players == [] and lists.banned_ips == []
    assert lists.unreadable == []


@pytest.mark.parametrize(
    "content", ["{not json", '{"name": "Alex"}', "\udcff", "x" * (MAX_LIST_BYTES + 1)]
)
def test_unreadable_files_are_reported_not_guessed(tmp_path: Path, content: str) -> None:
    if content == "\udcff":
        (tmp_path / "ops.json").write_bytes(b"\xff\xfe\x00")
    else:
        _write(tmp_path, "ops.json", content)
    _write(tmp_path, "whitelist.json", [{"uuid": ALEX, "name": "Alex"}])

    lists = read_player_lists(tmp_path)

    assert lists.operators == [] and lists.unreadable == ["ops.json"]
    assert lists.whitelist == [ListedPlayer("Alex", ALEX)]  # the others are still read


def test_malformed_entries_are_skipped(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "ops.json",
        [{"name": "Steve", "level": "4"}, {"uuid": ALEX}, "Alex", {"name": "", "level": 2}],
    )

    assert read_player_lists(tmp_path).operators == [Operator("Steve", None, None)]


# --------------------------------------------------------------------------- API


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    app: Any = client.app
    world.manager.console = app.state.console  # its listener counts the players
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def test_the_players_of_a_stopped_server(world: World) -> None:
    server_id = world.server()
    folder = world.folder(server_id)
    update_properties(folder, {"white-list": "true"})
    _write(folder, "whitelist.json", [{"uuid": ALEX, "name": "Alex"}])
    _write(folder, "banned-ips.json", "[broken")

    body = world.client.get(f"/api/v1/servers/{server_id}/players").json()

    assert body["server_id"] == server_id and not body["running"]
    assert body["online"] is None and body["whitelist_enabled"]
    assert body["whitelist"] == [{"name": "Alex", "uuid": ALEX}]
    assert body["operators"] == [] and body["banned_players"] == []
    assert body["banned_ips"] == [] and body["unreadable"] == ["banned-ips.json"]


def test_the_players_of_a_running_server(world: World) -> None:
    server_id = world.server()
    world.manager.start(server_id)
    until(lambda: any("Done" in line for line in world.manager.output(server_id)))
    world.manager.send_command(server_id, "fake-join Alex")
    until(lambda: any("Alex joined" in line for line in world.manager.output(server_id)))
    app: Any = world.client.app
    app.state.metrics.sample()

    body = world.client.get(f"/api/v1/servers/{server_id}/players").json()

    assert body["running"]
    assert body["online"] == {"source": "console", "online": 1, "names": ["Alex"]}


def test_unknown_server(world: World) -> None:
    response = world.client.get(f"/api/v1/servers/{'0' * 32}/players")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "server_not_found"
