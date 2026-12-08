import io
import json
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_java_selection import install_fake_runtime
from test_mod_install import LITHIUM, Modrinth
from test_mods import _mod
from test_neoforge_install import FakeInstaller
from test_neoforge_mods import MANIFEST, _toml
from test_plugins import _code, _jar
from test_server_create_api import Setup, _create, _events, _wait

from minecontrol.services.forge_install import launch_file
from minecontrol.services.forge_mods import FORGE_MODS, read_forge_mod
from minecontrol.services.plugins import PluginProblem, list_plugins
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

DESCRIPTOR = "META-INF/mods.toml"

JEI = """
modLoader = "javafml"
loaderVersion = "[47,)"
license = "MIT"

[[mods]]
modId = "jei"
version = "${file.jarVersion}"
displayName = "Just Enough Items"
authors = "mezz"
displayURL = "https://www.curseforge.com/minecraft/mc-mods/jei"

[[dependencies.jei]]
modId = "forge"
mandatory = true
versionRange = "[47,)"

[[dependencies.jei]]
modId = "minecraft"
mandatory = true
versionRange = "[1.20.1,1.20.2)"

[[dependencies.jei]]
modId = "configured"
mandatory = false
"""


def _nested(mod_id: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(DESCRIPTOR, _toml(mod_id))
    return buffer.getvalue()


# --------------------------------------------------------------------------- descriptor


def test_mods_toml_is_read(tmp_path: Path) -> None:
    info = read_forge_mod(
        _jar(tmp_path / "jei.jar", {DESCRIPTOR: JEI, "META-INF/MANIFEST.MF": MANIFEST})
    )

    assert (info.mod_id, info.name, info.version) == ("jei", "Just Enough Items", "19.21.0.247")
    assert info.authors == ["mezz"]
    assert (info.depend, info.soft_depend) == (["forge", "minecraft"], ["configured"])
    assert info.problem is None


@pytest.mark.parametrize(
    ("entries", "problem"),
    [
        ({"META-INF/neoforge.mods.toml": _toml("neo")}, PluginProblem.OTHER_LOADER),
        (
            {DESCRIPTOR: _toml("neo", ("neoforge", 'type = "required"'))},
            PluginProblem.OTHER_LOADER,
        ),
        ({"fabric.mod.json": _mod("sodium")}, PluginProblem.OTHER_LOADER),
        ({"quilt.mod.json": "{}"}, PluginProblem.OTHER_LOADER),
        ({"com/example/Library.class": b"x"}, PluginProblem.NO_DESCRIPTOR),
        ({DESCRIPTOR: "not = [toml"}, PluginProblem.INVALID_DESCRIPTOR),
    ],
)
def test_jars_that_are_not_forge_mods(
    tmp_path: Path, entries: dict[str, str | bytes], problem: PluginProblem
) -> None:
    assert read_forge_mod(_jar(tmp_path / "x.jar", entries)).problem is problem


def test_a_jar_for_both_loaders_is_a_forge_mod(tmp_path: Path) -> None:
    entries: dict[str, str | bytes] = {
        "META-INF/neoforge.mods.toml": _toml("both", ("neoforge", 'type = "required"')),
        DESCRIPTOR: _toml("both", ("forge", "mandatory = true")),
    }

    info = read_forge_mod(_jar(tmp_path / "both.jar", entries))

    assert (info.mod_id, info.problem, info.depend) == ("both", None, ["forge"])


def test_nested_mods_count_and_the_server_provides_forge(tmp_path: Path) -> None:
    mods = tmp_path / "mods"
    _jar(
        mods / "library.jar",
        {
            DESCRIPTOR: _toml("library"),
            "META-INF/jarjar/metadata.json": json.dumps(
                {"jars": [{"path": "META-INF/jarjar/mixinextras.jar"}]}
            ),
            "META-INF/jarjar/mixinextras.jar": _nested("mixinextras"),
        },
    )
    _jar(
        mods / "needs.jar",
        {DESCRIPTOR: _toml("needs", ("mixinextras", "mandatory = true"), ("forge", ""))},
    )
    _jar(mods / "missing.jar", {DESCRIPTOR: _toml("other", ("cloth_config", "mandatory = true"))})

    items = {item.file_name: item for item in list_plugins(tmp_path, FORGE_MODS)}

    assert items["library.jar"].provides == ["mixinextras"]
    assert items["needs.jar"].missing_dependencies == []
    assert items["missing.jar"].missing_dependencies == ["cloth_config"]


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def forge(client: TestClient, setup: Setup) -> dict[str, Any]:
    app: Any = client.app
    install_fake_runtime(app.state.runtimes.directory, "temurin-jdk-25.0.1-x64", 25)
    app.state.server_installer.popen = FakeInstaller(launch=launch_file("26.3", "66.1.9"))
    created: dict[str, Any] = _create(client, software="forge", name="Forge").json()
    _wait(client, created["id"])
    mods = setup.servers_dir / created["id"] / "mods"
    _jar(mods / "jei.jar", {DESCRIPTOR: JEI})
    _jar(mods / "neo.jar", {"META-INF/neoforge.mods.toml": _toml("neo")})
    return created


def _url(server: dict[str, Any]) -> str:
    return f"/api/v1/servers/{server['id']}/mods"


def test_api_lists_the_mods_of_a_forge_server(client: TestClient, forge: dict[str, Any]) -> None:
    body = client.get(_url(forge)).json()

    assert body["supported"]
    items = {item["file_name"]: item for item in body["items"]}
    assert (items["jei.jar"]["mod_id"], items["jei.jar"]["name"]) == ("jei", "Just Enough Items")
    assert items["jei.jar"]["missing_dependencies"] == []  # forge, minecraft: the server
    assert items["neo.jar"]["problem"] == "other_loader"


def test_a_forge_mod_can_be_disabled(
    client: TestClient, setup: Setup, forge: dict[str, Any]
) -> None:
    response = client.put(f"{_url(forge)}/state", json={"file_name": "jei.jar", "enabled": False})

    assert response.status_code == 200
    assert (setup.servers_dir / forge["id"] / "mods" / "jei.jar.disabled").is_file()
    assert _events(client)[0] == "mods.disabled"


def test_a_forge_server_has_no_plugins(client: TestClient, forge: dict[str, Any]) -> None:
    body = client.get(f"/api/v1/servers/{forge['id']}/plugins").json()

    assert body["supported"] is False


# --------------------------------------------------------------------------- Modrinth


def _forge_jar(mod_id: str, version: str = "1.0") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(DESCRIPTOR, _toml(mod_id).replace('"1.0"', f'"{version}"'))
    return buffer.getvalue()


def _neoforge_jar(mod_id: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("META-INF/neoforge.mods.toml", _toml(mod_id))
    return buffer.getvalue()


@pytest.fixture
def modrinth() -> Modrinth:
    fake = Modrinth()
    fake.publish(_forge_jar("lithium"))
    return fake


@pytest.fixture
def online(client: TestClient, forge: dict[str, Any], modrinth: Modrinth, tmp_path: Path) -> str:
    app: Any = client.app
    http = build_http_client(transport=httpx2.MockTransport(modrinth))
    app.state.remote = RemoteJson(http, JsonCache(tmp_path / "mod-cache"))
    return str(forge["id"])


def _install(client: TestClient, server_id: str) -> httpx2.Response:
    body = {"source": "modrinth", "project_id": LITHIUM, "version_id": "lith0001"}
    return client.post(f"/api/v1/servers/{server_id}/mods/install", json=body)


def test_the_catalogue_searches_forge_mods(
    client: TestClient, online: str, modrinth: Modrinth
) -> None:
    body = client.get(f"/api/v1/servers/{online}/mods/catalog").json()
    client.get(f"/api/v1/servers/{online}/mods/catalog/{LITHIUM}/versions")

    assert [item["name"] for item in body["items"]] == ["Lithium", "Simple Voice Chat"]
    facets = json.loads(modrinth.params("/v2/search")["facets"])
    assert ["categories:forge"] in facets
    assert ["server_side!=unsupported"] in facets
    loaders = modrinth.params(f"/v2/project/{LITHIUM}/version")["loaders"]
    assert json.loads(loaders) == ["forge"]


def test_install_and_update_a_forge_mod(
    client: TestClient, setup: Setup, online: str, modrinth: Modrinth
) -> None:
    mods = setup.servers_dir / online / "mods"

    installed = _install(client, online)
    modrinth.publish(_forge_jar("lithium"), newer=_forge_jar("lithium", "0.15.2"))
    (check,) = client.get(f"/api/v1/servers/{online}/mods/updates").json()["items"]
    updated = client.post(
        f"/api/v1/servers/{online}/mods/update",
        json={"file_name": "lithium-fabric-0.15.1.jar", "version_id": "lith0002"},
    )

    assert installed.status_code == 200
    item = next(i for i in installed.json()["items"] if i["file_name"].startswith("lithium"))
    assert (item["mod_id"], item["origin"]["project_id"]) == ("lithium", LITHIUM)
    assert check["latest"]["version_id"] == "lith0002"
    assert updated.status_code == 200
    assert (mods / "lithium-fabric-0.15.2.jar").is_file()
    assert not (mods / "lithium-fabric-0.15.1.jar").exists()


def test_a_neoforge_jar_is_never_installed_on_forge(
    client: TestClient, setup: Setup, online: str, modrinth: Modrinth
) -> None:
    modrinth.publish(_neoforge_jar("lithium"))

    response = _install(client, online)

    assert (response.status_code, _code(response)) == (503, "package_invalid")
    assert not (setup.servers_dir / online / "mods" / "lithium-fabric-0.15.1.jar").exists()
