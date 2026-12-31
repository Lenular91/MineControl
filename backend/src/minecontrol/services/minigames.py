"""Minigames servers: a ready-made lobby and its games (ADR 0053).

A minigames server is a Paper server of one tested Minecraft version, with
five plugins from Modrinth at tested versions, and MineControl's own files:
a data pack that draws the lobby and the arenas at the first start, and the
plugins' settings. Those files and the list of games come from
``assets/minigames.zip``, built by ``tools/minigames/build.py``.

The plugins' own settings files are not copied in the bundle, which only says
what to change in them: they are read from the downloaded jars.
"""

import json
import re
import shutil
import threading
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import httpx2
import yaml

from minecontrol.db.models import ServerSoftware
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError, RuleViolationError, UnavailableError
from minecontrol.services.file_browser import locate
from minecontrol.services.minigames_tracker import BALCONY, OLD_BALCONY, Arenas
from minecontrol.services.performance_mods import (
    PerformanceMod,
    PerformanceResult,
    install_addons,
)
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.server_properties import (
    PROPERTIES_FILE,
    read_properties,
    update_properties,
)

BUNDLE = Path(__file__).resolve().parents[1] / "assets" / "minigames.zip"
DATAPACK = "world/datapacks/minecontrol-minijeux"
_PAPER = frozenset({ServerSoftware.PAPER})
_FILES = "files/"
_STAGING = ".minigames.part"
PREVIOUS = "minigames-previous"  # what the last update replaced
_PAPER_WORLDS = "config/paper-world-defaults.yml"
_CHAT_KEY = "use-vanilla-world-scoreboard-name-coloring"
_PAPER_GLOBAL = "config/paper-global.yml"
_CLICKS_KEY = "incoming-packet-threshold"
_ARENAS = "plugins/ArenaSpleef/arenas"
_ARENA_ID = re.compile(r"[a-z0-9_]{1,32}")
_ENDS = "data/minijeux/function/soiree"
_ARENA_NUMBER = re.compile(r"scoreboard players set %player% mj_lieu (\d{1,6})\b", re.ASCII)
_WIDE_NUMBERS = 50  # the first revision whose balconies are after 1,000 (ADR 0101)
_ROOM = re.compile(
    r"_[sm]\d+$"
)  # « rush_s2 », the second room of a game; « jump_m2 », its second map
_KEPT_ON_UPDATE = frozenset({"spigot.yml"})  # the server's own settings, maybe changed since


@dataclass(frozen=True, slots=True)
class Minigame:
    id: str
    name: str
    category: str
    description: str
    min_players: int
    max_players: int


@dataclass(frozen=True, slots=True)
class Race:
    """A course whose best time is kept."""

    id: str  # its arena
    game: str
    map: str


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
    revision: int  # raised with every change of the files
    minecraft_version: str
    plugins: tuple[PerformanceMod, ...]
    games: tuple[Minigame, ...]  # in the order of their numbers, which the console prints
    rooms: tuple[tuple[str, str], ...]  # the numbers after: other arenas of a game (id, game)
    races: tuple[Race, ...]
    categories: tuple[str, ...]
    folders: tuple[str, ...]
    patches: tuple[SettingsPatch, ...]
    properties: dict[str, str]

    def by_category(self) -> list[Minigame]:
        """As the compass of the lobby shows them."""
        return sorted(self.games, key=lambda game: self.categories.index(game.category))


