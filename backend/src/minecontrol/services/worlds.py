"""World management within a server. Creating a world never changes level-name."""

import os
import re
import shutil
import stat
import tempfile
import uuid
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Never

from sqlalchemy.orm import Session

from minecontrol.core.paths import UnsafePathError, validate_component
from minecontrol.db.models import (
    EventLevel,
    InstallState,
    PregenState,
    Server,
    ServerSoftware,
    WorldPregen,
)
from minecontrol.services import fk_catalog, fk_hanami
from minecontrol.services.backup_archive import EXCLUDED_TOP, check_free_space
from minecontrol.services.backups import BackupManager
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.file_browser import is_link, locate
from minecontrol.services.file_manager import PROTECTED_FILES, UPLOADS_DIR, FileManager
from minecontrol.services.fk_maps import MAP_CAPACITY, inherit, prepare_hanami, switch_world
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.map_export import TERRAIN
from minecontrol.services.minigames import DATAPACK
from minecontrol.services.server_properties import (
    PROPERTIES_FILE,
    read_properties,
    update_properties,
)
from minecontrol.services.world_archive import DIMENSIONS, unpack_world

RESERVED = (
    EXCLUDED_TOP
    | PROTECTED_FILES
    | {
        "plugins",
        "mods",
        "config",
        "defaultconfigs",
        "crash-reports",
        "resourcepacks",
        "datapacks",
        "backups",
        "debug",
        "kubejs",
        "scripts",
        "global_packs",
        "whitelist.json",
        "ops.json",
        "banned-players.json",
        "banned-ips.json",
        "usercache.json",
        "bukkit.yml",
        "spigot.yml",
        "paper.yml",
    }
)


@dataclass(frozen=True)
class World:
    name: str
    modified_at: datetime
    nether: bool
    end: bool


@dataclass(frozen=True)
class WorldLibrary:
    current: str
    worlds: list[World]
    busy: bool
    pregen_pending: bool


def _validate(name: str) -> None:
    try:
        validate_component(name)
    except UnsafePathError as exc:
        raise RuleViolationError("invalid_world_name", "Invalid world name.") from exc
    if (
        name != name.strip()
        or len(name) > 80
        or name.startswith(".")
        or name.casefold() in RESERVED
        or name.casefold().endswith(DIMENSIONS)
    ):
        raise RuleViolationError("invalid_world_name", "Invalid or reserved world name.")


def _current(directory: Path) -> str:
    name = read_properties(locate(directory, PROPERTIES_FILE)).get("level-name") or "world"
    _validate(name)
    return name


def active_terrain(directory: Path) -> tuple[str, Path]:
    """Validated overworld root, shared by the library and the FK map reader."""
    name = _current(directory)
    return name, _roots(directory, name, paper=False)["main"]


def _missing() -> NotFoundError:
    return NotFoundError("world_not_found", "This world no longer exists.")


def _roots(directory: Path, name: str, *, paper: bool) -> dict[str, Path]:
    _validate(name)
    root = locate(directory, name)
    if not root.is_dir() or not locate(root, "level.dat").is_file():
        raise _missing()
    roots = {"main": root}
    if paper:
        for suffix in DIMENSIONS:
            sibling = locate(directory, name + suffix)
            if sibling.exists():
                if not sibling.is_dir() or not locate(sibling, "level.dat").is_file():
                    raise ConflictError("invalid_dimension", "Incomplete Paper dimension.")
                roots["main" + suffix] = sibling
    return roots


def _world(directory: Path, name: str, *, paper: bool) -> World:
    roots = _roots(directory, name, paper=paper)
    root = roots["main"]
    modified = (root / "level.dat").stat().st_mtime
    return World(
        name,
        datetime.fromtimestamp(modified, UTC),
        "main_nether" in roots
        or locate(root, "DIM-1").is_dir()
        or locate(root, "dimensions/minecraft/the_nether").is_dir(),
        "main_the_end" in roots
        or locate(root, "DIM1").is_dir()
        or locate(root, "dimensions/minecraft/the_end").is_dir(),
    )


