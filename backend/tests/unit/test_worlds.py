"""Worlds use a temporary installed server, real disk, DB, routes and ZIP handling."""

import gzip
import io
import stat
import threading
import zipfile
from pathlib import Path
from typing import Any, Never

import pytest
from fastapi.testclient import TestClient
from test_server_create_api import Setup, _create, _wait

from minecontrol.db.models import PregenState, WorldPregen
from minecontrol.services import worlds
from minecontrol.services.backup_archive import file_sha256
from minecontrol.services.backups import BackupManager
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError
from minecontrol.services.lifecycle import Lifecycle, ServerStatus, StatusView
from minecontrol.services.map_export import write_map
from minecontrol.services.server_properties import read_properties

LEVEL = gzip.compress(b"\x0a\x00\x00\x0a\x00\x04Data\x00\x00")
TERRAIN = "region/r.-1.0.mca"


def _zip(entries: dict[str, bytes]) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, data in entries.items():
            archive.writestr(path, data)
    return stream.getvalue()


class Site:
    def __init__(self, client: TestClient, setup: Setup, software: str = "vanilla") -> None:
        self.client = client
        self.id: str = _create(client, software=software).json()["id"]
        assert _wait(client, self.id)["phase"] == "done"
        self.path = setup.servers_dir / self.id
        self.base = f"/api/v1/servers/{self.id}/worlds"
        app: Any = client.app
        self.backups: BackupManager = app.state.backups
        self.world = self.path / "world"
        self.world.mkdir(exist_ok=True)
        (self.world / "level.dat").write_bytes(LEVEL)
        (self.world / "region").mkdir()
        (self.world / TERRAIN).write_bytes(b"terrain")

    def upload(self, data: bytes, name: str = "Essai", *, size: int | None = None) -> Any:
        return self.client.post(
            self.base + "/import",
            content=data,
            params={"name": name, "size": len(data) if size is None else size},
        )

    def copy(self, name: str = "Copie", source: str = "world") -> Any:
        return self.client.post(self.base + "/duplicate", json={"source": source, "name": name})

    def select(self, name: str, expected: str = "world") -> Any:
        return self.client.put(
            self.base + "/current", json={"name": name, "expected_current": expected}
        )

    def listing(self) -> dict[str, Any]:
        result: dict[str, Any] = self.client.get(self.base).json()
        return result


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def site(client: TestClient, setup: Setup) -> Site:
    return Site(client, setup)


def test_duplicate_is_independent_and_selection_reversible(site: Site) -> None:
    props = site.path / "server.properties"
    before = props.read_bytes()
    for name in (
        "session.lock",
        "uid.dat",
        "datapacks/Test.zip",
        "playerdata/id.dat",
        "DIM1/data/a",
    ):
        file = site.world / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"value")
    assert site.copy("Île verte").status_code == 201
    copied = site.path / "Île verte"
    assert (copied / "playerdata/id.dat").read_bytes() == b"value"
    assert (copied / "datapacks/Test.zip").is_file()
    assert not (copied / "session.lock").exists()
    assert not (copied / "uid.dat").exists()
    (copied / TERRAIN).write_bytes(b"changed")
    assert (site.world / TERRAIN).read_bytes() == b"terrain"
    assert props.read_bytes() == before
    assert site.listing()["worlds"][1]["end"]
    assert site.select("Île verte").status_code == 204
    assert read_properties(props)["level-name"] == "Île verte"
    assert site.listing()["current"] == "Île verte"
    assert site.select("world").json()["error"]["code"] == "world_changed"
    assert site.select("world", "Île verte").status_code == 204
    assert site.listing()["current"] == "world"
    assert (copied / TERRAIN).read_bytes() == b"changed"


