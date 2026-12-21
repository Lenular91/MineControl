"""End-to-end data changes on temporary servers, no real game, account or network."""

from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_backups import _backup, _finished, _manager, _restore
from test_backups import world as world
from test_fallen_kingdom import TEAMS, Game
from test_fallen_kingdom import game as game
from test_processes import World
from test_server_create_api import Setup
from test_worlds import LEVEL, TERRAIN, Site, _zip
from test_worlds import setup as setup

from minecontrol.db.models import FkCombat, FkGame, Server
from minecontrol.services import fk_catalog
from minecontrol.services import fk_steward as mod
from minecontrol.services.errors import ConflictError, RuleViolationError, UnavailableError
from minecontrol.services.fallen_kingdom import FkTeam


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
    game.service.interact(sid, mod.Teleport(player="Bob"))
    assert game.sent[-1] == "minecraft:tp Maitre Bob"
    game.service.interact(sid, mod.Lock(day=2, seconds=30, name="CoffreJour2"))
    assert "/fk chests add 2 30 CoffreJour2" in game.sent[-1]
    with pytest.raises(ConflictError):
        game.service.interact(sid, mod.Teleport(player="Absent"))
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
        mod.Lock(day=2, seconds=30, name=value)
    with pytest.raises(ValidationError):
        mod.Teleport(player=value)
    with pytest.raises(ValidationError):
        mod.Slot(item=value, amount=1)


def test_scan_uses_only_correlated_complete_replies(
    game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    sid = game.server()
    game.run(sid)
    nonce = "a" * 24
    key = "f" * 32
    body = f"live:Alice,10,64,-32,main;Bob,-8,12,4,NETHER|{key},1,2,-3,2,30,Chest,Admin"
    inbox = game.tracker.receive(sid, nonce)
    prefix = f"[12:04:59 INFO]: [MineControlFK] MCFK {nonce} "
    line = f"{prefix}0:{len(body)}:{body}"
    game.tracker.line("other", line)
    game.tracker.line(sid, "<Bob> " + line)
    game.tracker.line(sid, line.replace(nonce, "b" * 24))
    game.tracker.line(sid, f"{prefix}0:{len(body)}:{body[:26]}")
    assert inbox.empty()
    game.tracker.line(sid, f"{prefix}26:{len(body)}:{body[26:]}")
    scan = mod.parse(inbox.get_nowait(), nonce, True)
    assert isinstance(scan, mod.Scan)
    assert scan.chests[0].id == key and scan.players[1].dimension == "NETHER"
    assert scan.players[0].z == -32
    game.tracker.forget(sid, nonce)


def test_inventory_protocol_and_conflicts() -> None:
    cells = ["diamond:4", "book:1:protected"] + ["-"] * 25
    inventory = mod.parse("items:" + ";".join(cells), "a" * 24, False)
    assert isinstance(inventory, mod.Inventory)
    assert list(map(mod.slot_arg, inventory.slots[:3])) == ["diamond:4", "keep", "-"]
    for raw in ("changed", "busy", "unloaded", "invalid", "items:diamond:1", "live:|"):
        with pytest.raises(ConflictError):
            mod.parse(raw, "a" * 24, False)


def test_module_install_is_explicit_and_never_replaces_files(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sid = game.server()
    jar = tmp_path / "MineControlFK.jar"
    jar.write_bytes(b"fixture")
    monkeypatch.setattr(mod, "JAR", jar)
    assert not mod.info(game.servers_dir / sid, "1.8.8").supported
    assert not game.service.module(sid).installed
    assert game.service.module(sid, True).installed
    target = game.servers_dir / sid / "plugins" / jar.name
    catalog = target.parent / "MineControlFK" / "items.txt"
    catalog.parent.mkdir()
    catalog.write_text("diamond:64\nbad name:3\nnetherite_sword:1\n", encoding="ascii")
    assert game.service.module(sid).items == {"diamond": 64, "netherite_sword": 1}
    target.write_bytes(b"existing")
    with pytest.raises(ConflictError):
        game.service.module(sid, True)
    assert target.read_bytes() == b"existing"
    target.unlink()
    game.run(sid)
    with pytest.raises(ConflictError):
        game.service.module(sid, True)
    assert not target.exists()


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
