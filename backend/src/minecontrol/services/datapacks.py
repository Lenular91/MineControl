"""Datapacks of a server's world: what is in ``<level-name>/datapacks/``,
enabling, disabling and deleting (ADR 0034).

- A datapack is a ``.zip`` with ``pack.mcmeta`` at its root, or a folder
  holding ``pack.mcmeta``. Minecraft loads both from ``datapacks/``, from
  any server software, since 1.13.
- Minecraft only reads ``.zip`` files there, so a disabled archive becomes
  ``<name>.zip.disabled``. A folder would still be loaded whatever its name:
  a disabled folder is moved to ``<level-name>/datapacks-disabled/``.
- Only ``pack.mcmeta`` (64 KiB at most) and the list of entries are read; an
  archive is never extracted. A pack with ``data/<namespace>/worldgen``,
  ``dimension`` or ``dimension_type`` changes how the world is generated.
- Changes go through ``FileManager.guard``, like any other change to the
  server's files.
"""

import json
import os
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from minecontrol.core.paths import UnsafePathError, validate_component
from minecontrol.db.models import EventLevel, InstalledDatapack, Server
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.file_browser import is_link
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties
from minecontrol.services.servers import ServerService

if TYPE_CHECKING:  # file_manager -> ... -> plugins: imported only for types
    from minecontrol.services.file_manager import FileManager

DATAPACKS_DIR = "datapacks"
DISABLED_DIR = "datapacks-disabled"
ZIP_SUFFIX = ".zip"
DISABLED_SUFFIX = ".disabled"
MCMETA = "pack.mcmeta"
MAX_DATAPACKS = 500
MAX_MCMETA_BYTES = 64 * 1024
MAX_DESCRIPTION = 200
WORLDGEN_FOLDERS = frozenset({"worldgen", "dimension", "dimension_type"})
# Minecraft 1.13, the first release with datapacks.
FIRST_RELEASE = datetime(2018, 7, 18, tzinfo=UTC)


class DatapackProblem(StrEnum):
    INVALID_ZIP = "invalid_zip"
    NO_PACK_MCMETA = "no_pack_mcmeta"
    INVALID_PACK_MCMETA = "invalid_pack_mcmeta"


@dataclass(frozen=True, slots=True)
class DatapackOrigin:
    """The catalogue project MineControl installed it from."""

    project_id: str
    project_name: str
    version_id: str
    version_name: str


@dataclass(frozen=True, slots=True)
class DatapackInfo:
    file_name: str
    enabled: bool
    is_folder: bool
    size_bytes: int  # 0 for a folder
    description: str | None
    pack_format: int | None
    worldgen: bool
    problem: DatapackProblem | None
    origin: DatapackOrigin | None = None


@dataclass(frozen=True, slots=True)
class DatapacksView:
    supported: bool
    world_exists: bool
    datapacks: list[DatapackInfo]


def level_name(server_dir: Path) -> str:
    return read_properties(server_dir / PROPERTIES_FILE).get("level-name", "") or "world"


def world_dir(server_dir: Path) -> Path:
    return server_dir / level_name(server_dir)


def is_archive_name(name: str) -> bool:
    folded = name.casefold()
    return folded.endswith(ZIP_SUFFIX) or folded.endswith(ZIP_SUFFIX + DISABLED_SUFFIX)


def enabled_name(name: str) -> str:
    """``x.zip.disabled`` -> ``x.zip``; anything else unchanged."""
    if name.casefold().endswith(ZIP_SUFFIX + DISABLED_SUFFIX):
        return name[: -len(DISABLED_SUFFIX)]
    return name


