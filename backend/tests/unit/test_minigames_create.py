"""Creating a minigames server: Paper, four pinned plugins, their settings and
the data pack that draws the lobby (ADR 0053)."""

import io
import zipfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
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
from test_server_import import _import, _package
from test_worlds import LEVEL

from minecontrol.api.deps import get_lifecycle
from minecontrol.services import minigames
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.lifecycle import ServerStatus, StatusView
from minecontrol.services.minigames import (
    DATAPACK,
    MinigamesBundle,
    SettingsPatch,
    minigames_bundle,
    patch_settings,
)
from minecontrol.services.server_import import ImportPhase
from minecontrol.services.server_package import PackageSettings
from minecontrol.services.server_properties import read_properties, update_properties


def _shipped(bundle: MinigamesBundle, project_id: str) -> dict[str, str]:
    """Settings files holding every parent the bundle's changes expect."""
    files: dict[str, str] = {}
    for patch in bundle.patches:
        if patch.project_id != project_id:
            continue
        settings: dict[str, Any] = {"kept": "by the plugin"}
        for keys in [*(keys for keys, _ in patch.set), *patch.remove]:
            node = settings
            for key in keys[:-1]:
                node = node.setdefault(key, {})
            node[keys[-1]] = "default"
        files[patch.member] = yaml.safe_dump(settings)
    return files


@pytest.fixture
def games(created: Modrinth, monkeypatch: pytest.MonkeyPatch) -> Modrinth:
    """The four plugins on Modrinth, each with a newer version than the tested one."""
    bundle = replace(minigames_bundle(), minecraft_version="26.3")  # the catalogue fake's
    monkeypatch.setattr(minigames, "minigames_bundle", lambda: bundle)
    for plugin in bundle.plugins:
        entries = {"plugin.yml": f"name: {plugin.name}\nversion: 1\n"}
        jar = _plugin_bytes(plugin.name, entries | _shipped(bundle, plugin.project_id))
        version, url = _published(plugin.project_id, plugin.name, jar)
        newer = {**version, "id": "newer001", "date_published": "2026-12-01T10:00:00Z"}
        created.files[url] = jar
        created.documents[f"/v2/project/{plugin.project_id}/version"] = [
            newer,
            {**version, "id": plugin.version_id},
        ]
    return created


def _minigames(client: TestClient, **overrides: Any) -> Any:
    return _create(client, **{"software": "paper", "minigames": True, **overrides})


def test_the_games_are_listed(client: TestClient) -> None:
    body = client.get("/api/v1/minigames").json()
    assert body["minecraft_version"] == "26.1.2"
    assert [game["id"] for game in body["games"]] == ["tnt_run", "spleef", "jump"]
    assert [game["min_players"] for game in body["games"]] == [2, 2, 1]
    assert body["plugins"] == ["BattleArena", "ArenaSpleef", "Akropolis", "zMenu"]


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"software": "fabric"}, "minigames_needs_paper"),
        ({"minecraft_version": "26.2"}, "minigames_version"),
        (
            {"fallen_kingdom": {"combat": "modern", "expected_players": 10}},
            "minigames_exclusive",
        ),
    ],
)
def test_refused(
    client: TestClient, setup: Setup, games: Modrinth, change: dict[str, Any], code: str
) -> None:
    response = _minigames(client, **change)
    assert (response.status_code, response.json()["error"]["code"]) == (422, code)


def test_everything_is_set_up(client: TestClient, setup: Setup, games: Modrinth) -> None:
    created = _minigames(client, gamemode="survival", difficulty="hard", pregen=True).json()
    assert (created["minigames"], created["gamemode"], created["difficulty"]) == (
        True,
        "adventure",
        "peaceful",
    )
    job = _wait(client, created["id"])
    assert job["phase"] == "done", job
    folder = setup.servers_dir / created["id"]

    plugins = client.get(f"/api/v1/servers/{created['id']}/plugins").json()["items"]
    pinned = {plugin.version_id for plugin in minigames_bundle().plugins}
    assert {item["origin"]["version_id"] for item in plugins} == pinned  # not the newer ones

    hub = yaml.safe_load((folder / "plugins/Akropolis/config.yml").read_text("utf-8"))
    assert hub["join_settings"]["clear_inventory"] is True
    assert list(hub["custom_join_items"]["items"]) == ["boussole"]
    assert hub["kept"] == "by the plugin"
    assert (folder / "plugins/BattleArena/arenas").is_dir()
    assert (folder / "plugins/ArenaSpleef/arenas/tnt_run.yml").is_file()
    assert (folder / DATAPACK / "pack.mcmeta").is_file()
    assert not (folder / ".minigames.part").exists()

    properties = read_properties(folder / "server.properties")
    assert properties["level-type"] == "minecraft:flat"
    assert properties["resource-pack"].startswith("https://raw.githubusercontent.com/")
    assert properties["gamemode"] == "2"