def test_map_export_round_trip(site: Site, tmp_path: Path) -> None:
    backup, archive = tmp_path / "backup.zip", tmp_path / "carte.zip"
    backup.write_bytes(
        _zip(
            {
                "server.properties": b"level-name=aventure",
                "aventure/level.dat": LEVEL,
                "aventure/" + TERRAIN: b"old",
                "aventure/DIM-1/poi/r.1.0.mca": b"poi",
                "aventure/playerdata/ignore.dat": b"private",
            }
        )
    )
    write_map(backup, file_sha256(backup), archive, threading.Event(), lambda *_: None)
    response = site.upload(archive.read_bytes())
    assert response.status_code == 201, response.text
    assert (site.path / "Essai" / TERRAIN).read_bytes() == b"old"
    assert (site.path / "Essai/DIM-1/poi/r.1.0.mca").read_bytes() == b"poi"
    assert site.listing()["worlds"][1]["nether"]
    assert site.listing()["current"] == "world"


def test_zip_only_imports_terrain(site: Site) -> None:
    data = _zip(
        {
            "level.dat": LEVEL,
            "dimensions/minecraft/overworld/" + TERRAIN: b"region",
            "datapacks/test.zip": b"ignore",
            "plugins/Plugin.jar": b"ignore",
            "playerdata/me.dat": b"ignore",
            "server.properties": b"server-port=5",
            "session.lock": b"ignore",
        }
    )
    result = site.upload(data)
    assert result.status_code == 201
    assert result.json() == {"name": "Essai", "ignored_files": 5}
    assert sorted(p.name for p in (site.path / "Essai").rglob("*") if p.is_file()) == [
        "level.dat",
        "r.-1.0.mca",
    ]
    assert site.upload(data, "ESSAI").status_code == 409
    assert site.select("Missing").status_code == 404


def test_paper_dimensions_follow_world(client: TestClient, setup: Setup) -> None:
    paper = Site(client, setup, "paper")
    assert (
        paper.upload(
            _zip(
                {
                    "root/A/level.dat": LEVEL,
                    "root/A_nether/level.dat": LEVEL,
                    "root/A_the_end/level.dat": LEVEL,
                    "root/A_nether/DIM-1/" + TERRAIN: b"fire",
                }
            )
        ).status_code
        == 201
    )
    assert paper.copy("Other", "Essai").status_code == 201
    assert (paper.path / "Other_nether/DIM-1" / TERRAIN).read_bytes() == b"fire"
    assert (paper.path / "Other_the_end/level.dat").is_file()
    items = paper.listing()["worlds"]
    assert [w["name"] for w in items] == ["world", "Essai", "Other"]
    assert items[1]["nether"] and items[1]["end"]
    assert paper.select("Other_nether").status_code == 422


@pytest.mark.parametrize(
    "name",
    [
        "../lost",
        r"C:\bad",
        "world/other",
        "CON",
        "mods",
        "name.",
        ".cache",
        "A_nether",
        "name:stream",
    ],
)
def test_invalid_target(site: Site, name: str) -> None:
    assert site.copy(name).status_code == 422
    assert site.select(name).status_code == 422


@pytest.mark.parametrize(
    "data",
    [
        b"not a zip",
        _zip({"a": b"file"}),
        _zip({"level.dat": b"junk"}),
        _zip({"level.dat": LEVEL[:-2]}),
        _zip({"level.dat": gzip.compress(b"not nbt")}),
        _zip({"A/level.dat": LEVEL, "B/level.dat": LEVEL}),
        _zip({"a/level.dat": LEVEL, "A/LEVEL.DAT": LEVEL}),
        _zip({"level.dat": LEVEL, "../world/level.dat": LEVEL}),
        # Windows normalises separators on ZIP creation. Insert the actual raw name.
        _zip({"level.dat": LEVEL, "folder/escape": b""}).replace(
            b"folder/escape", rb"folder\escape"
        ),
        _zip({"level.dat": LEVEL, "C:/file": b""}),
        _zip({"level.dat": LEVEL, "nul": b""}),
        _zip({"A/level.dat": LEVEL, "A_nether/level.dat": LEVEL}),
    ],
    ids=[
        "corrupt",
        "missing",
        "bad_level",
        "truncated_level",
        "bad_nbt",
        "ambiguous",
        "duplicate",
        "parent",
        "backslash",
        "drive",
        "device",
        "paper_on_vanilla",
    ],
)
def test_unsafe_incomplete_or_incompatible_archive(site: Site, data: bytes) -> None:
    assert site.upload(data).status_code == 422
    assert not (site.path / "Essai").exists()
    assert (site.world / "level.dat").read_bytes() == LEVEL