def _available(directory: Path, name: str) -> None:
    _validate(name)
    # Reserve the configured folder even before the first start. Importing must
    # never silently select a map, or mix it with another world's dimensions.
    existing = {p.name.casefold() for p in directory.iterdir()} | {_current(directory).casefold()}
    for suffix in ("", *DIMENSIONS):
        target = name + suffix
        if target.casefold() in existing or locate(directory, target).exists():
            raise ConflictError("world_exists", "This world or a dimension already exists.")


def prepare_world_switch(
    session: Session, server: Server, directory: Path, name: str, *, allow_new: bool = False
) -> None:
    """Called under the server reservation, including changes via the property editor."""
    _validate(name)
    if allow_new and not locate(directory, name).exists():
        for suffix in DIMENSIONS:
            if locate(directory, name + suffix).exists():
                raise ConflictError("world_exists", "This dimension already exists.")
    else:
        _roots(directory, name, paper=server.software == ServerSoftware.PAPER)
    if server.minigames:
        # The lobby, the arenas and their rules live in the world's data pack.
        pack = locate(directory, f"{name}/{DATAPACK.partition('/')[2]}")
        if not pack.is_dir():
            raise ConflictError("minigames_world", "This world does not hold the minigames.")
    if server.fk_game is not None:
        switch_world(server.fk_game, directory, name)
    job = session.get(WorldPregen, server.id)
    if job is not None:
        if (
            server.fk_game is not None
            and job.state == PregenState.WAITING
            and not job.started
            and not job.chunks
        ):
            return  # A new FK server may choose its map before its first start.
        if job.state != PregenState.DONE:
            raise ConflictError("world_pregen_pending", "Finish pre-generation first.")
        # Completion is specific to the old world. Keep Chunky, never automatically
        # start a new job on the next world or claim it has been generated.
        session.delete(job)


def _unreadable(error: OSError) -> Never:
    raise ConflictError("world_unreadable", "Cannot read all files of this world.") from error


