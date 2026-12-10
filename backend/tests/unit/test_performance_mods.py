import hashlib
import json
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_mod_install import FABRIC_API_ID, _mod_bytes, _url, _zip
from test_mod_install import created as created  # fixtures
from test_mod_install import modrinth as modrinth
from test_mods import FABRIC_API, _mod
from test_server_create_api import Setup, _create, _events, _wait
from test_server_create_api import setup as setup

from minecontrol.db.models import ServerSoftware
from minecontrol.services.performance_mods import (
    PERFORMANCE_MODS,
    install_performance_mods,
    mods_for,
)
from minecontrol.services.plugin_catalog import FABRIC_CATALOG, PluginCatalog
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.server_properties import read_properties

LITHIUM, FERRITE, KRYPTON, MODERNFIX = (mod.project_id for mod in PERFORMANCE_MODS)
IDS = {"Lithium": LITHIUM, "FerriteCore": FERRITE, "Krypton": KRYPTON, "ModernFix": MODERNFIX}


def _cdn(project_id: str, version_id: str, file_name: str) -> str:
    return f"https://cdn.modrinth.com/data/{project_id}/versions/{version_id}/{file_name}"


def _published(
    project_id: str, name: str, data: bytes, *, requires: tuple[str, ...] = ()
) -> tuple[dict[str, Any], str]:
    version_id = f"{project_id[:4]}0001"
    file_name = f"{name.casefold().replace(' ', '-')}-fabric-1.0.0.jar"
    url = _cdn(project_id, version_id, file_name)
    version = {
        "id": version_id,
        "project_id": project_id,
        "name": f"{name} 1.0.0",
        "version_number": "1.0.0",
        "version_type": "release",
        "date_published": "2026-11-01T10:00:00Z",
        "files": [
            {
                "url": url,
                "filename": file_name,
                "primary": True,
                "size": len(data),
                "hashes": {"sha512": hashlib.sha512(data).hexdigest()},
            }
        ],
        "dependencies": [
            {"project_id": required, "dependency_type": "required"} for required in requires
        ],
    }
    return version, url


def _jar_of(name: str) -> bytes:
    return _mod_bytes(_mod(name.casefold(), name=name))


