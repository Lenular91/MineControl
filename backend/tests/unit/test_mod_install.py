import json
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from minecontrol.db.models import PluginSource
from minecontrol.services.errors import NotFoundError
from minecontrol.services.plugin_catalog import (
    FABRIC_CATALOG,
    PlayersSide,
    PluginCatalog,
    players_side,
)
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from support.mods import (
    FABRIC_API,
    FABRIC_API_ID,
    FABRIC_API_URL,
    LITHIUM,
    LITHIUM_JAR,
    Modrinth,
    _mod,
    _mod_bytes,
    _url,
    _zip,
)
from support.mods import created as created
from support.mods import modrinth as modrinth
from support.mods import setup as setup
from support.plugins import _code, _jar
from support.servers import Setup, _create, _events, _wait

# --------------------------------------------------------------------------- catalogue


@pytest.fixture
def catalog(modrinth: Modrinth, tmp_path: Path) -> PluginCatalog:
    http = build_http_client(transport=httpx2.MockTransport(modrinth))
    return PluginCatalog(RemoteJson(http, JsonCache(tmp_path / "cache")), FABRIC_CATALOG)


def test_search_fabric_mods_a_server_runs(catalog: PluginCatalog, modrinth: Modrinth) -> None:
    (result,) = catalog.search("", "1.21.4", sources=[PluginSource.MODRINTH, PluginSource.HANGAR])

    facets = json.loads(modrinth.params("/v2/search")["facets"])
    assert ["project_type:mod"] in facets
    assert ["categories:fabric"] in facets
    assert ["server_side!=unsupported"] in facets
    assert [project.name for project in result.projects] == ["Lithium", "Simple Voice Chat"]
    lithium, voicechat = result.projects
    assert lithium.page_url == "https://modrinth.com/mod/lithium"
    assert (lithium.players, voicechat.players) == (PlayersSide.OPTIONAL, PlayersSide.REQUIRED)
    assert all(url.host == "api.modrinth.com" for url in modrinth.requests)  # no Hangar


def test_versions_for_fabric(catalog: PluginCatalog, modrinth: Modrinth) -> None:
    (version,) = catalog.versions(PluginSource.MODRINTH, LITHIUM, "1.21.4")

    assert json.loads(modrinth.params(f"/v2/project/{LITHIUM}/version")["loaders"]) == ["fabric"]
    assert [dependency.name for dependency in version.dependencies] == ["Fabric API"]


def test_no_mods_from_hangar(catalog: PluginCatalog) -> None:
    with pytest.raises(NotFoundError) as raised:
        catalog.versions(PluginSource.HANGAR, "PlaceholderAPI", "1.21.4")

    assert raised.value.code == "mod_project_not_found"


# --------------------------------------------------------------------------- API


@pytest.fixture
def fabric(client: TestClient, setup: Setup, modrinth: Modrinth, tmp_path: Path) -> str:
    server_id: str = _create(client, software="fabric", name="Fabric").json()["id"]
    _wait(client, server_id)
    app: Any = client.app
    http = build_http_client(transport=httpx2.MockTransport(modrinth))
    app.state.remote = RemoteJson(http, JsonCache(tmp_path / "mod-cache"))
    return server_id


def _install(client: TestClient, server_id: str) -> httpx2.Response:
    body = {"source": "modrinth", "project_id": LITHIUM, "version_id": "lith0001"}
    return client.post(_url(server_id, "/install"), json=body)


def _mods(setup: Setup, server_id: str) -> Path:
    return setup.servers_dir / server_id / "mods"


def test_api_search(client: TestClient, fabric: str) -> None:
    body = client.get(_url(fabric, "/catalog")).json()

    assert [item["name"] for item in body["items"]] == ["Lithium", "Simple Voice Chat"]
    assert [item["players"] for item in body["items"]] == ["optional", "required"]
    assert [source["source"] for source in body["sources"]] == ["modrinth"]


