"""Datapacks of a world: reading and moving them (ADR 0034)."""

import json
import zipfile
from collections.abc import Mapping
from pathlib import Path

import pytest

from minecontrol.services.datapacks import (
    DatapackProblem,
    deletable,
    list_datapacks,
    read_datapack,
    toggle_paths,
    world_dir,
)
from minecontrol.services.errors import NotFoundError, RuleViolationError

MCMETA = json.dumps({"pack": {"pack_format": 61, "description": "Plus de recettes"}})


def _zip(path: Path, entries: Mapping[str, str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in entries.items():
            archive.writestr(name, text)
    return path


def _folder(path: Path, mcmeta: str = MCMETA) -> Path:
    path.mkdir(parents=True)
    (path / "pack.mcmeta").write_text(mcmeta, encoding="utf-8")
    return path


def test_zip_with_mcmeta_is_read(tmp_path: Path) -> None:
    pack = _zip(tmp_path / "recettes.zip", {"pack.mcmeta": MCMETA, "data/r/recipe/a.json": "{}"})

    info = read_datapack(pack, enabled=True)

    assert (info.file_name, info.enabled, info.is_folder) == ("recettes.zip", True, False)
    assert (info.description, info.pack_format, info.worldgen, info.problem) == (
        "Plus de recettes",
        61,
        False,
        None,
    )
    assert info.size_bytes == pack.stat().st_size


def test_text_component_description(tmp_path: Path) -> None:
    mcmeta = json.dumps(
        {"pack": {"pack_format": 48, "description": [{"text": "Terre "}, "nouvelle"]}}
    )
    pack = _zip(tmp_path / "a.zip", {"pack.mcmeta": mcmeta})

    assert read_datapack(pack, enabled=True).description == "Terre nouvelle"


@pytest.mark.parametrize("folder", ["worldgen/biome", "dimension", "dimension_type"])
def test_worldgen_detected(tmp_path: Path, folder: str) -> None:
    pack = _zip(
        tmp_path / "terralith.zip",
        {"pack.mcmeta": MCMETA, f"data/terralith/{folder}/x.json": "{}"},
    )

    assert read_datapack(pack, enabled=True).worldgen is True


def test_worldgen_detected_in_a_folder(tmp_path: Path) -> None:
    pack = _folder(tmp_path / "terre")
    (pack / "data" / "terre" / "worldgen").mkdir(parents=True)

    info = read_datapack(pack, enabled=True)

    assert (info.is_folder, info.worldgen, info.problem) == (True, True, None)


def test_nested_folder_zip_has_no_mcmeta(tmp_path: Path) -> None:
    pack = _zip(tmp_path / "a.zip", {"MonPack/pack.mcmeta": MCMETA})

    assert read_datapack(pack, enabled=True).problem is DatapackProblem.NO_PACK_MCMETA


def test_unreadable_mcmeta_and_zip(tmp_path: Path) -> None:
    bad = _zip(tmp_path / "bad.zip", {"pack.mcmeta": "{nope"})
    fake = tmp_path / "fake.zip"
    fake.write_bytes(b"not a zip")

    assert read_datapack(bad, enabled=True).problem is DatapackProblem.INVALID_PACK_MCMETA
    assert read_datapack(fake, enabled=True).problem is DatapackProblem.INVALID_ZIP


def test_list_includes_folders_and_disabled(tmp_path: Path) -> None:
    world = tmp_path / "world"
    _zip(world / "datapacks" / "a.zip", {"pack.mcmeta": MCMETA})
    _zip(world / "datapacks" / "b.zip.disabled", {"pack.mcmeta": MCMETA})
    _folder(world / "datapacks" / "c")
    _folder(world / "datapacks-disabled" / "d")
    (world / "datapacks" / "notes.txt").write_text("x", encoding="utf-8")

    packs = list_datapacks(tmp_path)

    assert [pack.file_name for pack in packs] == ["a.zip", "b.zip.disabled", "c", "d"]
    assert [pack.enabled for pack in packs] == [True, False, True, False]


def test_level_name_is_followed(tmp_path: Path) -> None:
    (tmp_path / "server.properties").write_text("level-name=monde\n", encoding="utf-8")
    _zip(tmp_path / "monde" / "datapacks" / "a.zip", {"pack.mcmeta": MCMETA})

    assert world_dir(tmp_path) == tmp_path / "monde"
    assert [pack.file_name for pack in list_datapacks(tmp_path)] == ["a.zip"]


def test_no_world_yet(tmp_path: Path) -> None:
    assert list_datapacks(tmp_path) == []


def test_toggle_zip_and_folder(tmp_path: Path) -> None:
    datapacks = tmp_path / "world" / "datapacks"
    disabled = tmp_path / "world" / "datapacks-disabled"
    _zip(datapacks / "a.zip", {"pack.mcmeta": MCMETA})
    _folder(datapacks / "c")
    _zip(datapacks / "b.zip.disabled", {"pack.mcmeta": MCMETA})
    _folder(disabled / "d")

    assert toggle_paths(tmp_path, "a.zip", enabled=False) == (
        datapacks / "a.zip",
        datapacks / "a.zip.disabled",
    )
    assert toggle_paths(tmp_path, "c", enabled=False) == (datapacks / "c", disabled / "c")
    assert toggle_paths(tmp_path, "b.zip.disabled", enabled=True) == (
        datapacks / "b.zip.disabled",
        datapacks / "b.zip",
    )
    assert toggle_paths(tmp_path, "d", enabled=True) == (disabled / "d", datapacks / "d")
    assert toggle_paths(tmp_path, "a.zip", enabled=True) is None  # already so
    assert toggle_paths(tmp_path, "d", enabled=False) is None


def test_toggle_unknown_pack(tmp_path: Path) -> None:
    with pytest.raises(NotFoundError) as caught:
        toggle_paths(tmp_path, "absent.zip", enabled=False)

    assert caught.value.code == "datapack_not_found"


@pytest.mark.parametrize("name", ["../x.zip", "a/b.zip", "..", ""])
def test_unsafe_name_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(RuleViolationError) as caught:
        toggle_paths(tmp_path, name, enabled=False)

    assert caught.value.code == "invalid_path"


def test_deletable_prefers_the_active_pack(tmp_path: Path) -> None:
    datapacks = tmp_path / "world" / "datapacks"
    _folder(datapacks / "c")
    _folder(tmp_path / "world" / "datapacks-disabled" / "c")
    _zip(datapacks / "a.zip.disabled", {"pack.mcmeta": MCMETA})

    assert deletable(tmp_path, "c") == datapacks / "c"
    assert deletable(tmp_path, "a.zip.disabled") == datapacks / "a.zip.disabled"
    with pytest.raises(NotFoundError):
        deletable(tmp_path, "z.zip")