def test_a_failure_can_be_tried_again(client: TestClient, setup: Setup, games: Modrinth) -> None:
    last = minigames_bundle().plugins[-1]
    path = f"/v2/project/{last.project_id}/version"
    published = games.documents[path]
    games.documents[path] = []
    server_id = _minigames(client).json()["id"]
    job = _wait(client, server_id)
    assert (job["phase"], job["error_code"]) == ("failed", "minigames_plugin_unavailable")
    folder = setup.servers_dir / server_id
    assert not list((folder / "plugins").glob("*.jar"))

    games.documents[path] = published
    client.post(f"/api/v1/servers/{server_id}/install")
    job = _wait(client, server_id)
    assert job["phase"] == "done", job


def test_installing_again_keeps_the_settings(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    settings = setup.servers_dir / server_id / "plugins/Akropolis/config.yml"
    settings.write_text("changed: by hand\n", encoding="utf-8")

    client.post(f"/api/v1/servers/{server_id}/install")

    assert _wait(client, server_id)["phase"] == "done"
    assert settings.read_text("utf-8") == "changed: by hand\n"


def test_a_plugin_with_other_settings_fails(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    plugin = next(p for p in minigames_bundle().plugins if p.name == "Akropolis")
    jar = _plugin_bytes(plugin.name)  # no settings inside
    version, url = _published(plugin.project_id, plugin.name, jar)
    games.files[url] = jar
    games.documents[f"/v2/project/{plugin.project_id}/version"] = [
        {**version, "id": plugin.version_id}
    ]
    job = _wait(client, _minigames(client).json()["id"])
    assert (job["phase"], job["error_code"]) == ("failed", "package_invalid")


def test_patch_sets_and_removes() -> None:
    patch = SettingsPatch("p", "x", "m", [(["a", "b"], 2), (["new"], {})], [["a", "gone"]])
    assert patch_settings({"a": {"b": 1, "gone": 1, "c": 3}}, patch) == {
        "a": {"b": 2, "c": 3},
        "new": {},
    }
    with pytest.raises(KeyError):
        patch_settings({}, patch)


def test_the_bundle_holds_no_plugin_and_stays_in_the_server_folder() -> None:
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        names = archive.namelist()
    assert not [name for name in names if name.endswith((".jar", ".class"))]
    for name in names:
        assert not Path(name).is_absolute() and ".." not in Path(name).parts


def test_nobody_flies_in_a_race() -> None:
    """The lobby's double jump is a right to fly: only a real change of game mode takes it away."""
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        name = next(n for n in archive.namelist() if n.endswith("ArenaSpleef/arenas/jump.yml"))
        arena = yaml.safe_load(archive.read(name))
    start = arena["phases"]["ingame"]["events"]["on-start"]
    survival = start.index("change-gamemode{gamemode=survival}")
    assert start[survival + 1] == "change-gamemode{gamemode=adventure}"


def test_the_players_pack_is_the_published_one() -> None:
    """The game refuses a pack whose checksum differs from the server's settings."""
    import hashlib

    properties = minigames_bundle().properties
    name = properties["resource-pack"].rsplit("/", 1)[-1]
    pack = Path(__file__).resolve().parents[3] / "resource-packs" / name
    data = pack.read_bytes()
    digest = hashlib.sha1(data, usedforsecurity=False).hexdigest()
    assert digest == properties["resource-pack-sha1"]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert "pack.mcmeta" in archive.namelist()


def test_older_versions_read_the_export_of_other_servers() -> None:
    assert PackageSettings.model_fields["minigames"].default is False


def test_a_transferred_server_stays_a_minigames_server(
    client: TestClient, setup: Setup, games: Modrinth, tmp_path: Path
) -> None:
    world = World(client, setup)
    try:
        original = _minigames(client).json()["id"]
        assert _wait(client, original)["phase"] == "done"
        settings = setup.servers_dir / original / "plugins/Akropolis/config.yml"
        settings.write_text("changed: by hand\n", encoding="utf-8")
        _backup(world, original)
        package = _package(world, original, tmp_path)
        games.documents.clear()  # the import takes everything from the file

        job = _import(world, package)

        assert job.phase is ImportPhase.DONE, job.error_message
        assert client.get(f"/api/v1/servers/{job.server_id}").json()["minigames"] is True
        copied = setup.servers_dir / str(job.server_id) / "plugins/Akropolis/config.yml"
        assert copied.read_text("utf-8") == "changed: by hand\n"
    finally:
        world.manager.shutdown(timeout=2)


def test_only_a_world_holding_the_games_can_be_chosen(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    folder = setup.servers_dir / server_id
    for name in ("Survie", "Copie"):
        (folder / name).mkdir()
        (folder / name / "level.dat").write_bytes(LEVEL)
    (folder / "Copie" / Path(DATAPACK).relative_to("world")).mkdir(parents=True)

    def choose(name: str) -> tuple[int, str]:
        response = client.put(
            f"/api/v1/servers/{server_id}/worlds/current",
            json={"name": name, "expected_current": "world"},
        )
        return response.status_code, response.json()["error"]["code"] if response.content else ""

    assert choose("Survie") == (409, "minigames_world")
    refused = client.put(
        f"/api/v1/servers/{server_id}/properties", json={"changes": {"level-name": "Nouveau"}}
    )
    assert refused.json()["error"]["code"] == "minigames_world"
    assert choose("Copie") == (204, "")


# --------------------------------------------------------------------------- update (ADR 0054)


def _older(client: TestClient, setup: Setup) -> tuple[str, Path]:
    """A server made before the evening panel, with settings of its own."""
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    folder = setup.servers_dir / server_id
    (folder / DATAPACK / "minecontrol.json").unlink()
    (folder / DATAPACK / "old.txt").write_text("old", encoding="utf-8")
    (folder / "plugins/Akropolis/config.yml").write_text("changed: by hand\n", encoding="utf-8")
    (folder / "spigot.yml").write_text("changed: by hand\n", encoding="utf-8")
    update_properties(folder, {"view-distance": "7", "resource-pack-sha1": "old"})
    return server_id, folder


def _update(client: TestClient, server_id: str) -> Any:
    return client.post(f"/api/v1/servers/{server_id}/minigames/update")


def test_an_older_server_is_updated(client: TestClient, setup: Setup, games: Modrinth) -> None:
    server_id, folder = _older(client, setup)
    view = client.get(f"/api/v1/servers/{server_id}/minigames").json()
    assert view["update_available"] is True

    response = _update(client, server_id)

    assert response.status_code == 200, response.text
    assert response.json()["update_available"] is False
    assert not (folder / DATAPACK / "old.txt").exists()
    hub = yaml.safe_load((folder / "plugins/Akropolis/config.yml").read_text("utf-8"))
    assert hub["kept"] == "by the plugin"
    properties = read_properties(folder / "server.properties")
    assert properties["view-distance"] == "7"  # the user's
    assert properties["resource-pack-sha1"] == minigames_bundle().properties["resource-pack-sha1"]
    assert (folder / "spigot.yml").read_text("utf-8") == "changed: by hand\n"
    kept = folder / "minigames-previous"
    assert (kept / DATAPACK / "old.txt").read_text("utf-8") == "old"
    assert (kept / "plugins/Akropolis/config.yml").read_text("utf-8") == "changed: by hand\n"
    assert "old" in (kept / "server.properties").read_text("utf-8")
    assert not (folder / ".minigames.part").exists()

    assert _update(client, server_id).status_code == 200  # again: same result


def test_the_update_follows_the_chosen_world(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _older(client, setup)
    (folder / "world").rename(folder / "Copie")
    update_properties(folder, {"level-name": "Copie"})
    assert _update(client, server_id).json()["update_available"] is False
    assert (folder / "Copie/datapacks/minecontrol-minijeux/minecontrol.json").is_file()
    assert not (folder / "world").exists()


def test_a_failed_update_changes_nothing(
    client: TestClient, setup: Setup, games: Modrinth, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id, folder = _older(client, setup)

    def state() -> dict[str, bytes]:
        files = [path for path in folder.rglob("*") if path.is_file()]
        return {
            path.relative_to(folder).as_posix(): path.read_bytes()
            for path in files
            if "minigames-previous" not in path.parts
        }

    before = state()
    rename = rename_with_retry

    def fail(source: Path, target: Path, **options: Any) -> None:
        if target == folder / DATAPACK and ".minigames.part" in source.parts:
            raise PermissionError("in use")
        rename(source, target, **options)

    monkeypatch.setattr(minigames, "rename_with_retry", fail)
    response = _update(client, server_id)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "server_files_in_use")
    assert state() == before


def test_the_update_needs_the_plugins(client: TestClient, setup: Setup, games: Modrinth) -> None:
    server_id, folder = _older(client, setup)
    next((folder / "plugins").glob("Akropolis*.jar")).unlink()
    response = _update(client, server_id)
    assert (response.status_code, response.json()["error"]["code"]) == (
        409,
        "minigames_plugin_missing",
    )
    assert (folder / DATAPACK / "old.txt").exists()


def test_the_update_needs_a_stopped_server(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _older(client, setup)
    app: Any = client.app
    running = StatusView(ServerStatus.RUNNING, None)
    app.dependency_overrides[get_lifecycle] = lambda: SimpleNamespace(status=lambda _: running)
    try:
        response = _update(client, server_id)
    finally:
        app.dependency_overrides.clear()
    assert (response.status_code, response.json()["error"]["code"]) == (409, "server_running")
    assert (folder / DATAPACK / "old.txt").exists()
