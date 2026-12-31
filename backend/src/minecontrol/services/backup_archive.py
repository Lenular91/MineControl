"""Writing a server folder into a .zip archive (ADR 0018).

What is saved: the whole server folder (worlds, ``server.properties``,
player lists, plugins and their settings), except what MineControl or the
server recreate: ``server.jar``, ``logs/``, the caches of the bundled jars
(``cache/``, ``libraries/``, ``versions/``; for Fabric, ``minecraft-server.jar``
and ``.fabric/``) and ``session.lock`` files.

Links and junctions are never followed: a backup only holds files that are
really inside the server folder. The archive is written next to its final
name and renamed once complete, so a backup is either whole or absent.
"""

import hashlib
import json
import os
import re
import shutil
import stat
import threading
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Never

from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError, RuleViolationError

MANIFEST = "minecontrol-backup.json"
FORMAT = 1
PARTIAL_SUFFIX = ".partial"
EXCLUDED_TOP = frozenset(
    # Fabric (ADR 0024): Mojang's jar, and .fabric/, the remapped jars it rebuilds
    {
        "server.jar",
        "minecraft-server.jar",
        ".fabric",
        "logs",
        "cache",
        "libraries",
        "versions",
        MANIFEST,
        # What an update of the minigames replaced, or prepares (ADR 0103)
        ".minecontrol-update",
        "minigames-previous",
    }
)
EXCLUDED_ANYWHERE = frozenset({"session.lock"})
# Already compressed: deflating them again costs time for nothing.
STORED_SUFFIXES = frozenset({".mca", ".mcc", ".dat", ".dat_old", ".gz", ".zip", ".jar", ".png"})
# The password of MineControl's own RCON, never the user's (ADR 0104)
_OWN_SECRETS = re.compile(
    rb"^\s*(?:management-server-secret[\s:=]|rcon\.password\s*[:=]?\s*minecontrol-)", re.I
)
CHUNK = 1024 * 1024
FREE_SPACE_MARGIN = 100 * 1024 * 1024
_ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


class BackupCancelledError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class SourceFile:
    path: Path
    name: str  # inside the archive, "/" separated
    size: int
    mtime: float


@dataclass(frozen=True, slots=True)
class ArchiveResult:
    size_bytes: int
    file_count: int
    sha256: str


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def source_files(directory: Path) -> list[SourceFile]:
    """The files to save, sorted by name; links and junctions are skipped."""
    files: list[SourceFile] = []

    def unreadable(error: OSError) -> Never:
        raise ConflictError(
            "backup_source_unreadable", "Cannot read the complete server folder."
        ) from error

    if not directory.is_dir() or _is_link(directory):
        raise ConflictError("backup_source_unreadable", "The server folder is unavailable.")
    for root, dirs, names in os.walk(directory, onerror=unreadable, followlinks=False):
        here = Path(root)
        top = here == directory
        dirs[:] = sorted(
            name
            for name in dirs
            if not _is_link(here / name) and not (top and name.casefold() in EXCLUDED_TOP)
        )
        for name in sorted(names):
            path = here / name
            if name.casefold() in EXCLUDED_ANYWHERE or (top and name.casefold() in EXCLUDED_TOP):
                continue
            if _is_link(path) or name.endswith(PARTIAL_SUFFIX):
                continue
            try:
                details = path.stat()
            except FileNotFoundError as exc:
                raise ConflictError("server_files_changed", "A server file disappeared.") from exc
            except OSError as exc:
                unreadable(exc)
            if not stat.S_ISREG(details.st_mode):
                raise ConflictError("backup_source_unreadable", "Unexpected server file type.")
            files.append(
                SourceFile(
                    path, path.relative_to(directory).as_posix(), details.st_size, details.st_mtime
                )
            )
    if not files:
        raise ConflictError("backup_source_empty", "The server has no files to back up.")
    return sorted(files, key=lambda file: file.name)


def check_free_space(target_dir: Path, needed: int) -> None:
    free = shutil.disk_usage(target_dir).free
    if free < needed + FREE_SPACE_MARGIN:
        raise RuleViolationError(
            "insufficient_disk_space",
            "Not enough free disk space for this backup.",
        )


def write_archive(
    files: list[SourceFile],
    target: Path,
    manifest: dict[str, Any],
    *,
    cancel: threading.Event,
    progress: Callable[[int], None],
) -> ArchiveResult:
    """Write ``target`` (via ``target.partial``), reporting the bytes read so far."""
    partial = target.with_name(target.name + PARTIAL_SUFFIX)
    target.parent.mkdir(parents=True, exist_ok=True)
    done = 0
    try:
        with zipfile.ZipFile(partial, "w", allowZip64=True) as archive:
            archive.writestr(
                MANIFEST,
                json.dumps({"format": FORMAT, **manifest}, indent=2, ensure_ascii=False),
                compress_type=zipfile.ZIP_DEFLATED,
            )
            for file in files:
                done += _add(archive, file, cancel, progress, offset=done)
                progress(done)
        rename_with_retry(partial, target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return ArchiveResult(target.stat().st_size, len(files), file_sha256(target))


def _add(
    archive: zipfile.ZipFile,
    file: SourceFile,
    cancel: threading.Event,
    progress: Callable[[int], None],
    *,
    offset: int,
) -> int:
    """Copy one file into the archive; ``progress`` gets ``offset`` + bytes read."""
    info = zipfile.ZipInfo(file.name, date_time=_date_time(file.mtime))
    stored = Path(file.name).suffix.casefold() in STORED_SUFFIXES
    info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    read = 0
    try:
        with file.path.open("rb") as source, archive.open(info, "w", force_zip64=True) as sink:
            if file.name.casefold() == "server.properties":
                # These credentials belong to the source PC. MineControl rewrites them at launch.
                for line in source:
                    if cancel.is_set():
                        raise BackupCancelledError
                    if not _OWN_SECRETS.match(line):
                        sink.write(line)
                    read += len(line)
            while chunk := source.read(CHUNK):
                if cancel.is_set():
                    raise BackupCancelledError
                sink.write(chunk)
                read += len(chunk)
                progress(offset + read)
    except FileNotFoundError as exc:
        raise ConflictError(
            "server_files_changed", f"{file.name} disappeared during the backup."
        ) from exc
    except PermissionError as exc:
        raise ConflictError(
            "server_files_in_use",
            f"{file.name} is in use by another program: close it and retry.",
        ) from exc
    except OSError as exc:  # disk full, device error
        raise ConflictError("backup_write_failed", f"Could not write the backup: {exc}") from exc
    if read != file.size:
        raise ConflictError("server_files_changed", f"{file.name} changed during the backup.")
    return read


def _date_time(mtime: float) -> tuple[int, int, int, int, int, int]:
    moment = datetime.fromtimestamp(mtime)
    stamp = (moment.year, moment.month, moment.day, moment.hour, moment.minute, moment.second)
    return max(stamp, _ZIP_EPOCH)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()
