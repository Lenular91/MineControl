"""Minigames servers, made and updated through the API."""

import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from minecontrol.services import minigames
from minecontrol.services.file_swap import WORK
from minecontrol.services.minigames import DATAPACK, PREVIOUS, MinigamesBundle, minigames_bundle
from minecontrol.services.server_properties import update_properties
from support.minigames_pack import shipped
from support.mods import Modrinth
from support.performance_mods import _published
from support.plugins import _plugin_bytes
from support.servers import Setup, _create, _wait


def _small(names: list[str]) -> list[str]:
    """What the code reads by name, and one file of each kind in the folders of the data pack."""
    kinds: dict[tuple[str, str], str] = {}
    kept = []
    for name in names:
        if "/datapacks/" in name:
            path = PurePosixPath(name)
            kind = ("/".join(path.parts[:7]), path.suffix)
            ours = name.endswith(("pack.mcmeta", "minecontrol.json"))
            wanted = ours or "/soiree/fin_" in name or "/titres/" in name
            if wanted or kinds.setdefault(kind, name) == name:
                kept.append(name)
        elif "/zMenu/" not in name or "/inventories/" not in name or "titres" in name:
            kept.append(name)
    return kept


@pytest.fixture(scope="session")
def small_bundle(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Made once from the shipped archive, then only read."""
    bundle = tmp_path_factory.mktemp("bundle") / "small.zip"
    with zipfile.ZipFile(bundle, "w") as part:
        for name in _small(shipped().namelist()):
            part.writestr(name, shipped().read(name))
    return bundle


@pytest.fixture
def small(monkeypatch: pytest.MonkeyPatch, small_bundle: Path) -> None:
    """The archive without its thousands of files alike. Four tests of test_minigames_create.py
    keep the whole one, as a server gets it: creation, update and way back, failure, transfer."""
    monkeypatch.setattr(minigames, "BUNDLE", small_bundle)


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
    """The five plugins on Modrinth, each with a newer version than the tested one."""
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


def _go_back(client: TestClient, server_id: str, revision: int) -> tuple[int, str]:
    response = client.post(
        f"/api/v1/servers/{server_id}/minigames/go-back", json={"revision": revision}
    )
    return response.status_code, "" if response.is_success else response.json()["error"]["code"]


def _state(folder: Path, skip: tuple[str, ...] = (WORK, PREVIOUS)) -> dict[str, bytes]:
    """Every file of a server and what it holds. Read by several threads: Windows checks each new
    file when it is first opened, half a minute for a whole server one after the other."""
    files = {
        path.relative_to(folder).as_posix(): path
        for path in folder.rglob("*")
        if path.is_file() and path.relative_to(folder).parts[0] not in skip
    }
    with ThreadPoolExecutor(8) as pool:
        return dict(zip(files, pool.map(Path.read_bytes, files.values()), strict=True))


def check_shipped(client: TestClient, server_id: str) -> None:
    """Every file of the data pack is on the server, as it is in the archive that is shipped."""
    found = client.post(f"/api/v1/servers/{server_id}/minigames/check").json()
    pack = [n for n in shipped().namelist() if n.startswith(f"files/{DATAPACK}/")]
    whole = {"checked": len(pack), "damaged": [], "missing": [], "added": []}
    assert len(pack) > 5_000
    assert found == whole
