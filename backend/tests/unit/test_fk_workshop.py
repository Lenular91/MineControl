"""End-to-end data changes on temporary servers, no real game, account or network."""

from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from minecontrol.db.models import FkCombat, FkGame, Server
from minecontrol.schemas.fallen_kingdom import FkLockRequest
from minecontrol.services import fk_catalog, fk_hanami
from minecontrol.services.errors import ConflictError, RuleViolationError, UnavailableError
from minecontrol.services.fallen_kingdom import FkTeam
from minecontrol.services.server_properties import read_properties
from support.backups import _backup, _finished, _manager, _restore
from support.backups import world as world
from support.fallen_kingdom import TEAMS, Game
from support.fallen_kingdom import game as game
from support.fk_maps import CAMPS, drawing
from support.processes import World
from support.servers import Setup
from support.worlds import LEVEL, TERRAIN, Site, _zip
from support.worlds import setup as setup


def test_controls_and_registration(game: Game) -> None:
    sid = game.server()
    game.service.set_players(sid, 6, 2)
    assert game.service.view(sid).target_teams == 2
    assert not game.row(sid).teams
    game.service.set_teams(sid, "Maitre", TEAMS)
    game.run(sid)
    game.online = ["Maitre", "Bob"]
    assert game.service.view(sid).setup_pending
    with pytest.raises(ConflictError, match="Send the current setup first"):
        game.service._check_roster(game.row(sid))
    game.service.prepare(sid)
    assert not game.service.view(sid).setup_pending
    game.service._check_roster(game.row(sid))
    game.service.send_lock(sid, 2, 30, "CoffreJour2")
    assert "/fk chests add 2 30 CoffreJour2" in game.sent[-1]
    game.online = ["Bob"]
    with pytest.raises(ConflictError, match="Connect the game master"):
        game.service.send_lock(sid, 2, 30, "CoffreJour2")
    with pytest.raises(RuleViolationError):
        game.service.set_players(sid, 3, 4)
    assert game.row(sid).target_teams == 2


def test_a_second_prepare_updates_players_without_deleting_bases(game: Game) -> None:
    sid = game.server()
    game.service.set_teams(sid, "Maitre", TEAMS)
    game.run(sid)
    game.service.prepare(sid)
    assert "fk team create Rouge" in game.sent
    game.sent.clear()
    game.service.set_teams(
        sid,
        "Maitre",
        [
            FkTeam("Rouge", "vert", ("Bob",), 390, 0),
            FkTeam("Bleu", "bleu", ("Alice",), -390, 0),
        ],
    )
    game.service.prepare(sid)
    assert not any(c.startswith(("fk team create", "fk team remove ")) for c in game.sent)
    assert "fk team setColor Rouge vert" in game.sent
    assert "fk team removePlayer Carol" in game.sent
    assert game.sent.index("fk team removePlayer Alice") < game.sent.index(
        "fk team addPlayer Alice Bleu"
    )


@pytest.mark.parametrize(
    "value", ["@a", "Alice\\nstop", "cmd;op me", "/fk", "a b", "  ", "Coffre!*"]
)
def test_console_boundaries(value: str) -> None:
    with pytest.raises(ValidationError):
        FkLockRequest(day=2, seconds=30, name=value)


