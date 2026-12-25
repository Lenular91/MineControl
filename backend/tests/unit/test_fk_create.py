"""Creating a Fallen Kingdom server: Paper, the FallenKingdom plugin and, when
chosen, OldCombatMechanics; a fk_games row; the whitelist on."""

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_mod_install import Modrinth
from test_mod_install import created as created  # fixtures
from test_mod_install import modrinth as modrinth
from test_performance_mods import _published
from test_plugin_install import _plugin_bytes
from test_processes import World
from test_server_create_api import Setup, _create, _wait
from test_server_create_api import setup as setup
from test_server_export import _backup
from test_server_import import _backups, _import, _package

from minecontrol.db.models import FkCombat, FkGame, WorldPregen
from minecontrol.services.fk_setup import FALLEN_KINGDOM, OLD_COMBAT
from minecontrol.services.performance_mods import CHUNKY
from minecontrol.services.remote import RemoteJson, build_http_client
from minecontrol.services.server_import import ImportPhase
from minecontrol.services.server_properties import read_properties

FK_JAR = _plugin_bytes("FallenKingdom")
OCM_JAR = _plugin_bytes("OldCombatMechanics")
CHUNKY_JAR = _plugin_bytes("Chunky")
OCM_URL = "https://hangarcdn.papermc.io/plugins/kernitus/OldCombatMechanics/versions/2.8.2/PAPER/OldCombatMechanics.jar"