def test_install_a_mod(client: TestClient, setup: Setup, fabric: str) -> None:
    response = _install(client, fabric)

    assert response.status_code == 200
    body = response.json()
    assert body["installed"] == "lithium-fabric-0.15.1.jar"
    assert (_mods(setup, fabric) / "lithium-fabric-0.15.1.jar").is_file()
    (item,) = body["items"]
    assert (item["mod_id"], item["origin"]["project_id"]) == ("lithium", LITHIUM)
    assert body["missing_dependencies"] == [{"name": "Fabric API", "project_id": FABRIC_API_ID}]
    assert _events(client)[0] == "mods.installed"


def test_fabric_api_added_by_hand_counts(client: TestClient, setup: Setup, fabric: str) -> None:
    _jar(_mods(setup, fabric) / "fabric-api.jar", FABRIC_API)

    response = _install(client, fabric)

    assert response.json()["missing_dependencies"] == []


@pytest.mark.parametrize(
    ("data", "status", "code"),
    [
        (_mod_bytes(_mod("minimap", environment="client")), 422, "mod_client_only"),
        (_mod_bytes(None), 503, "package_invalid"),  # a Paper plugin
    ],
)
def test_jars_that_cannot_run_on_the_server(
    client: TestClient,
    setup: Setup,
    fabric: str,
    modrinth: Modrinth,
    data: bytes,
    status: int,
    code: str,
) -> None:
    modrinth.publish(data)

    response = _install(client, fabric)

    assert (response.status_code, _code(response)) == (status, code)
    assert not _mods(setup, fabric).exists() or not any(_mods(setup, fabric).iterdir())


def test_the_same_mod_id_is_already_there(client: TestClient, setup: Setup, fabric: str) -> None:
    _jar(_mods(setup, fabric) / "lithium-by-hand.jar", {"fabric.mod.json": _mod("lithium")})

    response = _install(client, fabric)

    assert (response.status_code, _code(response)) == (409, "mod_already_present")


def test_installed_twice(client: TestClient, fabric: str) -> None:
    _install(client, fabric)

    response = _install(client, fabric)

    assert (response.status_code, _code(response)) == (409, "mod_already_installed")


def test_update_a_mod(client: TestClient, setup: Setup, fabric: str, modrinth: Modrinth) -> None:
    _install(client, fabric)
    modrinth.publish(LITHIUM_JAR, newer=_mod_bytes(_mod("lithium", version="0.15.2")))

    (check,) = client.get(_url(fabric, "/updates")).json()["items"]
    response = client.post(
        _url(fabric, "/update"),
        json={"file_name": "lithium-fabric-0.15.1.jar", "version_id": "lith0002"},
    )

    assert check["latest"]["version_id"] == "lith0002"
    assert response.status_code == 200
    assert (_mods(setup, fabric) / "lithium-fabric-0.15.2.jar").is_file()
    assert not (_mods(setup, fabric) / "lithium-fabric-0.15.1.jar").exists()
    assert _events(client)[0] == "mods.updated"


def test_an_update_that_is_another_mod(
    client: TestClient, setup: Setup, fabric: str, modrinth: Modrinth
) -> None:
    _install(client, fabric)
    modrinth.publish(LITHIUM_JAR, newer=_mod_bytes(_mod("sodium")))

    response = client.post(
        _url(fabric, "/update"),
        json={"file_name": "lithium-fabric-0.15.1.jar", "version_id": "lith0002"},
    )

    assert (response.status_code, _code(response)) == (409, "mod_mismatch")
    assert (_mods(setup, fabric) / "lithium-fabric-0.15.1.jar").is_file()


@pytest.mark.parametrize("path", ["/catalog", "/updates"])
def test_mod_catalogue_needs_fabric(client: TestClient, setup: Setup, path: str) -> None:
    server_id = _create(client, software="paper", name="Paper").json()["id"]
    _wait(client, server_id)

    response = client.get(_url(server_id, path))

    assert (response.status_code, _code(response)) == (422, "mods_not_supported")


# --------------------------------------------------------------------------- Fabric API at creation


