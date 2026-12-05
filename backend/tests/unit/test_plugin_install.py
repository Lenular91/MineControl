import hashlib
import io
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_plugin_catalog import PluginSources, _modrinth_version
from test_plugins import _code, _jar, _server
from test_server_create_api import Setup, _events

from minecontrol.db.database import Database
from minecontrol.db.models import InstalledPlugin
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

MODRINTH_URL = "https://cdn.modrinth.com/data/LuckPrms/versions/v1/LuckPerms-5.5.0.jar"
HANGAR_URL = "https://hangarcdn.papermc.io/plugins/HelpChat/PlaceholderAPI/versions/2.11.6/PAPER/PlaceholderAPI-2.11.6.jar"


def _plugin_bytes(name: str, entries: dict[str, str] | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for entry, data in (entries or {"plugin.yml": f"name: {name}\nversion: 1\n"}).items():
            archive.writestr(entry, data)
    return buffer.getvalue()


class Catalogue(PluginSources):
    """The catalogue fake, plus the jars on the sources' file hosts."""

    def __init__(self) -> None:
        super().__init__()
        self.files: dict[str, bytes] = {}
        self.publish_modrinth(_plugin_bytes("LuckPerms"))
        self.publish_hangar(_plugin_bytes("PlaceholderAPI"))

    def publish_modrinth(self, data: bytes, *, digest: str | None = None) -> None:
        self.files[MODRINTH_URL] = data
        version = _modrinth_version()
        version["files"][0].update(
            size=len(data), hashes={"sha512": digest or hashlib.sha512(data).hexdigest()}
        )
        self.documents["/v2/project/LuckPrms/version"] = [version]

    def publish_hangar(self, data: bytes) -> None:
        self.files[HANGAR_URL] = data
        versions = self.documents["/api/v1/projects/PlaceholderAPI/versions"]["result"]
        versions[0]["downloads"]["PAPER"]["fileInfo"].update(
            sizeBytes=len(data), sha256Hash=hashlib.sha256(data).hexdigest()
        )

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        data = self.files.get(str(request.url))
        if data is not None:
            self.requests.append(request.url)
            return httpx2.Response(200, content=data)
        return super().__call__(request)


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def catalogue() -> Catalogue:
    return Catalogue()


@pytest.fixture
def paper(client: TestClient, setup: Setup, catalogue: Catalogue, tmp_path: Path) -> str:
    server_id: str = _server(client, "paper")["id"]
    app: Any = client.app
    http = build_http_client(transport=httpx2.MockTransport(catalogue))
    app.state.remote = RemoteJson(http, JsonCache(tmp_path / "plugin-cache"))
    return server_id


def _install(client: TestClient, server_id: str, **body: str) -> httpx2.Response:
    payload = {"source": "modrinth", "project_id": "LuckPrms", "version_id": "v1aaaaaa", **body}
    return client.post(f"/api/v1/servers/{server_id}/plugins/install", json=payload)


def _plugins(setup: Setup, server_id: str) -> Path:
    return setup.servers_dir / server_id / "plugins"


def _rows(client: TestClient) -> list[InstalledPlugin]:
    app: Any = client.app
    database: Database = app.state.database
    with database.session() as session:
        return list(session.query(InstalledPlugin))


def _uploads(client: TestClient) -> list[Path]:
    app: Any = client.app
    folder: Path = app.state.layout.cache_dir / "uploads"
    return list(folder.iterdir()) if folder.is_dir() else []


def test_install_from_modrinth(client: TestClient, setup: Setup, paper: str) -> None:
    response = _install(client, paper)

    assert response.status_code == 200
    body = response.json()
    assert body["installed"] == "LuckPerms-5.5.0.jar"
    assert (_plugins(setup, paper) / "LuckPerms-5.5.0.jar").is_file()
    (item,) = body["items"]
    assert item["name"] == "LuckPerms"
    assert item["origin"] == {
        "source": "modrinth",
        "project_id": "LuckPrms",
        "project_name": "LuckPerms",
        "version_id": "v1aaaaaa",
        "version_name": "5.5.0",
    }
    assert body["missing_dependencies"] == [{"name": "Vault", "project_id": "VaultApi"}]
    (row,) = _rows(client)
    assert (row.algorithm, row.file_name) == ("sha512", "LuckPerms-5.5.0.jar")
    assert _events(client)[0] == "plugins.installed"
    assert _uploads(client) == []


def test_install_from_hangar_with_its_dependency_present(
    client: TestClient, setup: Setup, paper: str
) -> None:
    _jar(_plugins(setup, paper) / "Vault.jar", {"plugin.yml": "name: Vault\nversion: 1\n"})

    response = _install(
        client, paper, source="hangar", project_id="PlaceholderAPI", version_id="2.11.6"
    )

    assert response.status_code == 200
    assert response.json()["missing_dependencies"] == []
    assert (_plugins(setup, paper) / "PlaceholderAPI-2.11.6.jar").is_file()
    assert _rows(client)[0].algorithm == "sha256"


def test_a_corrupted_download_is_never_installed(
    client: TestClient, setup: Setup, paper: str, catalogue: Catalogue
) -> None:
    catalogue.publish_modrinth(_plugin_bytes("LuckPerms"), digest="00" * 64)

    response = _install(client, paper)

    assert (response.status_code, _code(response)) == (503, "checksum_mismatch")
    assert not (_plugins(setup, paper) / "LuckPerms-5.5.0.jar").exists()
    assert _rows(client) == []
    assert _uploads(client) == []


def test_a_jar_without_descriptor_is_refused(
    client: TestClient, setup: Setup, paper: str, catalogue: Catalogue
) -> None:
    catalogue.publish_modrinth(_plugin_bytes("x", {"META-INF/MANIFEST.MF": "x"}))

    response = _install(client, paper)

    assert (response.status_code, _code(response)) == (503, "package_invalid")
    assert not _plugins(setup, paper).exists() or not any(_plugins(setup, paper).iterdir())


def test_an_external_version_cannot_be_installed(client: TestClient, paper: str) -> None:
    response = _install(
        client, paper, source="hangar", project_id="PlaceholderAPI", version_id="3.0.0"
    )

    assert (response.status_code, _code(response)) == (422, "plugin_not_installable")


def test_an_unknown_version(client: TestClient, paper: str) -> None:
    response = _install(client, paper, version_id="nope")

    assert (response.status_code, _code(response)) == (404, "plugin_version_not_found")


def test_installed_once_until_its_jar_is_removed(
    client: TestClient, setup: Setup, paper: str
) -> None:
    _install(client, paper)
    client.put(
        f"/api/v1/servers/{paper}/plugins/state",
        json={"file_name": "LuckPerms-5.5.0.jar", "enabled": False},
    )

    again = _install(client, paper)

    assert (again.status_code, _code(again)) == (409, "plugin_already_installed")
    listing = client.get(f"/api/v1/servers/{paper}/plugins").json()
    assert listing["items"][0]["origin"]["project_id"] == "LuckPrms"  # disabled, still known

    (_plugins(setup, paper) / "LuckPerms-5.5.0.jar.disabled").unlink()  # removed by hand

    assert _install(client, paper).status_code == 200
    assert len(_rows(client)) == 1


def test_delete_forgets_the_origin(client: TestClient, paper: str) -> None:
    _install(client, paper)

    client.delete(
        f"/api/v1/servers/{paper}/plugins",
        params={"file": "LuckPerms-5.5.0.jar", "confirm": "LuckPerms-5.5.0.jar"},
    )

    assert _rows(client) == []


def test_the_same_plugin_added_by_hand(client: TestClient, setup: Setup, paper: str) -> None:
    _jar(_plugins(setup, paper) / "lp-old.jar", {"plugin.yml": "name: luckperms\nversion: 4\n"})

    response = _install(client, paper)

    assert (response.status_code, _code(response)) == (409, "plugin_already_present")
    assert not (_plugins(setup, paper) / "LuckPerms-5.5.0.jar").exists()


def test_a_file_with_the_same_name(client: TestClient, setup: Setup, paper: str) -> None:
    _plugins(setup, paper).mkdir(parents=True, exist_ok=True)
    (_plugins(setup, paper) / "LuckPerms-5.5.0.jar.disabled").write_bytes(b"older")

    response = _install(client, paper)

    assert (response.status_code, _code(response)) == (409, "file_exists")


def test_vanilla_cannot_install(client: TestClient, setup: Setup, catalogue: Catalogue) -> None:
    vanilla: str = _server(client, "vanilla")["id"]

    response = _install(client, vanilla)

    assert (response.status_code, _code(response)) == (422, "plugins_not_supported")
