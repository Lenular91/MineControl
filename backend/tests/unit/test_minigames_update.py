"""Updating the minigames of a server: the journal, the cuts, the way back (ADR 0103)."""

import itertools
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from test_minigames_create import _minigames, _older, _update
from test_minigames_create import created as created  # fixtures
from test_minigames_create import games as games
from test_minigames_create import modrinth as modrinth
from test_minigames_create import setup as setup
from test_mod_install import Modrinth
from test_server_create_api import Setup, _wait

from minecontrol.db.models import InstalledPlugin, MinigamesUpdate, Server
from minecontrol.services import file_swap, minigames
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.file_swap import WORK
from minecontrol.services.minigames import DATAPACK, PREVIOUS, minigames_bundle
from minecontrol.services.server_properties import read_properties, update_properties

REVISION = minigames_bundle().revision
FUNCTIONS = f"{DATAPACK}/data/minijeux/function/soiree"


def _is_kept(name: str) -> bool:
    if "/datapacks/" in name:
        ours = name.endswith(("pack.mcmeta", "minecontrol.json"))
        return ours or "/soiree/fin_" in name or "/titres/" in name
    return "/zMenu/" not in name or "/inventories/" not in name or "titres" in name


@pytest.fixture(scope="module")
def small_bundle(tmp_path_factory: pytest.TempPathFactory) -> Path:
    bundle = tmp_path_factory.mktemp("bundle") / "small.zip"
    with zipfile.ZipFile(minigames.BUNDLE) as whole, zipfile.ZipFile(bundle, "w") as part:
        for name in filter(_is_kept, whole.namelist()):
            part.writestr(name, whole.read(name))
    return bundle


@pytest.fixture(autouse=True)
def small(monkeypatch: pytest.MonkeyPatch, small_bundle: Path) -> None:
    """The bundle without its thousands of files alike: a cut is tried at each step."""
    monkeypatch.setattr(minigames, "BUNDLE", small_bundle)


def _state(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and path.relative_to(folder).parts[0] not in (WORK, PREVIOUS)
    }


def _updates(client: TestClient, server_id: str) -> Any:
    response = client.get(f"/api/v1/servers/{server_id}/minigames/updates")
    assert response.status_code == 200, response.text
    return response.json()


def _go_back(client: TestClient, server_id: str, revision: int) -> tuple[int, str]:
    response = client.post(
        f"/api/v1/servers/{server_id}/minigames/go-back", json={"revision": revision}
    )
    return response.status_code, "" if response.is_success else response.json()["error"]["code"]


def _plugins(client: TestClient, server_id: str) -> set[str]:
    with client.app.state.database.session() as session:  # type: ignore[attr-defined]
        query = select(InstalledPlugin.file_name).where(InstalledPlugin.server_id == server_id)
        return set(session.scalars(query))


def _without_tab(client: TestClient, server_id: str, folder: Path) -> str:
    """As a server made before that plugin."""
    with client.app.state.database.session() as session:  # type: ignore[attr-defined]
        row = session.scalars(
            select(InstalledPlugin).where(
                InstalledPlugin.server_id == server_id, InstalledPlugin.project_name == "TAB"
            )
        ).one()
        name = str(row.file_name)
        session.delete(row)
        session.commit()
    (folder / "plugins" / name).unlink()
    return name


def test_the_update_is_noted(client: TestClient, setup: Setup, games: Modrinth) -> None:
    server_id, _ = _older(client, setup)
    before = _updates(client, server_id)
    assert (before["installed_revision"], before["available_revision"]) == (1, REVISION)
    assert (before["previous_revision"], before["history"], before["step"]) == (None, [], None)

    assert _update(client, server_id).status_code == 200

    after = _updates(client, server_id)
    (row,) = after["history"]
    assert (row["outcome"], row["from_revision"], row["to_revision"]) == ("done", 1, REVISION)
    assert row["files"] > 50
    assert row["error_code"] is None
    assert (after["installed_revision"], after["previous_revision"]) == (REVISION, 1)
    events = client.get("/api/v1/events").json()["items"]
    assert "Mini-jeux mis à jour" in [event["message"] for event in events]


def test_the_way_back_and_forth(client: TestClient, setup: Setup, games: Modrinth) -> None:
    server_id, folder = _older(client, setup)
    tab = _without_tab(client, server_id, folder)
    (folder / "plugins/TAB/config.yml").unlink()
    before = _state(folder)
    _update(client, server_id)
    assert tab in _plugins(client, server_id)
    updated = _state(folder)
    update_properties(folder, {"view-distance": "5"})  # the user's own, since the update
    (folder / "world/level.dat").write_bytes(b"played since")

    assert _go_back(client, server_id, REVISION) == (409, "no_previous_version")
    assert _go_back(client, server_id, 1) == (200, "")

    back = _state(folder)
    properties = read_properties(folder / "server.properties")
    assert (properties["view-distance"], properties["resource-pack-sha1"]) == ("5", "old")
    assert back.pop("world/level.dat") == b"played since"
    ours = {"server.properties", "config/paper-global.yml", "config/paper-world-defaults.yml"}
    for state in (back, before, updated):
        for name in ours:
            state.pop(name, None)
    before.pop("world/level.dat", None)
    assert back == before
    assert tab not in _plugins(client, server_id)
    view = _updates(client, server_id)
    assert (view["installed_revision"], view["previous_revision"]) == (1, REVISION)
    assert view["history"][0]["to_revision"] == 1

    assert _go_back(client, server_id, REVISION) == (200, "")  # and forth
    forth = _state(folder)
    for name in (*ours, "world/level.dat"):
        forth.pop(name, None)
        updated.pop(name, None)
    assert forth == updated
    assert tab in _plugins(client, server_id)


