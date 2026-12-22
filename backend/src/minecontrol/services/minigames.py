"""Minigames servers: a ready-made lobby and its games (ADR 0053).

A minigames server is a Paper server of one tested Minecraft version, with
four plugins from Modrinth at tested versions, and MineControl's own files:
a data pack that draws the lobby and the arenas at the first start, and the
plugins' settings. Those files and the list of games come from
``assets/minigames.zip``, built by ``tools/minigames/build.py``.

The plugins' own settings files are not copied in the bundle, which only says
what to change in them: they are read from the downloaded jars.
"""

import json
import shutil
import threading
import zipfile
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import httpx2
import yaml

from minecontrol.db.models import ServerSoftware
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import RuleViolationError, UnavailableError
from minecontrol.services.performance_mods import (
    PerformanceMod,
    PerformanceResult,
    install_addons,
)
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.server_properties import update_properties

BUNDLE = Path(__file__).resolve().parents[1] / "assets" / "minigames.zip"
DATAPACK = "world/datapacks/minecontrol-minijeux"
_PAPER = frozenset({ServerSoftware.PAPER})
_FILES = "files/"


@dataclass(frozen=True, slots=True)
class Minigame:
    id: str
    name: str
    description: str
    min_players: int
    max_players: int


@dataclass(frozen=True, slots=True)
class SettingsPatch:
    """What to change in a settings file a plugin ships in its jar."""

    path: str
    project_id: str
    member: str
    set: list[tuple[list[str], Any]]
    remove: list[list[str]]


@dataclass(frozen=True, slots=True)
class MinigamesBundle:
    minecraft_version: str
    plugins: tuple[PerformanceMod, ...]
    games: tuple[Minigame, ...]
    folders: tuple[str, ...]
    patches: tuple[SettingsPatch, ...]
    properties: dict[str, str]


@cache
def minigames_bundle() -> MinigamesBundle:
    with zipfile.ZipFile(BUNDLE) as archive:
        raw = json.loads(archive.read("manifest.json"))
    return MinigamesBundle(
        minecraft_version=raw["minecraft_version"],
        plugins=tuple(
            PerformanceMod(item["project_id"], item["name"], _PAPER, version_id=item["version_id"])
            for item in raw["plugins"]
        ),
        games=tuple(Minigame(**item) for item in raw["games"]),
        folders=tuple(raw["folders"]),
        patches=tuple(
            SettingsPatch(
                path=item["path"],
                project_id=item["project_id"],
                member=item["member"],
                set=[(keys, value) for keys, value in item["set"]],
                remove=item["remove"],
            )
            for item in raw["patches"]
        ),
        properties=raw["properties"],
    )


def check_minigames_server(software: ServerSoftware, minecraft_version: str) -> None:
    """The games' plugins only exist together for Paper and one Minecraft version."""
    if software is not ServerSoftware.PAPER:
        raise RuleViolationError("minigames_needs_paper", "A minigames server runs on Paper.")
    expected = minigames_bundle().minecraft_version
    if minecraft_version.strip() != expected:
        raise RuleViolationError(
            "minigames_version", f"The minigames are made for Minecraft {expected}."
        )


def install_minigames(
    catalog: PluginCatalog,
    client: httpx2.Client,
    directory: Path,
    *,
    cancel: threading.Event | None = None,
) -> PerformanceResult | None:
    """Plugins, settings and data pack. All or nothing: a failure removes the jars
    it added, so that trying again starts afresh. None: already in place, a
    server installed again keeps its world and its settings."""
    if (directory / DATAPACK).exists():
        return None
    bundle = minigames_bundle()
    result = PerformanceResult()
    try:
        result = install_addons(
            catalog,
            client,
            directory,
            ServerSoftware.PAPER,
            bundle.minecraft_version,
            bundle.plugins,
            cancel=cancel,
        )
        if result.missing or result.failed:
            names = ", ".join([*result.missing, *result.failed])
            raise UnavailableError(
                "minigames_plugin_unavailable", f"{names} could not be installed."
            )
        jars = {
            item.project_id: directory / "plugins" / item.file_name for item in result.installed
        }
        _write_settings(directory, bundle, jars)
        update_properties(directory, bundle.properties)
        _write_files(directory)
    except BaseException:
        for item in result.installed:
            (directory / "plugins" / item.file_name).unlink(missing_ok=True)
        raise
    return result


def _write_settings(directory: Path, bundle: MinigamesBundle, jars: dict[str, Path]) -> None:
    for folder in bundle.folders:
        (directory / folder).mkdir(parents=True, exist_ok=True)
    for patch in bundle.patches:
        try:
            with zipfile.ZipFile(jars[patch.project_id]) as jar:
                settings = yaml.safe_load(jar.read(patch.member))
            patched = patch_settings(settings, patch)
        except (KeyError, TypeError, yaml.YAMLError, zipfile.BadZipFile) as exc:
            raise UnavailableError(
                "package_invalid", f"{patch.member} of a minigames plugin is not as expected."
            ) from exc
        target = directory / patch.path
        target.parent.mkdir(parents=True, exist_ok=True)
        text = yaml.safe_dump(patched, allow_unicode=True, sort_keys=False, width=1000)
        target.write_text(text, encoding="utf-8", newline="\n")


def patch_settings(settings: dict[str, Any], patch: SettingsPatch) -> dict[str, Any]:
    """Apply the changes in place; a missing parent is an error (KeyError)."""

    def parent(keys: list[str]) -> dict[str, Any]:
        node = settings
        for key in keys[:-1]:
            node = node[key]
        return node

    for keys, value in patch.set:
        parent(keys)[keys[-1]] = value
    for keys in patch.remove:
        parent(keys).pop(keys[-1], None)
    return settings


def _write_files(directory: Path) -> None:
    """The bundle's own files; the data pack last and at once: it marks the end."""
    staging = directory / ".minigames.part"
    shutil.rmtree(staging, ignore_errors=True)
    try:
        with zipfile.ZipFile(BUNDLE) as archive:
            for entry in archive.infolist():
                if entry.is_dir() or not entry.filename.startswith(_FILES):
                    continue
                name = entry.filename.removeprefix(_FILES)
                root = staging if name.startswith(DATAPACK) else directory
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(entry))
        final = directory / DATAPACK
        final.parent.mkdir(parents=True, exist_ok=True)
        rename_with_retry(staging / DATAPACK, final)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