def _duplicate(roots: dict[str, Path], staging: Path, *, terrain_only: bool = False) -> None:
    """A local copy includes player data, custom dimensions and datapacks. No links or locks."""
    files: list[tuple[Path, Path, int]] = []
    for key, root in roots.items():
        for path, folders, names in os.walk(root, onerror=_unreadable, followlinks=False):
            here = Path(path)
            destination = staging / key / here.relative_to(root)
            destination.mkdir()
            for item in folders + names:
                if is_link(here / item):
                    raise RuleViolationError("link_not_followed", "The world contains a link.")
            for name in names:
                if name.casefold() == "session.lock" or (
                    here == root and name.casefold() == "uid.dat"
                ):
                    continue
                source = here / name
                if terrain_only:
                    relative = source.relative_to(root).as_posix()
                    if relative != "level.dat" and not TERRAIN.fullmatch(relative):
                        continue
                info = source.stat(follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    raise ConflictError("world_unreadable", "Not a regular world file.")
                files.append((source, destination / name, info.st_size))
    check_free_space(staging, sum(size for _, _, size in files))
    for source, target, size in files:
        if is_link(source):
            raise RuleViolationError("link_not_followed", "The world contains a link.")
        shutil.copyfile(source, target, follow_symlinks=False)
        if is_link(target) or target.stat().st_size != size:
            raise ConflictError("server_files_changed", "World changed during the copy.")


def _publish(staging: Path, directory: Path, name: str) -> None:
    # Publish the primary folder last. Existing worlds are never moved or deleted.
    _available(directory, name)
    moved: list[tuple[Path, Path]] = []
    try:
        for suffix in (*DIMENSIONS, ""):
            source = staging / ("main" + suffix)
            if source.is_dir():
                target = locate(directory, name + suffix)
                rename_with_retry(source, target)
                moved.append((source, target))
    except (OSError, RuleViolationError):
        for source, target in reversed(moved):
            rename_with_retry(target, source)
        raise


class Worlds:
    def __init__(self, files: FileManager, backups: BackupManager) -> None:
        self.files = files
        self.backups = backups

    def _installed(self, server_id: str) -> tuple[Server, Path]:
        server = self.files.servers.get(server_id)
        if self.files.installer.is_installing(server_id):
            raise ConflictError("install_running", "Installation in progress.")
        directory = locate(self.files.layout.servers_dir, server_id)
        if server.install_state is not InstallState.INSTALLED or not directory.is_dir():
            raise RuleViolationError("server_not_installed", "Install the server first.")
        return server, directory

    def _pending(self, server_id: str) -> bool:
        job = self.files.servers.session.get(WorldPregen, server_id)
        if job is None or job.state == PregenState.DONE:
            return False
        return not (
            job.state == PregenState.WAITING
            and not job.started
            and not job.chunks
            and self.files.servers.get(server_id).fk_game is not None
        )

    def list(self, server_id: str) -> WorldLibrary:
        server, directory = self._installed(server_id)
        try:
            current = _current(directory)
            worlds = []
            for entry in directory.iterdir():
                if (
                    is_link(entry)
                    or not entry.is_dir()
                    or is_link(entry / "level.dat")
                    or not (entry / "level.dat").is_file()
                ):
                    continue
                try:
                    world = _world(
                        directory, entry.name, paper=server.software == ServerSoftware.PAPER
                    )
                except RuleViolationError as exc:
                    if exc.code != "invalid_world_name":
                        raise
                    continue
                worlds.append(world)
            worlds.sort(key=lambda w: (w.name.casefold() != current.casefold(), w.name.casefold()))
            return WorldLibrary(
                current, worlds, self.backups.changing_world(server_id), self._pending(server_id)
            )
        except OSError as exc:
            _unreadable(exc)

    @contextmanager
    def _change(self, server_id: str) -> Iterator[tuple[Server, Path]]:
        with self.backups.world_change(server_id):
            if self.files.lifecycle.status(server_id).status != ServerStatus.STOPPED:
                raise ConflictError("world_in_use", "Stop the server first.")
            try:
                yield self._installed(server_id)
            except OSError as exc:
                raise ConflictError("server_files_in_use", "World files unavailable.") from exc

    def _record(self, server: Server, kind: str, message: str) -> None:
        service = self.files.servers
        service.events.record(EventLevel.INFO, kind, f"{server.name} : {message}", server)
        service.session.commit()

    def uploads(self) -> Path:
        uploads = locate(self.files.layout.cache_dir, UPLOADS_DIR)
        uploads.mkdir(exist_ok=True)
        return uploads

    def _original(self, sid: str, token: str) -> Path:
        if not re.fullmatch("[0-9a-f]{32}", token):
            raise _missing()
        parent = locate(self.files.layout.backups_dir, sid)
        parent.mkdir(exist_ok=True)
        return locate(parent, f"{token}.world")

    def _remember(self, server: Server, name: str, staging: Path) -> None:
        game = server.fk_game
        if not game:
            return
        token = uuid.uuid4().hex
        path = self._original(server.id, token)
        # Repack only the selected terrain. A ZIP can also contain executables,
        # server settings or player information that must never enter the library.
        files = [p for p in staging.rglob("*") if p.is_file()]
        check_free_space(path.parent, sum(p.stat().st_size for p in files))
        try:
            with zipfile.ZipFile(
                path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=1
            ) as archive:
                for file in files:
                    archive.write(file, file.relative_to(staging).as_posix())
        except Exception:
            path.unlink(missing_ok=True)
            raise
        game.originals = {**game.originals, name.casefold(): token}

    def install_fk(self, sid: str, expected: str, key: str, confirm: str | None) -> str:
        """Always publish a fresh folder. An original never replaces a live world."""
        with self._change(sid) as (server, directory):
            game = server.fk_game
            if game is None:
                raise NotFoundError("not_fallen_kingdom", "Not a Fallen Kingdom server.")
            if _current(directory) != expected:
                raise ConflictError("world_changed", "World changed.")
            if self._pending(sid):
                raise ConflictError("world_pregen_pending", "Finish pre-generation first.")
            if key == "reference":
                if expected.casefold() in game.originals:
                    raise ConflictError("world_exists", "This world already has an original.")
                with tempfile.TemporaryDirectory(
                    dir=self.uploads(), ignore_cleanup_errors=True
                ) as work:
                    roots = _roots(directory, expected, paper=True)
                    _duplicate(roots, Path(work), terrain_only=True)
                    self._remember(server, expected, Path(work))
                self._record(
                    server, "world.reference", f"Terrain initial enregistré pour « {expected} »"
                )
                return expected
            reset = key == "original"
            if reset and (confirm or "").strip().casefold() != server.name.casefold():
                raise RuleViolationError("confirmation_mismatch", "Confirm the server name.")
            if not reset:
                if key not in (*fk_catalog.FILES, "oldschool", fk_hanami.KEY):
                    raise RuleViolationError("fk_map_download", "Unknown source.")
                if MAP_CAPACITY[key] < max(game.target_teams or 2, len(game.teams)):
                    raise ConflictError("fk_capacity", "Too few bases.")
                if key == "oldschool" and tuple(
                    int(v) for v in re.findall(r"\d+", server.minecraft_version)[:2]
                ) < (26, 3):
                    raise ConflictError("fk_map_version", "Minecraft 26.3 required.")
                if key == fk_hanami.KEY:
                    fk_hanami.check_version(server.minecraft_version)
            shipped = key == fk_hanami.KEY
            prefix = "FK_reset_" if reset else f"FK_{key}_"
            if shipped or (reset and fk_hanami.is_world(expected)):
                prefix = fk_hanami.PREFIX  # tells which map it is
            name = prefix + uuid.uuid4().hex[:8]
            _available(directory, name)
            with tempfile.TemporaryDirectory(
                dir=self.uploads(), ignore_cleanup_errors=True
            ) as temp:
                staging = Path(temp) / "stage"
                staging.mkdir()
                if shipped:
                    check_free_space(staging, fk_hanami.SIZE)
                    fk_hanami.build(server.minecraft_version, staging / "main")
                elif reset:
                    token = game.originals.get(expected.casefold(), "")
                    source = self._original(sid, token)
                    if not source.is_file():
                        raise _missing()
                else:
                    source = Path(temp) / "map.zip"
                    fk_catalog.download(key, source)
                if not shipped:
                    unpack_world(source, staging, paper=True)
                _roots(staging, "main", paper=True)
                if shipped:
                    prepare_hanami(game, name)
                elif reset:
                    inherit(game, expected, name)
                prepare_world_switch(
                    self.files.servers.session, server, directory, name, allow_new=True
                )
                if reset:
                    game.originals = {**game.originals, name.casefold(): token}
                else:
                    self._remember(server, name, staging)
                game.arenas = {k: v for k, v in game.arenas.items() if k}
                if not reset and not shipped:
                    game.arenas = {**game.arenas, "": {"request": key}}
                _publish(staging, directory, name)
                changes = {"level-name": name}
                if shipped:  # the arrival is part of the ground the teams fight for
                    changes["spawn-protection"] = "0"
                update_properties(directory, changes)
                self._record(server, "world.selected", f"Nouvelle copie FK « {name} »")
            return name

    def preflight(self, server_id: str, name: str, size: int) -> None:
        with self._change(server_id) as (_, directory):
            _available(directory, name)
            check_free_space(self.uploads(), size)
        # Release the read transaction while the browser streams the upload.
        self.files.servers.session.rollback()

    def create(self, server_id: str, name: str, source: str | Path) -> int:
        """A Path is a private uploaded ZIP. A string names a local source world."""
        with self._change(server_id) as (server, directory):
            _available(directory, name)
            paper = server.software == ServerSoftware.PAPER
            with tempfile.TemporaryDirectory(
                dir=self.uploads(), ignore_cleanup_errors=True
            ) as temp:
                staging = Path(temp)
                ignored = 0
                if isinstance(source, Path):
                    ignored = unpack_world(source, staging, paper=paper)
                    _roots(staging, "main", paper=paper)
                    self._remember(server, name, staging)
                else:
                    _duplicate(_roots(directory, source, paper=paper), staging)
                _publish(staging, directory, name)
            if isinstance(source, Path):
                self._record(server, "world.imported", f"Monde « {name} » importé")
            else:
                self._record(
                    server, "world.duplicated", f"Monde « {source} » copié vers « {name} »"
                )
            return ignored

    def select(self, server_id: str, name: str, expected: str) -> None:
        with self._change(server_id) as (server, directory):
            if expected != _current(directory):
                raise ConflictError("world_changed", "The selected world changed. Refresh first.")
            if name == expected:
                _roots(directory, name, paper=server.software == ServerSoftware.PAPER)
                return
            prepare_world_switch(self.files.servers.session, server, directory, name)
            update_properties(directory, {"level-name": name})
            self._record(server, "world.selected", f"Monde « {name} » choisi au prochain démarrage")
