from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_mod_install import created as created  # fixtures
from test_mod_install import modrinth as modrinth
from test_performance_mods import IDS, KRYPTON
from test_performance_mods import optimized as optimized
from test_server_create_api import Setup, _create, _events, _wait
from test_server_create_api import setup as setup

from minecontrol.services.server_package import PackageSettings
from minecontrol.services.server_properties import read_properties


def _properties(setup: Setup, server_id: str) -> dict[str, str]:
    return read_properties(setup.servers_dir / server_id / "server.properties")


def _jars(setup: Setup, server_id: str) -> list[str]:
    mods = setup.servers_dir / server_id / "mods"
    return sorted(path.name for path in mods.iterdir()) if mods.is_dir() else []


# --------------------------------------------------------------------------- creation


def test_vanilla_optimized_runs_on_fabric(client: TestClient, setup: Setup, optimized: Any) -> None:
    response = _create(client, optimized=True)

    assert response.status_code == 201
    server = response.json()
    assert (server["software"], server["vanilla_optimized"]) == ("fabric", True)
    assert _wait(client, server["id"])["phase"] == "done"
    jars = _jars(setup, server["id"])
    assert len(jars) == 5  # the four mods, and Fabric API because Lithium needs it here
    assert "mods.performance_installed" in _events(client)
    properties = _properties(setup, server["id"])
    assert (properties["sync-chunk-writes"], properties["view-distance"]) == ("false", "12")
    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert detail["vanilla_optimized"] is True


def test_vanilla_optimized_has_no_fabric_api_unless_needed(
    client: TestClient, setup: Setup, optimized: Any
) -> None:
    lithium = optimized.documents[f"/v2/project/{IDS['Lithium']}/version"]
    lithium[0]["dependencies"] = []

    server = _create(client, optimized=True).json()
    _wait(client, server["id"])

    assert not any(name.startswith("fabric-api") for name in _jars(setup, server["id"]))
    assert len(_jars(setup, server["id"])) == 4


def test_vanilla_without_fabric_stays_vanilla(client: TestClient, setup: Setup) -> None:
    response = _create(client, minecraft_version="1.2.5", optimized=True)

    assert response.status_code == 201
    server = response.json()
    assert (server["software"], server["vanilla_optimized"]) == ("vanilla", False)


def test_not_optimized_is_plain(client: TestClient, setup: Setup, optimized: Any) -> None:
    server = _create(client, optimized=False).json()

    assert (server["software"], server["vanilla_optimized"]) == ("vanilla", False)
    _wait(client, server["id"])
    assert "view-distance" not in _properties(setup, server["id"])
    assert _jars(setup, server["id"]) == []


def test_optimized_is_off_unless_asked(client: TestClient, setup: Setup) -> None:
    server = _create(client).json()

    assert (server["software"], server["vanilla_optimized"]) == ("vanilla", False)


def test_optimized_fabric_gets_the_mods(client: TestClient, setup: Setup, optimized: Any) -> None:
    server = _create(client, software="fabric", optimized=True).json()

    assert (server["software"], server["vanilla_optimized"]) == ("fabric", False)
    _wait(client, server["id"])
    assert len(_jars(setup, server["id"])) == 5  # Fabric API (asked) and the four mods


def test_paper_ignores_optimized(client: TestClient, setup: Setup, optimized: Any) -> None:
    server = _create(client, software="paper", optimized=True).json()

    assert (server["software"], server["vanilla_optimized"]) == ("paper", False)
    _wait(client, server["id"])
    assert "view-distance" not in _properties(setup, server["id"])
    assert not any(url.host.endswith("modrinth.com") for url in optimized.requests)


# --------------------------------------------------------------------------- export


def _settings(**changes: Any) -> dict[str, Any]:
    return {
        "name": "Survie",
        "software": "fabric",
        "minecraft_version": "26.3",
        "software_build": None,
        "loader_version": "0.17.3",
        "java_major": 25,
        "memory_min_mb": 1024,
        "memory_max_mb": 2048,
        "port": 25565,
        "max_players": 20,
        "gamemode": "survival",
        "difficulty": "normal",
        "motd": "x",
        "jvm_profile": "optimized",
        "restart_on_crash": False,
        "daily_restart_minute": None,
        "backup_interval_hours": None,
        "backup_keep": None,
        **changes,
    }


def test_export_keeps_vanilla_optimized() -> None:
    written = PackageSettings.model_validate(_settings(vanilla_optimized=True))

    read = PackageSettings.model_validate_json(written.model_dump_json())

    assert read.vanilla_optimized is True
    assert PackageSettings.model_validate(_settings()).vanilla_optimized is False


# --------------------------------------------------------------------------- availability


def _availability(client: TestClient, software: str, version: str) -> dict[str, Any]:
    response = client.get(
        "/api/v1/catalog/performance",
        params={"software": software, "minecraft_version": version},
    )
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def test_availability_route(client: TestClient, setup: Setup, optimized: Any) -> None:
    optimized.documents[f"/v2/project/{KRYPTON}/version"] = []

    body = _availability(client, "fabric", "26.3")

    assert (body["loader"], body["reachable"]) == ("fabric", True)
    assert [(mod["name"], mod["available"]) for mod in body["mods"]] == [
        ("Lithium", True),
        ("FerriteCore", True),
        ("Krypton", False),
        ("ModernFix", True),
    ]
    assert body["mods"][0]["project_id"] == IDS["Lithium"]
    assert _availability(client, "vanilla", "26.3")["loader"] == "fabric"
    assert [mod["name"] for mod in _availability(client, "forge", "26.3")["mods"]] == [
        "FerriteCore",
        "ModernFix",
    ]


def test_availability_without_fabric(client: TestClient, setup: Setup, optimized: Any) -> None:
    body = _availability(client, "vanilla", "1.2.5")

    assert (body["loader"], body["mods"], body["reachable"]) == (None, [], True)
    assert _availability(client, "paper", "26.3") == {
        "loader": None,
        "mods": [],
        "reachable": True,
    }


def test_availability_when_modrinth_is_down(
    client: TestClient, setup: Setup, optimized: Any
) -> None:
    optimized.documents.clear()
    optimized.files.clear()

    def down(_request: Any) -> Any:
        import httpx2

        return httpx2.Response(503)

    app: Any = client.app
    sources = setup.sources

    def routed(request: Any) -> Any:
        if request.url.host.endswith("modrinth.com"):
            return down(request)
        return sources(request)

    import httpx2

    from minecontrol.services.remote import RemoteJson, build_http_client

    app.state.remote = RemoteJson(
        build_http_client(transport=httpx2.MockTransport(routed)), app.state.remote.cache
    )

    body = _availability(client, "fabric", "26.3")

    assert body["reachable"] is False
    assert [mod["available"] for mod in body["mods"]] == [False] * 4


@pytest.mark.parametrize("software", ["bedrock", ""])
def test_availability_refuses_unknown_software(
    client: TestClient, setup: Setup, software: str
) -> None:
    response = client.get(
        "/api/v1/catalog/performance", params={"software": software, "minecraft_version": "26.3"}
    )

    assert response.status_code == 422