class Modrinth:
    """Modrinth's API and CDN for the four performance mods."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.documents: dict[str, Any] = {
            "/v2/projects": [{"id": FABRIC_API_ID, "title": "Fabric API"}]
        }
        self.down = False
        for name, project_id in IDS.items():
            self.publish(project_id, name, _jar_of(name))

    def publish(
        self, project_id: str, name: str, data: bytes, *, requires: tuple[str, ...] = ()
    ) -> str:
        version, url = _published(project_id, name, data, requires=requires)
        self.files[url] = data
        self.documents[f"/v2/project/{project_id}/version"] = [version]
        return url

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if self.down:
            return httpx2.Response(503)
        data = self.files.get(str(request.url))
        if data is not None:
            return httpx2.Response(200, content=data)
        document = self.documents.get(request.url.path)
        if document is None:
            return httpx2.Response(404)
        return httpx2.Response(200, content=json.dumps(document).encode())


@pytest.fixture
def fake() -> Modrinth:
    return Modrinth()


def _install(fake: Modrinth, tmp_path: Path, **kwargs: Any) -> Any:
    transport = httpx2.MockTransport(fake)
    catalog = PluginCatalog(
        RemoteJson(build_http_client(transport=transport), JsonCache(tmp_path / "cache")),
        FABRIC_CATALOG,
    )
    server_dir = tmp_path / "server"
    server_dir.mkdir(exist_ok=True)
    return server_dir, install_performance_mods(
        catalog,
        build_http_client(transport=transport),
        server_dir,
        ServerSoftware.FABRIC,
        "1.21.4",
        **kwargs,
    )


# --------------------------------------------------------------------------- the table


def test_mods_for_each_loader() -> None:
    def names(software: ServerSoftware) -> list[str]:
        return [mod.name for mod in mods_for(software)]

    assert names(ServerSoftware.FABRIC) == ["Lithium", "FerriteCore", "Krypton", "ModernFix"]
    assert names(ServerSoftware.NEOFORGE) == ["Lithium", "FerriteCore", "ModernFix"]
    assert names(ServerSoftware.FORGE) == ["FerriteCore", "ModernFix"]
    assert mods_for(ServerSoftware.VANILLA) == ()
    assert mods_for(ServerSoftware.PAPER) == ()
    assert [mod.project_id for mod in PERFORMANCE_MODS] == [
        "gvQqBUqZ",
        "uXXizFIs",
        "fQEb0iXm",
        "nmDcB62a",
    ]


# --------------------------------------------------------------------------- installing


def test_installs_the_available_mods(fake: Modrinth, tmp_path: Path) -> None:
    fake.documents[f"/v2/project/{KRYPTON}/version"] = []

    server_dir, result = _install(fake, tmp_path)

    assert [item.name for item in result.installed] == ["Lithium", "FerriteCore", "ModernFix"]
    assert result.missing == ["Krypton"]
    assert result.failed == []
    jars = sorted(path.name for path in (server_dir / "mods").iterdir())
    assert jars == [
        "ferritecore-fabric-1.0.0.jar",
        "lithium-fabric-1.0.0.jar",
        "modernfix-fabric-1.0.0.jar",
    ]


def test_bad_checksum_is_a_failure(fake: Modrinth, tmp_path: Path) -> None:
    url = fake.publish(LITHIUM, "Lithium", _jar_of("Lithium"))
    fake.files[url] = _jar_of("Other")  # not what Modrinth's SHA-512 says

    server_dir, result = _install(fake, tmp_path)

    assert result.failed == ["Lithium"]
    assert [item.name for item in result.installed] == ["FerriteCore", "Krypton", "ModernFix"]
    assert not list(server_dir.glob(".*.part"))
    assert not (server_dir / "mods" / "lithium-fabric-1.0.0.jar").exists()


def test_not_a_mod_is_a_failure(fake: Modrinth, tmp_path: Path) -> None:
    fake.publish(FERRITE, "FerriteCore", _mod_bytes(None))  # a plugin.yml, no mod

    server_dir, result = _install(fake, tmp_path)

    assert result.failed == ["FerriteCore"]
    assert not (server_dir / "mods" / "ferritecore-fabric-1.0.0.jar").exists()


def test_required_dependency_is_installed(fake: Modrinth, tmp_path: Path) -> None:
    fake.publish(KRYPTON, "Krypton", _jar_of("Krypton"), requires=(FABRIC_API_ID,))
    fake.publish(FABRIC_API_ID, "Fabric API", _zip(FABRIC_API))

    server_dir, result = _install(fake, tmp_path)

    names = [item.name for item in result.installed]
    assert names == ["Lithium", "FerriteCore", "Krypton", "Fabric API", "ModernFix"]
    assert (server_dir / "mods" / "fabric-api-fabric-1.0.0.jar").is_file()


def test_present_mods_are_not_installed_again(fake: Modrinth, tmp_path: Path) -> None:
    fake.publish(KRYPTON, "Krypton", _jar_of("Krypton"), requires=(FABRIC_API_ID,))

    _, result = _install(fake, tmp_path, present={FABRIC_API_ID, LITHIUM})

    assert [item.name for item in result.installed] == ["FerriteCore", "Krypton", "ModernFix"]
    assert result.failed == []


def test_modrinth_down_is_a_failure(fake: Modrinth, tmp_path: Path) -> None:
    fake.down = True

    _, result = _install(fake, tmp_path)

    assert result.installed == []
    assert result.failed == ["Lithium", "FerriteCore", "Krypton", "ModernFix"]


# --------------------------------------------------------------------------- the install job


@pytest.fixture
def optimized(created: Any, setup: Setup) -> Any:
    """Modrinth with Fabric API and the four mods; Lithium needs Fabric API."""
    for name, project_id in IDS.items():
        version, url = _published(
            project_id,
            name,
            _jar_of(name),
            requires=(FABRIC_API_ID,) if project_id == LITHIUM else (),
        )
        created.files[url] = _jar_of(name)
        created.documents[f"/v2/project/{project_id}/version"] = [version]
    return created


def _optimize(client: TestClient, server_id: str) -> dict[str, Any]:
    installer: ServerInstaller = client.app.state.server_installer  # type: ignore[attr-defined]
    installer.start(server_id, performance=True)
    return _wait(client, server_id)


def _fabric(client: TestClient) -> str:
    server_id: str = _create(client, software="fabric", name="Fabric").json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    return server_id


def test_install_job_with_performance(client: TestClient, setup: Setup, optimized: Any) -> None:
    server_id = _fabric(client)  # Fabric API comes with it

    assert _optimize(client, server_id)["phase"] == "done"

    items = client.get(_url(server_id)).json()["items"]
    origins = sorted(item["origin"]["project_id"] for item in items if item["origin"])
    assert origins == sorted([FABRIC_API_ID, *IDS.values()])
    events = client.get("/api/v1/events").json()["items"]
    performance = next(event for event in events if event["kind"] == "mods.performance_installed")
    assert performance["level"] == "info"
    assert performance["message"] == (
        "Fabric : mods de performance installés : Lithium, FerriteCore, Krypton, ModernFix"
    )
    properties = read_properties(setup.servers_dir / server_id / "server.properties")
    assert properties["sync-chunk-writes"] == "false"
    assert properties["view-distance"] == "12"
    assert "simulation-distance" not in properties
    assert not list((setup.servers_dir / server_id).glob(".*.part"))


def test_missing_mods_are_named(client: TestClient, setup: Setup, optimized: Any) -> None:
    optimized.documents[f"/v2/project/{KRYPTON}/version"] = []
    server_id = _fabric(client)

    _optimize(client, server_id)

    message = next(
        event["message"]
        for event in client.get("/api/v1/events").json()["items"]
        if event["kind"] == "mods.performance_installed"
    )
    assert message == (
        "Fabric : mods de performance installés : Lithium, FerriteCore, ModernFix"
        " (sans version pour 26.3 : Krypton)"
    )


def test_reinstall_keeps_user_distance(client: TestClient, setup: Setup, optimized: Any) -> None:
    server_id = _fabric(client)
    _optimize(client, server_id)
    path = setup.servers_dir / server_id / "server.properties"
    path.write_text(
        path.read_text(encoding="ascii").replace("view-distance=12", "view-distance=8"),
        encoding="ascii",
    )

    assert _optimize(client, server_id)["phase"] == "done"

    assert read_properties(path)["view-distance"] == "8"
    assert read_properties(path)["sync-chunk-writes"] == "false"
    assert _events(client).count("mods.performance_failed") == 0  # all already there


def test_modrinth_down_still_installs(client: TestClient, setup: Setup, optimized: Any) -> None:
    server_id = _fabric(client)
    optimized.files.clear()
    optimized.documents.clear()

    assert _optimize(client, server_id)["phase"] == "done"

    assert client.get(f"/api/v1/servers/{server_id}").json()["install_state"] == "installed"
    events = client.get("/api/v1/events").json()["items"]
    failed = next(event for event in events if event["kind"] == "mods.performance_failed")
    assert failed["level"] == "warning"
    assert "installez-les depuis l'onglet Mods" in failed["message"]
    assert (
        read_properties(setup.servers_dir / server_id / "server.properties")["view-distance"]
        == "12"
    )


def test_without_performance_nothing_changes(
    client: TestClient, setup: Setup, optimized: Any
) -> None:
    server_id = _fabric(client)

    origins = [item["origin"]["project_id"] for item in client.get(_url(server_id)).json()["items"]]
    assert origins == [FABRIC_API_ID]
    properties = read_properties(setup.servers_dir / server_id / "server.properties")
    assert "view-distance" not in properties
    assert "mods.performance_installed" not in _events(client)