class Hangar:
    def __init__(self) -> None:
        self.files = {OCM_URL: OCM_JAR}
        self.documents: dict[str, Any] = {
            f"/api/v1/projects/{OLD_COMBAT.project_id}/versions": {
                "pagination": {"limit": 25, "offset": 0, "count": 1},
                "result": [
                    {
                        "name": "2.8.2",
                        "createdAt": "2026-12-12T10:00:00Z",
                        "channel": {"name": "Release"},
                        "downloads": {
                            "PAPER": {
                                "fileInfo": {
                                    "name": "OldCombatMechanics.jar",
                                    "sizeBytes": len(OCM_JAR),
                                    "sha256Hash": hashlib.sha256(OCM_JAR).hexdigest(),
                                },
                                "externalUrl": None,
                                "downloadUrl": OCM_URL,
                            }
                        },
                        "pluginDependencies": {},
                    }
                ],
            }
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        data = self.files.get(str(request.url))
        if data is not None:
            return httpx2.Response(200, content=data)
        document = self.documents.get(request.url.path)
        if document is None:
            return httpx2.Response(404)
        return httpx2.Response(200, json=document)


@pytest.fixture
def fk(client: TestClient, setup: Setup, created: Modrinth) -> Modrinth:
    """FallenKingdom on Modrinth, OldCombatMechanics on Hangar."""
    version, url = _published(FALLEN_KINGDOM.project_id, "FallenKingdom", FK_JAR)
    created.files[url] = FK_JAR
    created.documents[f"/v2/project/{FALLEN_KINGDOM.project_id}/version"] = [version]
    hangar = Hangar()

    def routed(fallback: Any) -> httpx2.MockTransport:
        def handle(request: httpx2.Request) -> httpx2.Response:
            if request.url.host.endswith("modrinth.com"):
                return created(request)
            if request.url.host.endswith("papermc.io") and (request.url.host.startswith("hangar")):
                return hangar(request)
            response: httpx2.Response = fallback(request)
            return response

        return httpx2.MockTransport(handle)

    app: Any = client.app
    app.state.remote = RemoteJson(
        build_http_client(transport=routed(setup.sources)), app.state.remote.cache
    )
    app.state.server_installer.client = build_http_client(transport=routed(setup.cdn))
    return created


def _fk(client: TestClient, combat: str = "modern", players: int = 10, **overrides: Any) -> Any:
    body = {"software": "paper", "fallen_kingdom": {"combat": combat, "expected_players": players}}
    return _create(client, **{**body, **overrides})


def _game(client: TestClient, server_id: str) -> FkGame | None:
    app: Any = client.app
    with app.state.database.session() as session:
        game: FkGame | None = session.get(FkGame, server_id)
        if game is not None:
            session.expunge(game)
        return game


def _code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


def test_fk_requires_paper(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    response = _fk(client, software="fabric")
    assert (response.status_code, _code(response)) == (422, "fk_needs_paper")


def test_legacy_requires_1_8_8(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    response = _fk(client, combat="legacy")
    assert (response.status_code, _code(response)) == (422, "fk_legacy_version")


def test_expected_players_bounds(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    assert _fk(client, players=1).status_code == 422
    assert _fk(client, players=41).status_code == 422


def test_fk_create_records_game_and_settings(
    client: TestClient, setup: Setup, fk: Modrinth
) -> None:
    response = _fk(client)
    assert response.status_code == 201
    body = response.json()
    assert body["max_players"] == 10
    assert body["fallen_kingdom"] == {
        "combat": "modern",
        "expected_players": 10,
        "border_side": 1300,
    }
    server_id = body["id"]
    assert _wait(client, server_id)["phase"] == "done"

    game = _game(client, server_id)
    assert game is not None and (game.combat, game.border_side) == (FkCombat.MODERN, 1300)
    folder = setup.servers_dir / server_id
    assert (folder / "plugins" / "fallenkingdom-fabric-1.0.0.jar").is_file()
    assert not (folder / "plugins" / "OldCombatMechanics.jar").exists()
    properties = read_properties(folder / "server.properties")
    assert properties["white-list"] == "true"
    assert properties["enforce-whitelist"] == "true"
    server = client.get(f"/api/v1/servers/{server_id}").json()
    assert server["fallen_kingdom"]["combat"] == "modern"


def test_old_combat_installed_when_chosen(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    server_id = _fk(client, combat="modern_old_combat").json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    assert (setup.servers_dir / server_id / "plugins" / "OldCombatMechanics.jar").is_file()
    plugins = client.get(f"/api/v1/servers/{server_id}/plugins").json()
    sources = {item["origin"]["source"] for item in plugins["items"] if item["origin"]}
    assert sources == {"modrinth", "hangar"}


def test_fk_plugin_failure_fails_install(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    fk.documents[f"/v2/project/{FALLEN_KINGDOM.project_id}/version"] = []

    server_id = _fk(client).json()["id"]

    job = _wait(client, server_id)
    assert (job["phase"], job["error_code"]) == ("failed", "fk_plugin_unavailable")


def test_classic_server_has_no_fk(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    body = _create(client, software="paper").json()
    assert body["fallen_kingdom"] is None
    assert _game(client, body["id"]) is None


def test_pregen_covers_the_fk_map(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    version, url = _published(CHUNKY.project_id, "Chunky", CHUNKY_JAR)
    fk.files[url] = CHUNKY_JAR
    fk.documents[f"/v2/project/{CHUNKY.project_id}/version"] = [version]

    server_id = _fk(client, players=2, pregen=True).json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    app: Any = client.app
    with app.state.database.session() as session:
        row = session.get(WorldPregen, server_id)
        assert row is not None and row.radius_blocks == 1000


def test_fk_transfer_keeps_game_and_relinks_pregame(
    client: TestClient, setup: Setup, fk: Modrinth, tmp_path: Path
) -> None:
    world = World(client, setup)
    try:
        original = _fk(client).json()["id"]
        assert _wait(client, original)["phase"] == "done"
        _backup(world, original)
        [before] = _backups(world, original)
        app: Any = client.app
        app.state.fallen_kingdom.split(original, [5, 5])
        with setup.database.session() as session:
            game = session.get(FkGame, original)
            assert game
            game.layout_world = "world"
            game.arenas = {"world": {"x": 99, "z": -5, "side": 908, "capacity": 4}}
            game.game_master = "Alice"
            game.pregame_backup_id = before.id
            game.prepared_teams = ["Bleus"]
            game.rules_pending = True
            session.commit()
        job = _import(world, _package(world, original, tmp_path))
        assert job.phase is ImportPhase.DONE, job.error_message
        assert job.server_id
        clone = _game(client, job.server_id)
        source = _game(client, original)
        assert clone and source and clone.teams == source.teams and clone.teams
        assert clone.arenas == source.arenas and clone.layout_world == "world"
        assert clone.game_master == "Alice" and clone.rules_pending
        assert clone.prepared_teams == ["Bleus"]
        assert clone.pregame_backup_id != before.id
        assert clone.pregame_backup_id in {b.id for b in _backups(world, job.server_id)}
        assert client.get(f"/api/v1/servers/{job.server_id}").json()["fallen_kingdom"]
    finally:
        world.manager.shutdown(timeout=2)


def test_fk_create_with_map_and_roster(client: TestClient, setup: Setup, fk: Modrinth) -> None:
    plan = {
        "combat": "modern",
        "expected_players": 6,
        "map_id": "fk8",
        "host": "Arbitre",
        "groups": [["Alice", "Bob"], ["Carla", "David"], ["Eve", "Fred"]],
    }
    change: Mapping[str, object]
    for change in (
        {"map_id": "flying"},
        {"map_id": "https://example.com"},
        {"host": "alice"},
        {"groups": [["Alice"], ["ALICE"]]},
        {"groups": [["Alice"], ["Bob\\nstop"]]},
        {"expected_players": 5},
        {"groups": [[]]},
    ):
        assert _fk(client, fallen_kingdom={**plan, **change}).status_code == 422
    older = {**plan, "groups": [["Alice"], ["Bob"]], "map_id": "oldschool", "combat": "legacy"}
    assert _code(_fk(client, minecraft_version="1.8.8", fallen_kingdom=older)) == "fk_map_version"
    ours = {**older, "map_id": "hanami", "combat": "modern"}
    refused = _fk(client, minecraft_version="1.16.5", fallen_kingdom=ours)
    assert _code(refused) == "fk_hanami_version"
    result = _fk(client, fallen_kingdom=plan, pregen=True)
    assert result.status_code == 201, result.text
    data = result.json()
    assert data["max_players"] == 7
    sid = data["id"]
    assert _wait(client, sid)["phase"] == "done"
    with setup.database.session() as session:
        assert session.get(WorldPregen, sid) is None
    row = _game(client, sid)
    assert row and row.game_master == "Arbitre"
    assert [t["players"] for t in row.teams] == plan["groups"]
    assert client.get(f"/api/v1/servers/{sid}/fk").json()["requested_map"] == "fk8"
    assert read_properties(setup.servers_dir / sid / "server.properties")["max-players"] == "7"