def _text(value: Any) -> str:
    """The plain text of a description: a string, a text component or a list of them."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_text(item) for item in value)
    if isinstance(value, dict):
        return _text(value.get("text", "")) + _text(value.get("extra", []))
    return ""


def _mcmeta(data: bytes) -> tuple[str | None, int | None]:
    """Description and pack format; ValueError if it is not a pack.mcmeta."""
    document = json.loads(data.decode("utf-8-sig"))
    pack = document.get("pack") if isinstance(document, dict) else None
    if not isinstance(pack, dict):
        raise ValueError("no pack object")
    description = " ".join(_text(pack.get("description", "")).split())[:MAX_DESCRIPTION]
    pack_format = pack.get("pack_format")
    if isinstance(pack_format, bool) or not isinstance(pack_format, int):
        pack_format = None
    return description or None, pack_format


def _is_worldgen(names: Iterable[str]) -> bool:
    for name in names:
        parts = name.split("/")
        if len(parts) >= 3 and parts[0] == "data" and parts[2] in WORLDGEN_FOLDERS:
            return True
    return False


def _folder_worldgen(path: Path) -> bool:
    data = path / "data"
    if not data.is_dir() or is_link(data):
        return False
    try:
        with os.scandir(data) as namespaces:
            return any(
                (Path(namespace.path) / folder).is_dir()
                for namespace in namespaces
                if namespace.is_dir(follow_symlinks=False)
                for folder in WORLDGEN_FOLDERS
            )
    except OSError:
        return False


def read_datapack(path: Path, *, enabled: bool) -> DatapackInfo:
    """What a pack says about itself; a problem instead of an exception."""
    info = DatapackInfo(path.name, enabled, path.is_dir(), 0, None, None, False, None)
    if info.is_folder:
        mcmeta = path / MCMETA
        if not mcmeta.is_file() or is_link(mcmeta):
            return replace(info, problem=DatapackProblem.NO_PACK_MCMETA)
        if mcmeta.stat().st_size > MAX_MCMETA_BYTES:
            return replace(info, problem=DatapackProblem.INVALID_PACK_MCMETA)
        data = mcmeta.read_bytes()
        info = replace(info, worldgen=_folder_worldgen(path))
    else:
        info = replace(info, size_bytes=path.stat().st_size)
        try:
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
                info = replace(info, worldgen=_is_worldgen(names))
                if MCMETA not in names:
                    return replace(info, problem=DatapackProblem.NO_PACK_MCMETA)
                if archive.getinfo(MCMETA).file_size > MAX_MCMETA_BYTES:
                    return replace(info, problem=DatapackProblem.INVALID_PACK_MCMETA)
                data = archive.read(MCMETA)
        except (zipfile.BadZipFile, NotImplementedError, EOFError, RuntimeError):
            return replace(info, problem=DatapackProblem.INVALID_ZIP)
    try:
        description, pack_format = _mcmeta(data)
    except (ValueError, UnicodeDecodeError):
        return replace(info, problem=DatapackProblem.INVALID_PACK_MCMETA)
    return replace(info, description=description, pack_format=pack_format)


def _scan(directory: Path, *, archives: bool) -> list[Path]:
    if not directory.is_dir() or is_link(directory):
        return []
    found: list[Path] = []
    with os.scandir(directory) as items:
        for item in items:
            if item.is_symlink() or item.is_junction():
                continue
            if item.is_dir(follow_symlinks=False) or (
                archives and item.is_file(follow_symlinks=False) and is_archive_name(item.name)
            ):
                found.append(Path(item.path))
    return found


def list_datapacks(server_dir: Path) -> list[DatapackInfo]:
    """Enabled and disabled packs, by name; links are skipped."""
    world = world_dir(server_dir)
    entries = [
        (path, not path.name.casefold().endswith(DISABLED_SUFFIX))
        for path in _scan(world / DATAPACKS_DIR, archives=True)
    ] + [(path, False) for path in _scan(world / DISABLED_DIR, archives=False)]
    packs: list[DatapackInfo] = []
    for path, enabled in entries[:MAX_DATAPACKS]:
        try:
            packs.append(read_datapack(path, enabled=enabled))
        except (FileNotFoundError, PermissionError):
            continue  # gone since the listing, or held by another program
    packs.sort(key=lambda pack: (pack.file_name.casefold(), not pack.enabled))
    return packs


def check_name(file_name: str) -> str:
    try:
        validate_component(file_name)
    except UnsafePathError as exc:
        raise RuleViolationError("invalid_path", str(exc)) from exc
    return file_name


def _not_found(file_name: str) -> NotFoundError:
    return NotFoundError("datapack_not_found", f"{file_name} is not a datapack of this world.")


def _existing(path: Path, *, folder: bool) -> bool:
    if is_link(path) or is_link(path.parent):
        return False
    return path.is_dir() if folder else path.is_file()


def toggle_paths(server_dir: Path, file_name: str, *, enabled: bool) -> tuple[Path, Path] | None:
    """Where the pack is and where it goes; None if it already is so."""
    check_name(file_name)
    world = world_dir(server_dir)
    active, parked = world / DATAPACKS_DIR, world / DISABLED_DIR
    if is_archive_name(file_name):
        source = active / file_name
        if not _existing(source, folder=False):
            raise _not_found(file_name)
        disabled = file_name.casefold().endswith(DISABLED_SUFFIX)
        if disabled != enabled:
            return None
        target = enabled_name(file_name) if enabled else file_name + DISABLED_SUFFIX
        return source, active / target
    here, there = (parked, active) if enabled else (active, parked)
    if _existing(here / file_name, folder=True):
        return here / file_name, there / file_name
    if _existing(there / file_name, folder=True):
        return None
    raise _not_found(file_name)


def deletable(server_dir: Path, file_name: str) -> Path:
    """The pack to delete: an archive, or a folder (the enabled one first)."""
    check_name(file_name)
    world = world_dir(server_dir)
    if is_archive_name(file_name):
        candidates = [world / DATAPACKS_DIR / file_name]
        folder = False
    else:
        candidates = [world / DATAPACKS_DIR / file_name, world / DISABLED_DIR / file_name]
        folder = True
    for path in candidates:
        if _existing(path, folder=folder):
            return path
    raise _not_found(file_name)


def in_use(file_name: str) -> ConflictError:
    return ConflictError(
        "server_files_in_use", f"{file_name} is in use by another program: try again."
    )


class DatapackManager:
    def __init__(
        self,
        servers: ServerService,
        files: "FileManager",
        released: Callable[[str], datetime | None],
    ) -> None:
        self.servers = servers
        self.files = files
        self.released = released

    def supported(self, server: Server) -> bool:
        """From 1.13; a version the catalogue cannot date is given the benefit."""
        released = self.released(server.minecraft_version)
        return released is None or released >= FIRST_RELEASE

    def require_supported(self, server_id: str) -> Server:
        server = self.servers.get(server_id)
        if not self.supported(server):
            raise RuleViolationError(
                "datapacks_not_supported", "Datapacks exist from Minecraft 1.13."
            )
        return server

    def view(self, server_id: str) -> DatapacksView:
        server = self.servers.get(server_id)
        if not self.supported(server):
            return DatapacksView(supported=False, world_exists=False, datapacks=[])
        server_dir = self.files.layout.server_dir(server_id)
        return DatapacksView(
            supported=True,
            world_exists=(world_dir(server_dir) / "level.dat").is_file(),
            datapacks=self.with_origins(server_id, list_datapacks(server_dir)),
        )

    def installed(self, server_id: str) -> list[InstalledDatapack]:
        """Packs MineControl installed on this server, whether they are still there."""
        statement = select(InstalledDatapack).where(InstalledDatapack.server_id == server_id)
        return list(self.servers.session.scalars(statement))

    def with_origins(self, server_id: str, packs: list[DatapackInfo]) -> list[DatapackInfo]:
        origins = {
            row.file_name.casefold(): DatapackOrigin(
                row.project_id, row.project_name, row.version_id, row.version_name
            )
            for row in self.installed(server_id)
        }
        return [
            replace(pack, origin=origins.get(enabled_name(pack.file_name).casefold()))
            if not pack.is_folder
            else pack
            for pack in packs
        ]

    def _relative(self, server_dir: Path, path: Path) -> str:
        return path.relative_to(server_dir).as_posix()

    def set_enabled(self, server_id: str, file_name: str, *, enabled: bool) -> DatapacksView:
        self.require_supported(server_id)
        server_dir = self.files.layout.server_dir(server_id)
        paths = toggle_paths(server_dir, file_name, enabled=enabled)
        if paths is None:
            return self.view(server_id)
        source, target = paths
        with self.files.guard(
            server_id,
            self._relative(server_dir, source),
            also=self._relative(server_dir, target),
        ) as (server, _):
            if target.exists():
                raise ConflictError("file_exists", f"{target.name} already exists.")
            try:
                target.parent.mkdir(exist_ok=True)
                rename_with_retry(source, target)
            except PermissionError as exc:
                raise in_use(file_name) from exc
            state = "activé" if enabled else "désactivé"
            self.record(server, "enabled" if enabled else "disabled", f"{file_name} {state}")
        return self.view(server_id)

    def delete(self, server_id: str, file_name: str, *, confirm: str) -> DatapacksView:
        """Destructive: the caller repeats the pack's name."""
        self.require_supported(server_id)
        server_dir = self.files.layout.server_dir(server_id)
        path = deletable(server_dir, file_name)
        with self.files.guard(server_id, self._relative(server_dir, path)) as (server, _):
            if confirm != file_name:
                raise RuleViolationError(
                    "confirmation_mismatch", "Repeat the datapack's name to delete it."
                )
            try:
                if path.is_dir():
                    from minecontrol.services.file_manager import _remove_tree  # import cycle

                    _remove_tree(path)  # never enters a link or junction inside
                else:
                    path.unlink()
            except PermissionError as exc:
                raise in_use(file_name) from exc
            except FileNotFoundError:
                pass
            self.forget(server_id, file_name)
            self.record(server, "deleted", f"{file_name} supprimé")
        return self.view(server_id)

    def forget(self, server_id: str, file_name: str) -> None:
        """Drop what MineControl remembered about an installed pack."""
        for row in self.installed(server_id):
            if row.file_name.casefold() == enabled_name(file_name).casefold():
                self.servers.session.delete(row)

    def record(self, server: Server, action: str, message: str) -> None:
        self.servers.events.record(
            EventLevel.INFO, f"datapacks.{action}", f"{server.name} : datapack {message}", server
        )
        self.servers.session.commit()