def _take_place(copy: Path, folder: Path) -> None:
    """Windows may still hold what has just been deleted, when it has much to do."""
    for _ in range(50):
        try:
            copy.rename(folder)
            return
        except PermissionError:
            time.sleep(0.1)
    copy.rename(folder)


def test_a_cut_at_any_moment(
    client: TestClient,
    setup: Setup,
    games: Modrinth,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    server_id, folder = _older(client, setup)
    tab = _without_tab(client, server_id, folder)
    before = _state(folder)
    database = client.app.state.database  # type: ignore[attr-defined]
    updates = client.app.state.minigames_updates  # type: ignore[attr-defined]
    cuts: list[tuple[str, Path, bool]] = []
    arenas = itertools.count()

    def noted() -> bool:
        with database.session() as session:
            return session.scalars(select(MinigamesUpdate)).first() is not None

    def step(name: str) -> None:
        if name.endswith(".yml") and next(arenas) % 10:
            return  # more than a hundred files moved one after the other, all alike
        copy = tmp_path / "cuts" / str(len(cuts))
        shutil.copytree(folder, copy)
        cuts.append((name, copy, noted()))

    monkeypatch.setattr(file_swap, "on_step", step)
    assert _update(client, server_id).status_code == 200
    monkeypatch.setattr(file_swap, "on_step", lambda _name: None)
    after = _state(folder)
    assert len(cuts) > 20

    seen = set()
    for name, copy, already in reversed(cuts):  # the database is that of the end
        shutil.rmtree(folder)
        _take_place(copy, folder)
        with database.session() as session:  # the database of that moment
            if not already:
                session.execute(delete(MinigamesUpdate))
                session.execute(
                    delete(InstalledPlugin).where(InstalledPlugin.project_name == "TAB")
                )
            session.commit()
        updates.recover_all()  # MineControl starts again
        assert not (folder / WORK).exists(), name
        rows = _updates(client, server_id)["history"]
        outcome = rows[0]["outcome"] if rows else None
        seen.add(outcome)
        finished = outcome in ("done", "recovered_done")
        assert _state(folder) == (after if finished else before), name
        assert (tab in _plugins(client, server_id)) is finished, name
        assert len(rows) <= 1
    assert seen == {None, "recovered_undone", "recovered_done", "done"}


def test_a_server_never_starts_on_half_an_update(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _older(client, setup)
    (folder / WORK).mkdir()
    (folder / WORK / "journal.json").write_text("{")  # nobody can tell what was done
    response = client.post(f"/api/v1/servers/{server_id}/start")
    assert (response.status_code, response.json()["error"]["code"]) == (409, "update_unfinished")


def test_a_failure_is_noted_and_changes_nothing(
    client: TestClient, setup: Setup, games: Modrinth, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id, folder = _older(client, setup)
    before = _state(folder)

    def fail(source: Path, target: Path, **options: Any) -> None:
        if target == folder / DATAPACK and "new" in source.parts:
            raise PermissionError("in use")
        rename_with_retry(source, target, **options)

    monkeypatch.setattr(file_swap, "rename_with_retry", fail)
    response = _update(client, server_id)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "server_files_in_use")
    assert _state(folder) == before
    assert not (folder / WORK).exists()
    (row,) = _updates(client, server_id)["history"]
    assert (row["outcome"], row["error_code"]) == ("undone", "PermissionError")


def test_the_server_can_be_backed_up_first(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _older(client, setup)
    (folder / PREVIOUS).mkdir()
    (folder / PREVIOUS / "heavy.txt").write_text("not in the backup")
    response = client.post(f"/api/v1/servers/{server_id}/minigames/update", json={"backup": True})
    assert response.status_code == 200, response.text
    (backup,) = client.get(f"/api/v1/servers/{server_id}/backups").json()["items"]
    assert backup["label"] == "Avant la mise à jour des mini-jeux"
    (archive,) = (folder.parent.parent / "backups").rglob("*.zip")
    with zipfile.ZipFile(archive) as saved:
        names = saved.namelist()
    assert f"{DATAPACK}/old.txt" in names
    assert not [name for name in names if name.startswith(PREVIOUS)]


def test_the_installed_files_are_compared(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    folder = setup.servers_dir / server_id

    def check() -> Any:
        return client.post(f"/api/v1/servers/{server_id}/minigames/check")

    body = check().json()
    assert body["checked"] > 50
    assert (body["damaged"], body["missing"], body["added"]) == ([], [], [])
    (folder / FUNCTIONS / "fin_jump.mcfunction").write_text("say broken")
    (folder / FUNCTIONS / "fin_rush.mcfunction").unlink()
    (folder / FUNCTIONS / "mine.mcfunction").write_text("say mine")
    body = check().json()
    ends = "data/minijeux/function/soiree"
    assert body["damaged"] == [f"{ends}/fin_jump.mcfunction"]
    assert body["missing"] == [f"{ends}/fin_rush.mcfunction"]
    assert body["added"] == [f"{ends}/mine.mcfunction"]
    (folder / DATAPACK / "minecontrol.json").unlink()
    assert check().json()["error"]["code"] == "other_revision"


def test_only_minigames_servers_have_a_journal(client: TestClient, setup: Setup) -> None:
    with client.app.state.database.session() as session:  # type: ignore[attr-defined]
        assert session.scalars(select(Server)).all() == []
    response = client.get(f"/api/v1/servers/{'0' * 32}/minigames/updates")
    assert response.status_code == 404