def test_rejects_an_oversized_zip_directory_before_extraction(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = _zip({"level.dat": LEVEL, "x" * 140: b"ignored"})
    monkeypatch.setattr("minecontrol.services.world_archive.MAX_DIRECTORY", 150)
    assert site.upload(data).json()["error"]["code"] == "invalid_world_zip"
    assert not (site.path / "Essai").exists()


def test_link_entry_and_upload_boundaries(site: Site) -> None:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        info = zipfile.ZipInfo("level.dat")
        info.external_attr = stat.S_IFLNK << 16
        archive.writestr(info, LEVEL)
    assert site.upload(stream.getvalue()).status_code == 422
    data = _zip({"level.dat": LEVEL})
    for length in (4 * 1024**3 + 1, len(data) - 1, len(data) + 1):
        assert site.upload(data, size=length).status_code == 422
    assert not (site.path / "Essai").exists()
    assert site.upload(data).status_code == 201


def test_disk_failure_keeps_original_and_releases_lock(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object, **kwargs: object) -> Never:
        raise PermissionError

    with monkeypatch.context() as m:
        m.setattr("minecontrol.services.worlds.shutil.copyfile", fail)
        assert site.copy().status_code == 409
    assert not (site.path / "Copie").exists()
    assert (site.world / TERRAIN).read_bytes() == b"terrain"
    assert site.copy().status_code == 201


def test_paper_publish_failure_rolls_back_siblings(
    client: TestClient, setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = Site(client, setup, "paper")
    original = rename_with_retry

    def rename(source: Path, target: Path) -> None:
        if target.name == "Essai":
            raise PermissionError
        original(source, target)

    monkeypatch.setattr(worlds, "rename_with_retry", rename)
    assert (
        site.upload(_zip({"A/level.dat": LEVEL, "A_the_end/level.dat": LEVEL})).status_code == 409
    )
    assert not (site.path / "Essai_the_end").exists()
    assert site.listing()["current"] == "world"


@pytest.mark.parametrize(
    "status",
    [ServerStatus.STARTING, ServerStatus.RUNNING, ServerStatus.STOPPING, ServerStatus.ORPHANED],
)
def test_world_changes_require_stopped_server(
    site: Site, monkeypatch: pytest.MonkeyPatch, status: ServerStatus
) -> None:
    monkeypatch.setattr(Lifecycle, "status", lambda *_: StatusView(status, None))
    assert site.copy().status_code == 409
    assert site.upload(_zip({"level.dat": LEVEL})).status_code == 409
    assert site.select("world").status_code == 409
    assert site.listing()["current"] == "world"


def test_copy_reservation_blocks_starts_backup_and_edits_only_on_same_server(site: Site) -> None:
    with site.backups.world_change(site.id):
        assert site.listing()["busy"]
        assert site.copy().json()["error"]["code"] == "world_busy"
        base = f"/api/v1/servers/{site.id}"
        assert site.client.post(base + "/start").json()["error"]["code"] == "world_busy"
        assert site.client.post(base + "/install").json()["error"]["code"] == "world_busy"
        with pytest.raises(ConflictError), site.backups.exclusive(site.id):
            pytest.fail("overlapping backup")
        with site.backups.exclusive("another"):
            assert not site.backups.busy("another")
    assert not site.listing()["busy"]


def test_pending_pregen_prevents_a_switch(site: Site) -> None:
    assert site.copy().status_code == 201
    with site.backups.database.session() as session:
        session.add(WorldPregen(server_id=site.id, radius_blocks=1000))
        session.commit()
    assert site.listing()["pregen_pending"]
    assert site.select("Copie").json()["error"]["code"] == "world_pregen_pending"


@pytest.mark.parametrize("via_settings", [True, False])
def test_pre_generation_completion_belongs_only_to_the_old_world(
    site: Site, via_settings: bool
) -> None:
    assert site.copy().status_code == 201
    with site.backups.database.session() as session:
        session.add(
            WorldPregen(server_id=site.id, radius_blocks=1000, state=PregenState.DONE, percent=100)
        )
        session.commit()
    assert not site.listing()["pregen_pending"]
    if via_settings:
        result = site.client.put(
            f"/api/v1/servers/{site.id}/properties", json={"changes": {"level-name": "Copie"}}
        )
        assert result.status_code == 200
    else:
        assert site.select("Copie").status_code == 204
    assert site.listing()["current"] == "Copie"
    with site.backups.database.session() as session:
        assert session.get(WorldPregen, site.id) is None


def test_settings_cannot_bypass_world_guards(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    path = f"/api/v1/servers/{site.id}/properties"
    assert site.client.put(path, json={"changes": {"level-name": "../outside"}}).status_code == 422
    with monkeypatch.context() as patch:
        patch.setattr(Lifecycle, "status", lambda *_: StatusView(ServerStatus.RUNNING, None))
        assert site.client.put(path, json={"changes": {"level-name": "New"}}).status_code == 409
    assert site.client.put(path, json={"changes": {"level-name": "New"}}).status_code == 200
    with site.backups.database.session() as session:
        session.add(WorldPregen(server_id=site.id, radius_blocks=1000))
        session.commit()
    assert site.client.put(path, json={"remove": ["level-name"]}).status_code == 409
    assert site.listing()["current"] == "New"


def test_new_destination_cannot_replace_the_configured_folder_before_first_start(
    site: Site,
) -> None:
    props = site.path / "server.properties"
    with props.open("ab") as file:
        file.write(b"\nlevel-name=Fresh\n")
    assert site.copy("fresh").status_code == 409
    assert site.upload(_zip({"level.dat": LEVEL}), "Fresh").status_code == 409
    assert not (site.path / "Fresh").exists()
    assert site.listing()["current"] == "Fresh"


def test_rechecks_after_upload_and_before_publication(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = worlds.Worlds.create

    def race(manager: worlds.Worlds, server_id: str, name: str, source: str | Path) -> int:
        (site.path / name).mkdir()
        (site.path / name / "level.dat").write_bytes(b"keep")
        return original(manager, server_id, name, source)

    monkeypatch.setattr(worlds.Worlds, "create", race)
    assert site.upload(_zip({"level.dat": LEVEL})).status_code == 409
    assert (site.path / "Essai/level.dat").read_bytes() == b"keep"


def test_link_inside_a_local_world_aborts_copy(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worlds, "is_link", lambda p: p == site.world / "region")
    assert site.copy().json()["error"]["code"] == "link_not_followed"
    assert not (site.path / "Copie").exists()


def test_expansion_limit_and_free_space(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    data = _zip({"level.dat": LEVEL, TERRAIN: b"many bytes"})
    with monkeypatch.context() as m:
        m.setattr("minecontrol.services.world_archive.MAX_EXPANDED", len(LEVEL) + 1)
        assert site.upload(data).status_code == 422
    with monkeypatch.context() as m:
        m.setattr("minecontrol.services.backup_archive.FREE_SPACE_MARGIN", 2**60)
        assert site.upload(data).json()["error"]["code"] == "insufficient_disk_space"
        assert site.copy().json()["error"]["code"] == "insufficient_disk_space"
    assert not (site.path / "Essai").exists()
    assert site.copy().status_code == 201
