import sys
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from links import link
from test_server_create_api import Setup, _create, _events, _wait

from minecontrol.services.plugins import (
    MAX_DESCRIPTOR_BYTES,
    PluginProblem,
    list_plugins,
    read_descriptor,
    read_plugin,
)

PLUGIN_YML = """
name: Essentials
version: 1.10
main: com.earth2me.essentials.Essentials
author: snowleo
authors: [ementalo, snowleo, KHobbits]
description: Commands for everyone.
website: https://essentialsx.net
api-version: '1.13'
depend: [Vault]
softdepend: [LuckPerms]
"""

PAPER_PLUGIN_YML = """
name: Modern
version: 2.0.0
main: dev.example.Modern
api-version: '1.21'
dependencies:
  server:
    Vault:
      load: BEFORE
      required: true
    PlaceholderAPI:
      load: BEFORE
      required: false
"""


def _jar(path: Path, entries: Mapping[str, str | bytes]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return path


# --------------------------------------------------------------------------- descriptors


def test_plugin_yml_is_read_as_plain_strings(tmp_path: Path) -> None:
    info = read_plugin(_jar(tmp_path / "EssentialsX.jar", {"plugin.yml": PLUGIN_YML}))

    assert info.enabled
    assert (info.name, info.version, info.api_version) == ("Essentials", "1.10", "1.13")
    assert info.authors == ["ementalo", "snowleo", "KHobbits"]
    assert info.depend == ["Vault"]
    assert info.soft_depend == ["LuckPerms"]
    assert info.website == "https://essentialsx.net"
    assert not info.paper_plugin
    assert info.problem is None


def test_paper_plugin_yml_comes_first(tmp_path: Path) -> None:
    jar = _jar(
        tmp_path / "Modern.jar",
        {"plugin.yml": PLUGIN_YML, "paper-plugin.yml": PAPER_PLUGIN_YML},
    )

    info = read_plugin(jar)

    assert (info.name, info.paper_plugin) == ("Modern", True)
    assert info.depend == ["Vault"]
    assert info.soft_depend == ["PlaceholderAPI"]


def test_early_paper_dependency_list(tmp_path: Path) -> None:
    yml = """
name: Old
version: 1
dependencies:
  - name: Vault
  - name: Opt
    required: false
"""

    info = read_plugin(_jar(tmp_path / "Old.jar", {"paper-plugin.yml": yml}))

    assert (info.depend, info.soft_depend) == (["Vault"], ["Opt"])


def test_a_yaml_object_tag_is_never_constructed(tmp_path: Path) -> None:
    yml = "name: !!python/object/apply:os.system ['echo pwned']\nversion: 1\n"

    descriptor, _paper, problem = read_descriptor(_jar(tmp_path / "Evil.jar", {"plugin.yml": yml}))

    assert problem is None
    assert descriptor is not None
    assert descriptor["name"] == ["echo pwned"]  # a plain list, nothing run


@pytest.mark.parametrize(
    ("entries", "problem"),
    [
        ({"META-INF/MANIFEST.MF": "Manifest-Version: 1.0\n"}, PluginProblem.NO_DESCRIPTOR),
        ({"plugin.yml": "name: [unclosed\n"}, PluginProblem.INVALID_DESCRIPTOR),
        ({"plugin.yml": "- a list\n- not a map\n"}, PluginProblem.INVALID_DESCRIPTOR),
        ({"plugin.yml": "a: b\n" * (MAX_DESCRIPTOR_BYTES // 4)}, PluginProblem.INVALID_DESCRIPTOR),
        ({"sub/plugin.yml": PLUGIN_YML}, PluginProblem.NO_DESCRIPTOR),
    ],
)
def test_unreadable_descriptors(
    tmp_path: Path, entries: dict[str, str], problem: PluginProblem
) -> None:
    info = read_plugin(_jar(tmp_path / "x.jar", entries))

    assert info.problem is problem
    assert info.name is None


def test_a_file_that_is_not_a_jar(tmp_path: Path) -> None:
    path = tmp_path / "fake.jar"
    path.write_bytes(b"not a zip")

    assert read_plugin(path).problem is PluginProblem.INVALID_JAR


# --------------------------------------------------------------------------- listing


def test_list_flags_disabled_missing_dependencies_and_duplicates(tmp_path: Path) -> None:
    plugins = tmp_path / "plugins"
    _jar(plugins / "EssentialsX.jar", {"plugin.yml": PLUGIN_YML})  # needs Vault
    _jar(plugins / "Vault.jar.disabled", {"plugin.yml": "name: Vault\nversion: 1\n"})
    _jar(plugins / "a-copy.jar", {"plugin.yml": "name: Twice\nversion: 1\n"})
    _jar(plugins / "b-copy.JAR", {"plugin.yml": "name: twice\nversion: 2\n"})
    (plugins / "config.yml").write_text("x: 1\n")
    (plugins / "Folder.jar").mkdir()
    outside = tmp_path / "outside"
    _jar(outside / "Hidden.jar", {"plugin.yml": "name: Hidden\nversion: 1\n"})
    link(outside, plugins / "linked.jar")

    found = {plugin.file_name: plugin for plugin in list_plugins(tmp_path)}

    assert list(found) == ["a-copy.jar", "b-copy.JAR", "EssentialsX.jar", "Vault.jar.disabled"]
    assert found["EssentialsX.jar"].missing_dependencies == ["Vault"]  # disabled: not there
    assert not found["Vault.jar.disabled"].enabled
    assert found["a-copy.jar"].duplicate
    assert found["b-copy.JAR"].duplicate
    assert not found["EssentialsX.jar"].duplicate


def test_no_plugins_folder(tmp_path: Path) -> None:
    assert list_plugins(tmp_path) == []


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


def _server(client: TestClient, software: str) -> dict[str, Any]:
    created: dict[str, Any] = _create(client, software=software, name=software).json()
    _wait(client, created["id"])
    return created


@pytest.fixture
def paper(client: TestClient, setup: Setup) -> dict[str, Any]:
    server = _server(client, "paper")
    plugins = setup.servers_dir / server["id"] / "plugins"
    _jar(plugins / "EssentialsX.jar", {"plugin.yml": PLUGIN_YML})
    _jar(plugins / "Vault.jar", {"plugin.yml": "name: Vault\nversion: 1.7.3\n"})
    return server


def _url(server: dict[str, Any]) -> str:
    return f"/api/v1/servers/{server['id']}/plugins"


def _code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


def _plugins_dir(setup: Setup, server: dict[str, Any]) -> Path:
    server_id: str = server["id"]
    return setup.servers_dir / server_id / "plugins"


def test_api_lists_the_plugins(client: TestClient, paper: dict[str, Any]) -> None:
    body = client.get(_url(paper)).json()

    assert body["supported"]
    assert body["status"] == "stopped"
    assert [item["file_name"] for item in body["items"]] == ["EssentialsX.jar", "Vault.jar"]
    assert body["items"][0]["name"] == "Essentials"
    assert body["items"][0]["missing_dependencies"] == []


def test_vanilla_has_no_plugins(client: TestClient, setup: Setup) -> None:
    vanilla = _server(client, "vanilla")

    listing = client.get(_url(vanilla))
    change = client.put(f"{_url(vanilla)}/state", json={"file_name": "a.jar", "enabled": False})

    assert (listing.json()["supported"], listing.json()["items"]) == (False, [])
    assert _code(change) == "plugins_not_supported"


def test_disable_then_enable(client: TestClient, setup: Setup, paper: dict[str, Any]) -> None:
    folder = _plugins_dir(setup, paper)

    disabled = client.put(f"{_url(paper)}/state", json={"file_name": "Vault.jar", "enabled": False})

    assert disabled.status_code == 200
    assert (folder / "Vault.jar.disabled").is_file()
    assert not (folder / "Vault.jar").exists()
    items = {item["file_name"]: item for item in disabled.json()["items"]}
    assert items["EssentialsX.jar"]["missing_dependencies"] == ["Vault"]
    assert _events(client)[0] == "plugins.disabled"

    enabled = client.put(
        f"{_url(paper)}/state", json={"file_name": "Vault.jar.disabled", "enabled": True}
    )

    assert enabled.status_code == 200
    assert (folder / "Vault.jar").is_file()
    assert _events(client)[0] == "plugins.enabled"


def test_disable_refused_when_the_target_exists(
    client: TestClient, setup: Setup, paper: dict[str, Any]
) -> None:
    (_plugins_dir(setup, paper) / "Vault.jar.disabled").write_bytes(b"older")

    response = client.put(f"{_url(paper)}/state", json={"file_name": "Vault.jar", "enabled": False})

    assert _code(response) == "file_exists"
    assert (_plugins_dir(setup, paper) / "Vault.jar").is_file()


def test_delete_needs_the_file_name(
    client: TestClient, setup: Setup, paper: dict[str, Any]
) -> None:
    folder = _plugins_dir(setup, paper)
    (folder / "Vault").mkdir()
    (folder / "Vault" / "config.yml").write_text("x: 1\n")

    wrong = client.delete(_url(paper), params={"file": "Vault.jar", "confirm": "vault.jar"})
    right = client.delete(_url(paper), params={"file": "Vault.jar", "confirm": "Vault.jar"})

    assert _code(wrong) == "confirmation_mismatch"
    assert right.status_code == 200
    assert not (folder / "Vault.jar").exists()
    assert (folder / "Vault" / "config.yml").is_file()  # its settings stay
    assert _events(client)[0] == "plugins.deleted"


@pytest.mark.parametrize(
    ("file_name", "status", "code"),
    [
        ("../server.jar", 422, "invalid_path"),
        ("notes.txt", 422, "not_a_plugin"),
        ("Missing.jar", 404, "plugin_not_found"),
    ],
)
def test_change_errors(
    client: TestClient, paper: dict[str, Any], file_name: str, status: int, code: str
) -> None:
    response = client.put(f"{_url(paper)}/state", json={"file_name": file_name, "enabled": False})

    assert response.status_code == status
    assert _code(response) == code


@pytest.mark.skipif(sys.platform != "win32", reason="Linux never refuses to share a file")
def test_a_loaded_plugin_is_reported_in_use(
    client: TestClient, setup: Setup, paper: dict[str, Any]
) -> None:
    with (_plugins_dir(setup, paper) / "Vault.jar").open("rb"):  # as a running server holds it
        response = client.put(
            f"{_url(paper)}/state", json={"file_name": "Vault.jar", "enabled": False}
        )

    assert response.status_code == 409
    assert _code(response) == "server_files_in_use"


def test_nothing_changes_during_a_backup(
    client: TestClient, paper: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    app: Any = client.app
    monkeypatch.setattr(app.state.backups, "busy", lambda _id: True)

    response = client.delete(_url(paper), params={"file": "Vault.jar", "confirm": "Vault.jar"})

    assert _code(response) == "backup_running"