def test_a_new_fabric_server_gets_fabric_api(
    client: TestClient, setup: Setup, created: Modrinth
) -> None:
    server_id = _create(client, software="fabric", name="Fabric").json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    (item,) = client.get(_url(server_id)).json()["items"]
    assert (item["file_name"], item["mod_id"]) == ("fabric-api-0.119.0.jar", "fabric-api")
    assert item["origin"]["version_name"] == "0.119.0"  # the release, not the newer beta
    assert _events(client)[:2] == ["server.installed", "mods.installed"]
    assert not list((setup.servers_dir / server_id).glob(".*.part"))


def test_fabric_api_can_be_left_out(client: TestClient, setup: Setup, created: Modrinth) -> None:
    server_id = _create(client, software="fabric", name="Fabric", fabric_api=False).json()["id"]

    _wait(client, server_id)

    assert client.get(_url(server_id)).json()["items"] == []
    assert not any(url.host.endswith("modrinth.com") for url in created.requests)


def test_a_failed_fabric_api_does_not_fail_the_server(
    client: TestClient, setup: Setup, created: Modrinth
) -> None:
    created.files[FABRIC_API_URL] = _zip({"fabric.mod.json": _mod("not-fabric-api")})

    server_id = _create(client, software="fabric", name="Fabric").json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    assert client.get(f"/api/v1/servers/{server_id}").json()["install_state"] == "installed"
    assert client.get(_url(server_id)).json()["items"] == []
    assert _events(client)[:2] == ["server.installed", "mods.fabric_api_failed"]
    assert not list((setup.servers_dir / server_id).glob(".*.part"))


def test_only_fabric_servers_get_fabric_api(
    client: TestClient, setup: Setup, created: Modrinth
) -> None:
    server_id = _create(client, software="paper", name="Paper", fabric_api=True).json()["id"]

    _wait(client, server_id)

    assert not any(url.host.endswith("modrinth.com") for url in created.requests)


# --------------------------------------------------------------------------- what players need


@pytest.mark.parametrize(
    ("client", "server", "players"),
    [
        ("unsupported", "required", PlayersSide.SERVER_ONLY),  # world generation
        ("optional", "optional", PlayersSide.OPTIONAL),  # JEI, Lithium
        ("optional", "required", PlayersSide.OPTIONAL),
        ("required", "required", PlayersSide.REQUIRED),  # new blocks and items
        ("required", "optional", PlayersSide.PLAYERS_FIRST),  # a minimap
        ("unknown", "required", PlayersSide.UNKNOWN),
        (None, None, PlayersSide.UNKNOWN),
    ],
)
def test_players_side(client: str | None, server: str | None, players: PlayersSide) -> None:
    assert players_side(client, server) is players


def test_what_players_need_of_installed_mods(
    client: TestClient, setup: Setup, fabric: str, modrinth: Modrinth
) -> None:
    modrinth.documents["/v2/projects"] = [
        {"id": LITHIUM, "title": "Lithium", "client_side": "optional", "server_side": "required"},
        {"id": FABRIC_API_ID, "title": "Fabric API"},
    ]
    _install(client, fabric)
    _jar(
        _mods(setup, fabric) / "worldgen.jar",
        {"fabric.mod.json": _mod("worldgen", environment="server")},
    )
    _jar(_mods(setup, fabric) / "by-hand.jar", {"fabric.mod.json": _mod("byhand")})

    body = client.get(_url(fabric, "/players")).json()

    assert body == {
        "items": {"lithium-fabric-0.15.1.jar": "optional", "worldgen.jar": "server_only"},
        "error_code": None,
    }


def test_what_players_need_without_modrinth(
    client: TestClient, setup: Setup, fabric: str, modrinth: Modrinth
) -> None:
    _install(client, fabric)
    _jar(
        _mods(setup, fabric) / "worldgen.jar",
        {"fabric.mod.json": _mod("worldgen", environment="server")},
    )
    del modrinth.documents["/v2/projects"]

    body = client.get(_url(fabric, "/players")).json()

    assert body["items"] == {"worldgen.jar": "server_only"}
    assert body["error_code"] is not None