@cache
def minigames_bundle() -> MinigamesBundle:
    with zipfile.ZipFile(BUNDLE) as archive:
        raw = json.loads(archive.read("manifest.json"))
    return MinigamesBundle(
        revision=raw["revision"],
        minecraft_version=raw["minecraft_version"],
        plugins=tuple(
            PerformanceMod(item["project_id"], item["name"], _PAPER, version_id=item["version_id"])
            for item in raw["plugins"]
        ),
        games=tuple(Minigame(**item) for item in raw["games"]),
        rooms=tuple((item["id"], item["game"]) for item in raw["rooms"]),
        races=tuple(Race(**item) for item in raw["races"]),
        categories=tuple(raw["categories"]),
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
    result = install_plugins(catalog, client, directory, bundle.plugins, cancel=cancel)
    try:
        jars = {
            item.project_id: directory / "plugins" / item.file_name for item in result.installed
        }
        _write_settings(directory, bundle, jars)
        update_properties(directory, bundle.properties)
        _adjust_paper(directory, directory)
        _write_files(directory)
    except BaseException:
        remove_plugins(directory, result)
        raise
    return result


def install_plugins(
    catalog: PluginCatalog,
    client: httpx2.Client,
    directory: Path,
    plugins: Sequence[PerformanceMod],
    *,
    cancel: threading.Event | None = None,
) -> PerformanceResult:
    """These plugins of the games, at their tested versions: all of them, or none."""
    result = install_addons(
        catalog,
        client,
        directory,
        ServerSoftware.PAPER,
        minigames_bundle().minecraft_version,
        plugins,
        cancel=cancel,
    )
    if result.missing or result.failed:
        remove_plugins(directory, result)
        names = ", ".join([*result.missing, *result.failed])
        raise UnavailableError("minigames_plugin_unavailable", f"{names} could not be installed.")
    return result


def remove_plugins(directory: Path, result: PerformanceResult) -> None:
    for item in result.installed:
        (directory / "plugins" / item.file_name).unlink(missing_ok=True)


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


def _adjust_paper(source: Path, target: Path) -> None:
    """The lines of Paper's own files that the games need."""
    # Paper leaves the teams out of the chat, hence the titles (ADR 0072)
    _paper_line(source, target, _PAPER_WORLDS, "scoreboards", _CHAT_KEY, "true")
    # Beyond nine clicks in 0.3 s it drops the next ones: blocks placed very fast
    # would come back to the hand of who bridges (ADR 0094)
    _paper_line(source, target, _PAPER_GLOBAL, "spam-limiter", _CLICKS_KEY, "disabled")


def _paper_line(source: Path, target: Path, file: str, group: str, key: str, value: str) -> None:
    """One line changes, the others may be the user's.

    Without a file, this one line is enough: Paper adds its defaults at the next start.
    """
    path = source / file
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    line = f"  {key}: {value}"
    text, found = re.subn(rf"(?m)^ +{key}:.*$", line, text)
    if not found:
        text, found = re.subn(rf"(?m)^{group}:[ \t]*$", f"{group}:\n{line}", text)
    if not found:
        text += f"{group}:\n{line}\n"
    written = target / file
    written.parent.mkdir(parents=True, exist_ok=True)
    written.write_text(text, encoding="utf-8", newline="\n")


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


def _extract(archive: zipfile.ZipFile, name: str, target: Path) -> None:
    if not target.parent.is_dir():  # thousands of files, in a few folders
        target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(archive.read(_FILES + name))


def _bundle_files(archive: zipfile.ZipFile) -> list[str]:
    return [
        entry.filename.removeprefix(_FILES)
        for entry in archive.infolist()
        if not entry.is_dir() and entry.filename.startswith(_FILES)
    ]


def _write_files(directory: Path) -> None:
    """The bundle's own files; the data pack last and at once: it marks the end."""
    staging = directory / _STAGING
    shutil.rmtree(staging, ignore_errors=True)
    try:
        with zipfile.ZipFile(BUNDLE) as archive:
            for name in _bundle_files(archive):
                root = staging if name.startswith(DATAPACK) else directory
                _extract(archive, name, root / name)
        final = directory / DATAPACK
        final.parent.mkdir(parents=True, exist_ok=True)
        rename_with_retry(staging / DATAPACK, final)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


# ---------------------------------------------------------------------- update (ADR 0054)


def _datapack_path(directory: Path) -> str:
    """In the world the server uses, which may be a copy under another name."""
    world = read_properties(directory / PROPERTIES_FILE).get("level-name") or "world"
    return f"{world}/{DATAPACK.partition('/')[2]}"


def current_datapack(directory: Path) -> Path:
    return directory / _datapack_path(directory)


def installed_revision(datapack: Path) -> int:
    """Of the files on the server. The first ones did not say it: 1."""
    try:
        return int(json.loads((datapack / "minecontrol.json").read_text("utf-8"))["revision"])
    except (OSError, ValueError, KeyError, TypeError):
        return 1


def installed_arenas(directory: Path) -> Arenas | None:
    """The arenas of a server, by the numbers its console prints.

    A server that was not updated keeps its own numbers: a game added since then moves
    those of the bundle (ADR 0099). Its first files only say them in the settings of each
    arena. None: they cannot be read, or one of them is missing. A list that is not whole
    is worse than none: it would give the points of a game to another one.
    """
    pack = current_datapack(directory)
    try:
        ends = (pack / _ENDS).glob("fin_*.mcfunction")  # one for each arena, in every version
        whole = {path.stem.removeprefix("fin_") for path in ends}
        return _told_at_once(pack, whole) or _told_one_by_one(directory / _ARENAS, whole)
    except (OSError, ValueError):
        return None


def _told_at_once(pack: Path, whole: set[str]) -> Arenas | None:
    try:
        told = json.loads((pack / "minecontrol.json").read_text("utf-8"))
        rooms = [(arena, game) for arena, game in told["arenas"]]
        balcony = BALCONY if told["revision"] >= _WIDE_NUMBERS else OLD_BALCONY
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return _checked(rooms, balcony, whole)


def _told_one_by_one(arenas: Path, whole: set[str]) -> Arenas | None:
    found: dict[int, str] = {}
    balconies = set()
    for path in arenas.glob("*.yml"):
        if path.stem not in whole:
            continue  # a game that an update took away
        numbers = {int(n) for n in _ARENA_NUMBER.findall(path.read_text("utf-8"))} - {0}
        if len(numbers) != 2:  # who plays there, who watches
            return None
        number, watching = sorted(numbers)
        balconies.add(watching - number)
        found[number] = path.stem
    if len(balconies) != 1 or sorted(found) != [*range(1, len(found) + 1)]:
        return None
    rooms = [(found[n], _ROOM.sub("", found[n])) for n in sorted(found)]
    return _checked(rooms, balconies.pop(), whole)


def _checked(rooms: list[tuple[str, str]], balcony: int, whole: set[str]) -> Arenas | None:
    """None: a name that is not one, or not exactly the arenas of the server."""
    names = [name for room in rooms for name in room]
    if not all(isinstance(name, str) and _ARENA_ID.fullmatch(name) for name in names):
        return None
    if balcony not in (BALCONY, OLD_BALCONY) or not 0 < len(rooms) < balcony:
        return None
    if len(rooms) != len(whole) or {arena for arena, _ in rooms} != whole:
        return None
    return Arenas(tuple(rooms), balcony)


def update_minigames(directory: Path, jars: dict[str, str]) -> None:
    """This version's data pack and settings, on a stopped server.

    ``jars`` gives the file name of each plugin MineControl installed. Everything
    is prepared aside, then put in place, the data pack last. What is replaced
    goes to ``minigames-previous``, and comes back if a file cannot be changed.
    """
    bundle = minigames_bundle()
    pack = _datapack_path(directory)
    staging = directory / _STAGING
    shutil.rmtree(staging, ignore_errors=True)
    try:
        staging.mkdir()
        _write_settings(staging, bundle, _installed_jars(directory, bundle, jars))
        with zipfile.ZipFile(BUNDLE) as archive:
            for name in _bundle_files(archive):
                if name not in _KEPT_ON_UPDATE:
                    _extract(archive, name, staging / name.replace(DATAPACK, pack, 1))
        _adjust_paper(directory, staging)
        shutil.copy2(directory / PROPERTIES_FILE, staging / PROPERTIES_FILE)
        display = {k: v for k, v in bundle.properties.items() if "resource-pack" in k}
        update_properties(staging, display)
        files = [
            path.relative_to(staging).as_posix() for path in staging.rglob("*") if path.is_file()
        ]
        names = [name for name in files if not name.startswith(f"{pack}/")]
        _swap(directory, staging, [*sorted(names), pack])
    except OSError as exc:
        raise ConflictError(
            "server_files_in_use", "A file of this server is used by another program."
        ) from exc
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def _installed_jars(
    directory: Path, bundle: MinigamesBundle, jars: dict[str, str]
) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for plugin in bundle.plugins:
        name = jars.get(plugin.project_id)
        path = None if name is None else locate(directory, f"plugins/{name}")
        if path is None or not path.is_file():
            raise ConflictError(
                "minigames_plugin_missing", f"{plugin.name} is missing or disabled on this server."
            )
        found[plugin.project_id] = path
    return found


def _swap(directory: Path, staging: Path, names: list[str]) -> None:
    """Each name (a file, or the data pack's folder) from ``staging`` to the server."""
    targets = {name: locate(directory, name) for name in names}  # refuses links
    previous = locate(directory, PREVIOUS)
    if previous.exists():
        shutil.rmtree(previous)
    moved: list[tuple[Path, Path]] = []  # source, target: undone in reverse
    try:
        for name, target in targets.items():
            if target.exists():
                kept = previous / name
                kept.parent.mkdir(parents=True, exist_ok=True)
                rename_with_retry(target, kept)
                moved.append((target, kept))
            target.parent.mkdir(parents=True, exist_ok=True)
            rename_with_retry(staging / name, target)
            moved.append((staging / name, target))
    except BaseException:
        for source, target in reversed(moved):
            rename_with_retry(target, source)
        raise
