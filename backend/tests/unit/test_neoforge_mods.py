import io
import json
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_java_selection import install_fake_runtime
from test_mod_install import LITHIUM, LITHIUM_JAR, Modrinth
from test_mods import _mod
from test_neoforge_install import FakeInstaller
from test_plugins import _code, _jar
from test_server_create_api import Setup, _create, _events, _wait

from minecontrol.services.mods import MAX_NESTED_BYTES
from minecontrol.services.neoforge_mods import NEOFORGE_MODS, read_neoforge_mod
from minecontrol.services.plugins import PluginProblem, list_plugins
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

DESCRIPTOR = "META-INF/neoforge.mods.toml"

JEI = """
modLoader = "javafml"
loaderVersion = "[4,)"
license = "MIT"
issueTrackerURL = "https://github.com/mezz/JustEnoughItems/issues"

[[mods]]
modId = "jei"
version = "${file.jarVersion}"
displayName = "Just Enough Items"
description = '''
View items and recipes.
'''
authors = "mezz"
displayURL = "https://modrinth.com/mod/jei"

[[mods]]
modId = "jei_api"
version = "1.0"

[[dependencies.jei]]
modId = "neoforge"
type = "required"
versionRange = "[21.1,)"

[[dependencies.jei]]
modId = "minecraft"
type = "required"
versionRange = "[1.21.1,1.21.2)"

[[dependencies.jei]]
modId = "cloth_config"
type = "optional"

[[dependencies.jei]]
modId = "controlling"
type = "required"
side = "CLIENT"
"""

MANIFEST = "Manifest-Version: 1.0\r\nImplementation-Version: 19.21.0.247\r\n"


def _toml(mod_id: str, *dependencies: tuple[str, str]) -> str:
    text = f'[[mods]]\nmodId = "{mod_id}"\nversion = "1.0"\n'
    for dependency, kind in dependencies:
        text += f'[[dependencies.{mod_id}]]\nmodId = "{dependency}"\n{kind}\n'
    return text


