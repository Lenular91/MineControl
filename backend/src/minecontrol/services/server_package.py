"""The .minecontrol.zip file that carries a server to another PC (ADR 0035).

Content:

- ``minecontrol-export.json``: the format, MineControl's version, the server's
  settings and every backup's metadata, ``current_backup`` naming the fresh
  backup made by the export (the server as it is);
- ``backups/<id>.zip``: each backup's archive, stored as is (no recompression);
- ``stats.json``: the player statistics snapshots (ADR 0033);
- ``catalog.json``: what was installed from a catalogue (plugins, datapacks)
  and the modpack the server was made from;
- ``modpack.mrpack``: for a modpack server, the pack it was made from.

Reading checks everything before anything is written: the manifest, the
format, and that each name in the file is one of the expected ones (so no
``..``, drive or absolute path can ever be extracted). A backup's sha256 is
checked while it is copied out.
"""

import hashlib
import json
import re
import threading
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from minecontrol.db.models import (
    MAX_BACKUP_LABEL_LENGTH,
    MAX_SERVER_PORT,
    MIN_MEMORY_MB,
    MIN_SERVER_PORT,
    BackupKind,
    Difficulty,
    FkCombat,
    GameMode,
    JvmProfile,
    ServerSoftware,
)
from minecontrol.services import fk_commands as fk
from minecontrol.services.backup_archive import CHUNK, PARTIAL_SUFFIX, BackupCancelledError
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.fallen_kingdom import FkTeam, check_teams
from minecontrol.services.fk_layout import MAX_PLAYERS, MAX_TEAMS, MIN_PLAYERS, border_side
from minecontrol.services.fk_maps import MAP_CAPACITY, Arena
from minecontrol.services.fk_setup import check_fk_server
from minecontrol.services.servers import MAX_MOTD_LENGTH

PACKAGE_FORMAT = 1
MANIFEST_NAME = "minecontrol-export.json"
STATS_NAME = "stats.json"
CATALOG_NAME = "catalog.json"
MODPACK_NAME = "modpack.mrpack"  # a modpack server's pack, for its players
SUFFIX = ".minecontrol.zip"
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_JSON_BYTES = 512 * 1024 * 1024  # stats.json of a server played for years
_BACKUP_ENTRY = re.compile(r"^backups/([0-9a-f]{32})\.zip$")
_ID = r"^[0-9a-f]{32}$"
# Forbidden in Windows file names, plus control characters.
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class PackageSettings(BaseModel):
    """The server's settings kept in MineControl's database."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64)
    software: ServerSoftware
    minecraft_version: str = Field(min_length=1, max_length=64)
    software_build: int | None
    loader_version: str | None = Field(max_length=64)
    java_major: int = Field(ge=8, le=99)
    memory_min_mb: int = Field(ge=MIN_MEMORY_MB)
    memory_max_mb: int = Field(ge=MIN_MEMORY_MB)
    port: int = Field(ge=MIN_SERVER_PORT, le=MAX_SERVER_PORT)
    max_players: int = Field(ge=1, le=1000)
    gamemode: GameMode
    difficulty: Difficulty
    motd: str = Field(max_length=MAX_MOTD_LENGTH)
    jvm_profile: JvmProfile
    restart_on_crash: bool
    daily_restart_minute: int | None = Field(ge=0, lt=24 * 60)
    backup_interval_hours: int | None
    backup_keep: int | None
    vanilla_optimized: bool = False  # absent from files exported before ADR 0038
    minigames: bool = False  # absent from files exported before ADR 0053


class PackageBackup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=_ID)
    created_at: datetime
    kind: BackupKind
    label: str | None = Field(max_length=MAX_BACKUP_LABEL_LENGTH)
    minecraft_version: str = Field(min_length=1, max_length=64)
    size_bytes: int = Field(ge=0)
    file_count: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    running: bool


class PackageGame(BaseModel):
    """Portable FK configuration. No live process state or foreign server IDs."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    combat: FkCombat
    expected_players: int = Field(ge=MIN_PLAYERS, le=MAX_PLAYERS)
    border_side: int
    game_master: str | None
    teams: list[FkTeam] = Field(max_length=MAX_TEAMS)
    rules: dict[str, int | bool] = Field(max_length=40)
    rules_pending: bool
    prepared_teams: list[str] = Field(max_length=MAX_TEAMS)
    layout_world: str | None = Field(default=None, max_length=255)
    arenas: dict[str, dict[str, int | str]] = Field(default_factory=dict)
    pregame_backup_id: str | None = Field(pattern=_ID)

    def check(self, settings: PackageSettings, backups: set[str]) -> None:
        check_fk_server(settings.software, settings.minecraft_version, self.combat)
        if self.border_side != border_side(self.expected_players):
            raise _invalid("inconsistent game border.")
        if self.pregame_backup_id is not None and self.pregame_backup_id not in backups:
            raise _invalid("the pre-game backup is missing.")
        for key, value in self.arenas.items():
            if not key:
                if set(value) != {"request"} or value["request"] not in MAP_CAPACITY:
                    raise _invalid("unknown map selection.")
                continue
            if len(key) > 255 or key != key.casefold() or "/" in key or "\\" in key:
                raise _invalid("invalid arena name.")
            try:
                area = Arena.model_validate(value)
            except ValidationError as exc:
                raise _invalid("invalid arena dimensions.") from exc
            if key == (self.layout_world or "world") and (
                len(self.teams) > area.capacity or any(t.block for t in self.teams)
            ):
                raise _invalid("incompatible arena.")
        check_teams(self.game_master, self.teams)
        for team in self.teams:
            if max(abs(team.x), abs(team.z)) > 30_000_000:
                raise _invalid("invalid base coordinates.")
        for name in self.prepared_teams:
            fk.valid_team(name)
        for name, rule in self.rules.items():
            fk.valid_rule(name, rule)
        fk.rule_commands(self.rules)


class PackageManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: int
    app_version: str = Field(max_length=64)
    exported_at: datetime
    settings: PackageSettings
    backups: list[PackageBackup] = Field(min_length=1)
    current_backup: str = Field(pattern=_ID)
    fallen_kingdom: PackageGame | None = None


@dataclass(frozen=True, slots=True)
class OpenedPackage:
    manifest: PackageManifest
    stats: list[dict[str, Any]]
    catalog: dict[str, Any]
    backups: dict[str, zipfile.ZipInfo]  # by backup id
    modpack: zipfile.ZipInfo | None


def _invalid(detail: str) -> RuleViolationError:
    return RuleViolationError(
        "export_file_invalid", f"This file is not a server exported by MineControl: {detail}"
    )


def package_name(server_name: str, day: date) -> str:
    """``<name>-<YYYY-MM-DD>.minecontrol.zip``, valid as a Windows file name."""
    name = _FORBIDDEN.sub("-", server_name).strip(" .") or "serveur"
    return f"{name}-{day.isoformat()}{SUFFIX}"


def _unused_fields(manifest: PackageManifest) -> dict[str, Any]:
    """Newer fields left out when they say nothing: older versions can read the file."""
    unused: dict[str, Any] = {}
    if manifest.fallen_kingdom is None:
        unused["fallen_kingdom"] = True
    elif not manifest.fallen_kingdom.arenas:
        unused["fallen_kingdom"] = {"arenas", "layout_world"}
    if not manifest.settings.minigames:
        unused["settings"] = {"minigames"}
    return unused


