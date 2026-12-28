"""Nobody breaks the map of a Fallen Kingdom before the game (ADR 0078)."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from test_fallen_kingdom import TEAMS, Game, game  # noqa: F401 - a fixture
from test_fk_titles import _login

from minecontrol.services.fk_console import COUNTDOWN
from minecontrol.services.lifecycle import ServerStatus

OPEN = "minecraft:gamemode survival @a[gamemode=adventure]"


def _shut(name: str) -> str:
    return f"minecraft:gamemode adventure {name}"


def _waiting(game: Game) -> str:  # noqa: F811
    server_id = game.server()
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.save_file(server_id, "BEFORE_STARTING", 0)
    game.run(server_id)
    game.online = ["Alice", "maitre", "Bob"]
    return server_id


def _later(game: Game, delay: timedelta) -> None:  # noqa: F811
    clock = game.tracker._clock
    game.tracker._clock = lambda: clock() + delay


def test_who_comes_before_the_game_can_break_nothing(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    _login(game, server_id, "Alice")
    assert game.modes == [_shut("Alice")]


def test_the_master_keeps_their_mode(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    _login(game, server_id, "maitre")
    assert game.modes == []
    game.service.watch_maps()
    assert game.modes == [_shut("Alice"), _shut("Bob")], "those already there"


def test_a_server_that_never_saved_a_game_is_protected_too(game: Game) -> None:  # noqa: F811
    server_id = game.server()
    game.run(server_id)
    _login(game, server_id, "Alice")
    assert game.modes == [_shut("Alice")]


def test_an_unreadable_save_changes_nothing(game: Game) -> None:  # noqa: F811
    """A game may well be running."""
    server_id = _waiting(game)
    save = game.servers_dir / server_id / "plugins" / "FallenKingdom" / "save.yml"
    save.write_bytes(b"\xff\xff")
    _login(game, server_id, "Alice")
    assert game.modes == []


def test_the_players_may_break_once_the_game_runs(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    game.service.watch_maps()
    assert game.modes == [_shut("Alice"), _shut("Bob")]
    game.modes.clear()
    game.tracker.launch(server_id, game.tracker._clock())
    game.service.watch_maps()
    assert game.modes == [], "the countdown"
    _later(game, COUNTDOWN)
    game.service.watch_maps()
    game.service.watch_maps()
    assert game.modes == [OPEN], "told once"


def test_a_late_player_is_freed_in_a_running_game(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    game.save_file(server_id, "STARTED", 2)
    _login(game, server_id, "Alice")
    assert game.modes == [OPEN]


def test_a_stopped_game_protects_the_map_again(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    game.save_file(server_id, "STARTED", 2)
    game.service.watch_maps()
    game.modes.clear()
    game.tracker.stopped(server_id)
    game.service.watch_maps()
    assert game.modes == [_shut("Alice"), _shut("Bob")]


def test_a_paused_game_is_left_to_the_plugin(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    game.save_file(server_id, "PAUSE", 2)
    game.service.watch_maps()
    _login(game, server_id, "Alice")
    assert game.modes == []


def test_the_protection_can_be_taken_off(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    assert game.service.view(server_id).guarded is True, "on from the start"
    game.service.guard(server_id, enabled=False)
    assert game.service.view(server_id).guarded is False
    assert game.modes == [OPEN]
    _login(game, server_id, "Alice")
    game.service.watch_maps()
    assert game.modes == [OPEN]
    game.service.guard(server_id, enabled=True)
    assert game.modes[1:] == [_shut("Alice"), _shut("Bob")]


def test_it_can_be_chosen_while_the_server_is_stopped(game: Game) -> None:  # noqa: F811
    server_id = game.server()
    game.service.guard(server_id, enabled=False)
    assert game.service.view(server_id).guarded is False
    assert game.modes == []


@pytest.mark.parametrize("version", ["1.8.8", "1.12.2"])
def test_the_old_orders_before_1_13(game: Game, version: str) -> None:  # noqa: F811
    server_id = game.server(version=version)
    game.run(server_id)
    _login(game, server_id, "Alice")
    game.save_file(server_id, "STARTED", 1)
    _login(game, server_id, "Alice")
    assert game.modes == ["minecraft:gamemode 2 Alice", "minecraft:gamemode 0 @a[m=2]"]


def test_a_stopped_server_is_not_watched(game: Game) -> None:  # noqa: F811
    server_id = _waiting(game)
    game.statuses[server_id] = ServerStatus.STOPPED
    game.tracker.end(server_id)
    game.service.watch_maps()
    assert game.modes == []


def test_the_api_changes_it(game: Game, client: TestClient) -> None:  # noqa: F811
    server_id = game.server()
    answer = client.put(f"/api/v1/servers/{server_id}/fk/guard", json={"enabled": False})
    assert answer.status_code == 200
    assert answer.json()["guarded"] is False
    refused = client.put(f"/api/v1/servers/{server_id}/fk/guard", json={"enabled": "no"})
    assert refused.status_code == 422