def _nested(mod_id: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(DESCRIPTOR, _toml(mod_id))
    return buffer.getvalue()


ARCHITECTURY: dict[str, str | bytes] = {
    DESCRIPTOR: _toml("architectury"),
    "META-INF/jarjar/metadata.json": json.dumps(
        {
            "jars": [
                {"path": "META-INF/jarjar/mixinextras.jar"},
                {"path": "META-INF/jarjar/missing.jar"},
                {"path": "META-INF/jarjar/broken.jar"},
            ]
        }
    ),
    "META-INF/jarjar/mixinextras.jar": _nested("mixinextras"),
    "META-INF/jarjar/broken.jar": b"not a zip",
}


# --------------------------------------------------------------------------- descriptor


def test_neoforge_mods_toml_is_read(tmp_path: Path) -> None:
    info = read_neoforge_mod(
        _jar(tmp_path / "jei.jar", {DESCRIPTOR: JEI, "META-INF/MANIFEST.MF": MANIFEST})
    )

    assert (info.mod_id, info.name, info.version) == ("jei", "Just Enough Items", "19.21.0.247")
    assert info.description == "View items and recipes."
    assert info.authors == ["mezz"]
    assert info.website == "https://modrinth.com/mod/jei"
    assert info.depend == ["neoforge", "minecraft"]  # the players' side is not checked
    assert info.soft_depend == ["cloth_config"]
    assert info.provides == ["jei_api"]
    assert not info.client_only
    assert info.problem is None


def test_an_unresolved_jar_version_is_unknown(tmp_path: Path) -> None:
    info = read_neoforge_mod(_jar(tmp_path / "jei.jar", {DESCRIPTOR: JEI}))

    assert info.version is None


def test_older_files_say_mandatory(tmp_path: Path) -> None:
    descriptor = _toml(
        "old", ("neoforge", "mandatory = true"), ("ftb", "mandatory = false"), ("x", "")
    )
    info = read_neoforge_mod(_jar(tmp_path / "old.jar", {"META-INF/mods.toml": descriptor}))

    assert (info.mod_id, info.name, info.problem) == ("old", "old", None)
    assert (info.depend, info.soft_depend) == (["neoforge", "x"], ["ftb"])


def test_nested_mods_are_provided(tmp_path: Path) -> None:
    info = read_neoforge_mod(_jar(tmp_path / "architectury.jar", ARCHITECTURY))

    assert info.provides == ["mixinextras"]


def test_a_huge_nested_jar_is_not_read(tmp_path: Path) -> None:
    jar = _jar(
        tmp_path / "big.jar",
        {
            DESCRIPTOR: _toml("big"),
            "META-INF/jarjar/metadata.json": '{"jars": [{"path": "huge.jar"}]}',
            "huge.jar": b"\0" * (MAX_NESTED_BYTES + 1),
        },
    )

    assert read_neoforge_mod(jar).provides == []


@pytest.mark.parametrize(
    ("entries", "problem"),
    [
        ({"fabric.mod.json": _mod("sodium")}, PluginProblem.OTHER_LOADER),
        ({"quilt.mod.json": "{}"}, PluginProblem.OTHER_LOADER),
        (
            {"META-INF/mods.toml": _toml("forgemod", ("forge", 'type = "required"'))},
            PluginProblem.OTHER_LOADER,
        ),
        ({"com/example/Library.class": b"x"}, PluginProblem.NO_DESCRIPTOR),
        ({DESCRIPTOR: "not = [toml"}, PluginProblem.INVALID_DESCRIPTOR),
        ({DESCRIPTOR: 'modLoader = "javafml"'}, PluginProblem.INVALID_DESCRIPTOR),
        ({DESCRIPTOR: "[[mods]]\nversion = '1'"}, PluginProblem.INVALID_DESCRIPTOR),
    ],
)
def test_jars_that_are_not_neoforge_mods(
    tmp_path: Path, entries: dict[str, str | bytes], problem: PluginProblem
) -> None:
    assert read_neoforge_mod(_jar(tmp_path / "x.jar", entries)).problem is problem


def test_a_legacy_file_for_both_loaders_is_a_neoforge_mod(tmp_path: Path) -> None:
    descriptor = _toml("both", ("forge", 'type = "optional"'), ("neoforge", 'type = "optional"'))

    info = read_neoforge_mod(_jar(tmp_path / "both.jar", {"META-INF/mods.toml": descriptor}))

    assert info.problem is None


def test_a_file_that_is_not_a_jar(tmp_path: Path) -> None:
    path = tmp_path / "broken.jar"
    path.write_bytes(b"not a zip")

    assert read_neoforge_mod(path).problem is PluginProblem.INVALID_JAR


def test_dependencies_count_ids_nested_jars_and_the_server_itself(tmp_path: Path) -> None:
    mods = tmp_path / "mods"
    _jar(mods / "architectury.jar", ARCHITECTURY)
    _jar(
        mods / "needs.jar",
        {
            DESCRIPTOR: _toml(
                "needs",
                ("mixinextras", 'type = "required"'),
                ("neoforge", 'type = "required"'),
                ("minecraft", 'type = "required"'),
            )
        },
    )
    _jar(mods / "missing.jar", {DESCRIPTOR: _toml("other", ("cloth_config", 'type = "required"'))})

    items = {item.file_name: item for item in list_plugins(tmp_path, NEOFORGE_MODS)}

    assert items["needs.jar"].missing_dependencies == []
    assert items["missing.jar"].missing_dependencies == ["cloth_config"]


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def neoforge(client: TestClient, setup: Setup) -> dict[str, Any]:
    app: Any = client.app
    install_fake_runtime(app.state.runtimes.directory, "temurin-jdk-25.0.1-x64", 25)
    app.state.server_installer.popen = FakeInstaller()
    created: dict[str, Any] = _create(client, software="neoforge", name="Neo").json()
    _wait(client, created["id"])
    mods = setup.servers_dir / created["id"] / "mods"
    _jar(mods / "jei.jar", {DESCRIPTOR: JEI})
    _jar(mods / "sodium.jar", {"fabric.mod.json": _mod("sodium")})
    return created


def _url(server: dict[str, Any]) -> str:
    return f"/api/v1/servers/{server['id']}/mods"


def test_api_lists_the_mods_of_a_neoforge_server(
    client: TestClient, neoforge: dict[str, Any]
) -> None:
    body = client.get(_url(neoforge)).json()

    assert body["supported"]
    items = {item["file_name"]: item for item in body["items"]}
    assert (items["jei.jar"]["mod_id"], items["jei.jar"]["name"]) == ("jei", "Just Enough Items")
    assert items["jei.jar"]["missing_dependencies"] == []
    assert items["sodium.jar"]["problem"] == "other_loader"


def test_a_neoforge_mod_can_be_disabled(
    client: TestClient, setup: Setup, neoforge: dict[str, Any]
) -> None:
    response = client.put(
        f"{_url(neoforge)}/state", json={"file_name": "jei.jar", "enabled": False}
    )

    assert response.status_code == 200
    assert (setup.servers_dir / neoforge["id"] / "mods" / "jei.jar.disabled").is_file()
    assert _events(client)[0] == "mods.disabled"


def test_a_neoforge_server_has_no_plugins(client: TestClient, neoforge: dict[str, Any]) -> None:
    body = client.get(f"/api/v1/servers/{neoforge['id']}/plugins").json()

    assert body["supported"] is False


# --------------------------------------------------------------------------- Modrinth


def _neoforge_jar(mod_id: str, version: str = "1.0") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(DESCRIPTOR, _toml(mod_id).replace('"1.0"', f'"{version}"'))
    return buffer.getvalue()


@pytest.fixture
def modrinth() -> Modrinth:
    fake = Modrinth()
    fake.publish(_neoforge_jar("lithium"))
    return fake


@pytest.fixture
def online(client: TestClient, neoforge: dict[str, Any], modrinth: Modrinth, tmp_path: Path) -> str:
    app: Any = client.app
    http = build_http_client(transport=httpx2.MockTransport(modrinth))
    app.state.remote = RemoteJson(http, JsonCache(tmp_path / "mod-cache"))
    return str(neoforge["id"])


def _install(client: TestClient, server_id: str) -> httpx2.Response:
    body = {"source": "modrinth", "project_id": LITHIUM, "version_id": "lith0001"}
    return client.post(f"/api/v1/servers/{server_id}/mods/install", json=body)


def test_the_catalogue_searches_neoforge_mods(
    client: TestClient, online: str, modrinth: Modrinth
) -> None:
    body = client.get(f"/api/v1/servers/{online}/mods/catalog").json()
    client.get(f"/api/v1/servers/{online}/mods/catalog/{LITHIUM}/versions")

    assert [item["name"] for item in body["items"]] == ["Lithium", "Simple Voice Chat"]
    facets = json.loads(modrinth.params("/v2/search")["facets"])
    assert ["categories:neoforge"] in facets
    assert ["server_side!=unsupported"] in facets
    loaders = modrinth.params(f"/v2/project/{LITHIUM}/version")["loaders"]
    assert json.loads(loaders) == ["neoforge"]


def test_install_and_update_a_neoforge_mod(
    client: TestClient, setup: Setup, online: str, modrinth: Modrinth
) -> None:
    mods = setup.servers_dir / online / "mods"

    installed = _install(client, online)
    modrinth.publish(_neoforge_jar("lithium"), newer=_neoforge_jar("lithium", "0.15.2"))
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


def test_a_fabric_jar_is_never_installed_on_neoforge(
    client: TestClient, setup: Setup, online: str, modrinth: Modrinth
) -> None:
    modrinth.publish(LITHIUM_JAR)

    response = _install(client, online)

    assert (response.status_code, _code(response)) == (503, "package_invalid")
    assert not (setup.servers_dir / online / "mods" / "lithium-fabric-0.15.1.jar").exists()