def test_fk_original_and_catalog(
    client: TestClient, setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = Site(client, setup, "paper")
    with site.backups.database.session() as db:
        server = db.get(Server, site.id)
        assert server
        name = server.name
        db.add(
            FkGame(server_id=site.id, combat=FkCombat.MODERN, expected_players=10, border_side=1300)
        )
        db.commit()
    data = _zip(
        {
            "Map/level.dat": LEVEL,
            "Map/" + TERRAIN: b"clean",
            "Map/playerdata/a.dat": b"private",
            "plugins/x.jar": b"blocked",
        }
    )
    url = site.base + "/fk-install"
    (site.world / "level.dat").write_bytes(LEVEL)
    (site.world / "playerdata").mkdir(exist_ok=True)
    (site.world / "playerdata/private.dat").write_bytes(b"private")
    reference = {"source": "reference", "expected": "world"}
    assert client.post(url, json=reference).status_code == 201
    assert client.post(url, json=reference).status_code == 409
    assert site.listing()["current"] == "world"
    assert site.upload(data).status_code == 201
    assert site.select("Essai").status_code == 204
    (site.path / "Essai" / TERRAIN).write_bytes(b"match")
    body = dict(source="original", expected="Essai", confirm="wrong")
    assert client.post(url, json=body).is_error
    body["confirm"] = name
    reply = client.post(url, json=body)
    assert reply.status_code == 201, reply.text
    reset = reply.json()["name"]
    assert site.listing()["current"] == reset
    assert (site.path / reset / TERRAIN).read_bytes() == b"clean"
    assert (site.path / "Essai" / TERRAIN).read_bytes() == b"match"
    assert not (site.path / reset / "playerdata").exists()
    assert client.post(url, json=body).status_code == 409

    def download(key: str, destination: Path) -> None:
        assert key == "gfight"
        destination.write_bytes(data)

    monkeypatch.setattr(fk_catalog, "download", download)
    reply = client.post(url, json=dict(source="gfight", expected=reset))
    assert reply.status_code == 201, reply.text
    assert site.listing()["current"] == reply.json()["name"]
    assert (site.path / reply.json()["name"] / TERRAIN).read_bytes() == b"clean"


SPOT = ["Crypte des racines", 12, 20, 5, 12.5, 20, 8.5]


@pytest.fixture
def shipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    camps = [*CAMPS, ["purple", -285, -93]]
    path = drawing(tmp_path / "hanami.xz", {}, camps=camps, spots=[SPOT])
    monkeypatch.setattr(fk_hanami, "ASSET", path)


def _team(name: str, color: str) -> dict[str, object]:
    return {"name": name, "color": color, "players": [], "x": 9, "z": 9, "radius": 15}


@pytest.mark.usefixtures("shipped")
def test_the_shipped_map_is_ready_once_installed(client: TestClient, setup: Setup) -> None:
    site = Site(client, setup, "paper")
    with site.backups.database.session() as db:
        server = db.get(Server, site.id)
        assert server
        name = server.name
        db.add(
            FkGame(
                server_id=site.id,
                combat=FkCombat.MODERN,
                expected_players=10,
                border_side=1300,
                teams=[_team("Bleu", "bleu"), _team("Mousse", "rose")],
            )
        )
        db.commit()
    url = site.base + "/fk-install"
    reply = client.post(url, json=dict(source="hanami", expected="world"))
    assert reply.status_code == 201, reply.text
    world = reply.json()["name"]
    assert world.startswith("FK_hanami_")
    properties = read_properties(site.path / "server.properties")
    # the arrival is part of the ground the teams fight for
    assert (properties["level-name"], properties["spawn-protection"]) == (world, "0")
    assert (site.path / world / "region/r.0.0.mca").is_file()

    def check(world: str) -> None:
        view = client.get(f"/api/v1/servers/{site.id}/fk").json()
        assert view["arena"] == {"x": 0, "z": 0, "side": 1000, "capacity": 5}
        assert view["requested_map"] == ""
        assert [(t["x"], t["z"], t["radius"], t["manual"]) for t in view["teams"]] == [
            (0, -300, 15, True),
            (176, 243, 15, True),
        ]
        plans = {p["teams"] for p in view["plans"] if p["world"] == world.casefold()}
        assert plans == {2, 3, 4, 5}

    check(world)
    # a fresh copy of the same ground keeps its border, its bases and its places for chests
    body = dict(source="original", expected=world, confirm=name)
    reply = client.post(url, json=body)
    assert reply.status_code == 201, reply.text
    assert reply.json()["name"].startswith("FK_hanami_") and reply.json()["name"] != world
    check(reply.json()["name"])


def test_the_shipped_map_refuses_other_versions(client: TestClient, setup: Setup) -> None:
    site = Site(client, setup, "paper")
    with site.backups.database.session() as db:
        server = db.get(Server, site.id)
        assert server
        server.minecraft_version = "1.16.5"
        db.add(
            FkGame(server_id=site.id, combat=FkCombat.MODERN, expected_players=4, border_side=700)
        )
        db.commit()
    reply = client.post(site.base + "/fk-install", json=dict(source="hanami", expected="world"))
    assert reply.json()["error"]["code"] == "fk_hanami_version"
    assert site.listing()["current"] == "world"


@pytest.mark.usefixtures("shipped")
def test_the_places_for_chests(client: TestClient, game: Game) -> None:
    sid = game.server()
    game.service.set_teams(sid, "Maitre", TEAMS)
    url = f"/api/v1/servers/{sid}/fk/spots"
    assert client.get(url).json() == []
    assert client.post(url + "/0/tp").status_code == 404
    (game.servers_dir / sid / "server.properties").write_text("level-name=FK_hanami_0011aabb\n")
    assert client.get(url).json() == [{"name": "Crypte des racines", "x": 12, "y": 20, "z": 5}]
    assert client.post(url + "/0/tp").json()["error"]["code"] == "server_not_running"
    game.run(sid)
    assert client.post(url + "/0/tp").json()["error"]["code"] == "game_master_offline"
    game.online = ["Maitre"]
    assert client.post(url + "/0/tp").status_code == 204
    # standing in front of it, looking at it: north and a little down
    assert game.sent[-1] == "minecraft:tp Maitre 12.5 20 8.5 180.0 20.5"
    assert client.post(url + "/1/tp").status_code == 404


def test_catalogue_rejects_an_unrelated_host(tmp_path: Path) -> None:
    def respond(request: httpx2.Request) -> httpx2.Response:
        assert request.url.host == "www.mediafire.com"
        return httpx2.Response(
            200,
            text='<a id="downloadButton" href="https://other.invalid/o6hbaj4cnogx6gz/map.zip">Go</a>',
        )

    with pytest.raises(UnavailableError):
        fk_catalog.download("gfight", tmp_path / "download", httpx2.MockTransport(respond))


def test_fk_restore_restores_saved_format_and_teams(world: World) -> None:
    sid = world.server()
    service = _manager(world)
    with service.database.session() as db:
        db.add(
            FkGame(
                server_id=sid,
                combat=FkCombat.MODERN,
                expected_players=6,
                border_side=900,
                target_teams=2,
                game_master="Host",
                teams=[
                    {
                        "name": "Rouge",
                        "color": "rouge",
                        "players": ["Alex"],
                        "x": 20,
                        "z": 0,
                        "radius": 15,
                        "manual": True,
                    }
                ],
            )
        )
        db.commit()
    [saved] = _backup(world, sid)["items"]
    with service.database.session() as db:
        game = db.get(FkGame, sid)
        assert game
        game.teams = []
        game.target_teams = 3
        game.expected_players = 12
        db.commit()
    response = _restore(world, sid, saved["id"])
    assert response.status_code == 202, response.text
    job = _finished(world, sid)
    assert job["phase"] == "done", job
    with service.database.session() as db:
        game = db.get(FkGame, sid)
        assert game and game.target_teams == 2 and game.expected_players == 6
        assert game.server.max_players == 7 and game.teams[0]["players"] == ["Alex"]


def test_only_the_backup_made_before_the_game_rewinds_it(world: World) -> None:
    sid = world.server()
    service = _manager(world)
    with service.database.session() as db:
        db.add(FkGame(server_id=sid, combat=FkCombat.MODERN, expected_players=10, border_side=1300))
        db.commit()
    [before] = _backup(world, sid)["items"]
    [other] = [b for b in _backup(world, sid)["items"] if b["id"] != before["id"]]
    with service.database.session() as db:
        game = db.get(FkGame, sid)
        assert game
        game.pregame_backup_id = before["id"]
        db.commit()
    for backup, rewound in ((before, True), (other, False)):
        assert _restore(world, sid, backup["id"]).status_code == 202
        assert _finished(world, sid)["phase"] == "done"
        with service.database.session() as db:
            game = db.get(FkGame, sid)
            assert game and game.rewound is rewound