def write_package(
    target: Path,
    manifest: PackageManifest,
    archives: dict[str, Path],
    stats: list[dict[str, Any]],
    catalog: dict[str, Any],
    *,
    modpack: Path | None = None,
    progress: Callable[[int], None],
) -> None:
    """Write ``target`` (via ``target.partial``), reporting the archive bytes copied."""
    partial = target.with_name(target.name + PARTIAL_SUFFIX)
    done = 0
    try:
        with zipfile.ZipFile(partial, "w", allowZip64=True) as package:
            package.writestr(
                MANIFEST_NAME,
                manifest.model_dump_json(
                    indent=2,
                    exclude=_unused_fields(manifest),
                ),
                compress_type=zipfile.ZIP_DEFLATED,
            )
            package.writestr(STATS_NAME, json.dumps(stats), compress_type=zipfile.ZIP_DEFLATED)
            package.writestr(
                CATALOG_NAME,
                json.dumps(catalog, ensure_ascii=False),
                compress_type=zipfile.ZIP_DEFLATED,
            )
            copies = [
                (f"backups/{backup.id}.zip", archives[backup.id]) for backup in manifest.backups
            ]
            if modpack is not None:
                copies.append((MODPACK_NAME, modpack))
            for name, path in copies:
                info = zipfile.ZipInfo(name)
                info.compress_type = zipfile.ZIP_STORED  # already compressed
                with (
                    path.open("rb") as source,
                    package.open(info, "w", force_zip64=True) as sink,
                ):
                    while chunk := source.read(CHUNK):
                        sink.write(chunk)
                        done += len(chunk)
                        progress(done)
        rename_with_retry(partial, target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def _read_json(package: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> Any:
    if info.file_size > limit:
        raise _invalid(f"{info.filename} is too large.")
    try:
        return json.loads(package.read(info))
    except (ValueError, zipfile.BadZipFile) as exc:
        raise _invalid(f"{info.filename} is unreadable.") from exc


def read_package(path: Path) -> OpenedPackage:
    """Open and check a package; nothing is extracted."""
    try:
        with zipfile.ZipFile(path) as package:
            return _read(package)
    except (zipfile.BadZipFile, OSError) as exc:
        raise _invalid("it is not a valid zip file.") from exc


def _read(package: zipfile.ZipFile) -> OpenedPackage:
    entries: dict[str, zipfile.ZipInfo] = {}
    backups: dict[str, zipfile.ZipInfo] = {}
    for info in package.infolist():
        name = info.filename
        if name in entries:
            raise _invalid(f"{name!r} appears twice.")
        entries[name] = info
        match = _BACKUP_ENTRY.match(name)
        if match is not None:
            backups[match.group(1)] = info
        elif name not in {MANIFEST_NAME, STATS_NAME, CATALOG_NAME, MODPACK_NAME}:
            raise _invalid(f"unexpected entry {name!r}.")
    for required in (MANIFEST_NAME, STATS_NAME, CATALOG_NAME):
        if required not in entries:
            raise _invalid(f"{required} is missing.")
    raw = _read_json(package, entries[MANIFEST_NAME], MAX_MANIFEST_BYTES)
    if not isinstance(raw, dict) or not isinstance(raw.get("format"), int):
        raise _invalid("its manifest is unreadable.")
    if raw["format"] != PACKAGE_FORMAT:
        raise RuleViolationError(
            "export_file_too_new",
            "This file was exported by a newer version of MineControl: update MineControl.",
        )
    try:
        manifest = PackageManifest.model_validate(raw)
    except ValidationError as exc:
        raise _invalid("its manifest is not valid.") from exc
    listed = {backup.id for backup in manifest.backups}
    if len(listed) != len(manifest.backups) or listed != set(backups):
        raise _invalid("its backups do not match its manifest.")
    if manifest.fallen_kingdom is not None:
        manifest.fallen_kingdom.check(manifest.settings, listed)
    if manifest.current_backup not in listed:
        raise _invalid("the server's current state is missing.")
    stats = _read_json(package, entries[STATS_NAME], MAX_JSON_BYTES)
    catalog = _read_json(package, entries[CATALOG_NAME], MAX_MANIFEST_BYTES)
    if not isinstance(stats, list) or not all(isinstance(item, dict) for item in stats):
        raise _invalid("stats.json is not valid.")
    if not isinstance(catalog, dict):
        raise _invalid("catalog.json is not valid.")
    return OpenedPackage(manifest, stats, catalog, backups, entries.get(MODPACK_NAME))


def extract_backup(
    path: Path,
    info: zipfile.ZipInfo,
    target: Path,
    sha256: str | None,
    *,
    cancel: threading.Event,
) -> None:
    """Copy one entry (a backup, or the modpack) to ``target``; ``sha256`` checked if given."""
    partial = target.with_name(target.name + PARTIAL_SUFFIX)
    digest = hashlib.sha256()
    try:
        try:
            with (
                zipfile.ZipFile(path) as package,
                package.open(info) as source,
                partial.open("wb") as sink,
            ):
                while chunk := source.read(CHUNK):
                    if cancel.is_set():
                        raise BackupCancelledError
                    digest.update(chunk)
                    sink.write(chunk)
        except zipfile.BadZipFile as exc:  # e.g. a CRC error
            raise ConflictError("backup_corrupted", "A backup in this file is damaged.") from exc
        if sha256 is not None and digest.hexdigest() != sha256:
            raise ConflictError("backup_corrupted", "A backup in this file is damaged.")
        rename_with_retry(partial, target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
