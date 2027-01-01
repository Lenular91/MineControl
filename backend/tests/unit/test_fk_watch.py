"""Coordinates come only from the active run. The caller never chooses who moves."""

import pytest
from fastapi.testclient import TestClient

from minecontrol.db.models import Server
from minecontrol.services.errors import ConflictError, NotFoundError
from minecontrol.services.fk_watch import QUERIES, FkOnlinePlayer, PlayerLocation, Sample
from support.fallen_kingdom import Game
from support.fallen_kingdom import game as game

ALEX = "[12:34:56 INFO]: Alex has the following entity data: "
STEVE = "[12:34:56] [Server thread/INFO]: Steve has the following entity data: "


def test_locations_are_opt_in_shared_and_cleared_on_restart(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.online = ["Steve", "Alex"]
    assert game.service.roster(sid, locate=False).players == [
        FkOnlinePlayer("Steve", None),
        FkOnlinePlayer("Alex", None),
    ]
    assert not game.sent

    def reply(command: str) -> str:
        if command == QUERIES[0]:
            game.tracker.line(sid, STEVE + '"minecraft:the_nether"')
            return ALEX + '"minecraft:overworld"'
        game.tracker.line(sid, ALEX + "[-0.4d, 70.0d, 2.45E2d]")
        return STEVE + "[12.0d, 65.5d, -10.0d]"

    game.reply = reply
    roster = game.service.roster(sid, locate=True)
    assert roster.players == [
        FkOnlinePlayer("Steve", PlayerLocation("minecraft:the_nether", 12, 65, -10)),
        FkOnlinePlayer("Alex", PlayerLocation("minecraft:overworld", -1, 70, 245)),
    ]
    game.online = ["Alex"]
    assert game.service.roster(sid, locate=True).players == roster.players[1:]
    assert game.sent == list(QUERIES)
    game.tracker.end(sid)
    game.run(sid)
    game.service.roster(sid, locate=True)
    assert game.sent == list(QUERIES) * 2


def test_no_guess_from_chat_invalid_data_or_missing_dimension() -> None:
    batch = Sample(["Steve", "Alex"])
    for line in [
        ALEX + "[1d, 2d, 3d]",
        '[12:34:56 INFO]: <Bob> Alex has the following entity data: "minecraft:overworld"',
        STEVE + '"minecraft:the_end"',
        STEVE + "[1e999d, 2d, 3d]",
        STEVE + "[1d, 2d, 3d] trailing",
        STEVE + "[1d, 2d, NaNd]",
        ALEX.replace("Alex", "Bob") + '"minecraft:overworld"',
    ]:
        batch.feed(line)
    batch.started -= 2
    batch.feed(STEVE + "[1d, 2d, 3d]")
    assert batch.read() == {}


def test_no_queries_when_offline_empty_unknown_or_unsupported(game: Game) -> None:
    sid = game.server()
    with pytest.raises(ConflictError):
        game.service.roster(sid, locate=True)
    game.run(sid)
    assert game.service.roster(sid, locate=True).players == []
    game.online = None
    assert game.service.roster(sid, locate=True).players is None
    game.online = ["Alex"]
    with game.database.session() as session:
        server = session.get(Server, sid)
        assert server is not None
        server.minecraft_version = "1.8.8"
        session.commit()
    roster = game.service.roster(sid, locate=True)
    assert not roster.supported
    assert roster.players == [FkOnlinePlayer("Alex", None)]
    assert not game.sent
    with pytest.raises(NotFoundError):
        game.service.roster(game.server(combat=None, name="Vanilla"), locate=True)


def test_location_replies_do_not_consume_a_chest_reply(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    replies = game.tracker.expect(sid, lambda text: "ok" if text == "chest" else None)
    game.online = ["Alex"]
    game.reply = lambda c: ALEX + ('"minecraft:the_end"' if c == QUERIES[0] else "[1d, 2d, 3d]")
    assert game.service.roster(sid, locate=True).players == [
        FkOnlinePlayer("Alex", PlayerLocation("minecraft:the_end", 1, 2, 3))
    ]
    game.tracker.line(sid, "chest")
    assert replies.get_nowait() == "ok"


def test_api_can_only_move_the_online_master(client: TestClient, game: Game) -> None:
    sid = game.server()
    game.service.set_teams(sid, "Maitre", [])
    game.run(sid)
    url = f"/api/v1/servers/{sid}/fk"
    game.online = ["Alex", "Maitre"]
    assert client.post(url + "/roster").json()["players"][0] == {"name": "Alex", "location": None}
    for bad in [{"target": "@a"}, {"target": "Alex\nstop"}, {"target": "Alex", "master": "Alex"}]:
        assert client.post(url + "/join", json=bad).status_code == 422
    for target in ["Maitre", "Bob"]:
        assert client.post(url + "/join", json={"target": target}).status_code == 409
    game.online = ["Alex"]
    assert client.post(url + "/join", json={"target": "Alex"}).status_code == 409
    assert not game.sent
    game.online = ["Alex", "Maitre"]
    assert client.post(url + "/join", json={"target": "alex"}).status_code == 204
    assert game.sent == ["minecraft:tp Maitre Alex"]
