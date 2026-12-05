"""Putting a backup back in place of a server's folder (ADR 0018).

The archive is checked first (its sha256, then every name in it), then
extracted next to the server folder. Only then is the folder swapped, by
renames: the current folder goes aside, the extracted one takes its place,
and what backups leave out (``server.jar``, ``logs/``, the caches) is moved
back into it. If any step fails, the old folder is put back as it was.
"""

import re
import shutil
import threading
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path

from minecontrol.core.paths import UnsafePathError, resolve_within, validate_component
from minecontrol.services.backup_archive import (
    CHUNK,
    EXCLUDED_TOP,
    MANIFEST,
    BackupCancelledError,
    check_free_space,
    file_sha256,
)
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError

STAGING_PREFIX = ".restore-"
TRASH_PREFIX = ".trash-"  # removed at startup by ServerManagement.cleanup
KEPT = tuple(sorted(EXCLUDED_TOP - {MANIFEST}))  # never in a backup: kept from the server


def _corrupted(detail: str) -> ConflictError:
    return ConflictError("backup_corrupted", f"This backup cannot be restored: {detail}")


def check_archive(archive: Path, sha256: str) -> list[zipfile.ZipInfo]:
    """The entries to extract, once the archive is known to be intact and safe."""
    if not archive.is_file():
        raise ConflictError("backup_file_missing", "The archive of this backup is missing.")
    if file_sha256(archive) != sha256:
        raise _corrupted("its file changed since it was made.")
    try:
        with zipfile.ZipFile(archive) as content:
            entries = content.infolist()
    except zipfile.BadZipFile as exc:
        raise _corrupted("it is not a valid zip archive.") from exc
    kept: list[zipfile.ZipInfo] = []
    for entry in entries:
        name = entry.filename.rstrip("/")
        if not name or name == MANIFEST or entry.is_dir():
            continue
        if name.split("/", 1)[0].casefold() in EXCLUDED_TOP:
            continue  # never put back: the server keeps its own
        try:
            if name[:1] in {"/", "\\"}:
                raise UnsafePathError(f"absolute path: {name!r}")
            for part in re.split(r"[\\/]", name):
                validate_component(part)  # no "..", drive, stream or device name
        except UnsafePathError as exc:
            raise _corrupted(f"unsafe file name {name!r}.") from exc
        kept.append(entry)
    return kept


def extract(
    archive: Path,
    entries: list[zipfile.ZipInfo],
    staging: Path,
    *,
    cancel: threading.Event,
    progress: Callable[[int], None],
) -> None:
    check_free_space(staging.parent, sum(entry.file_size for entry in entries))
    staging.mkdir()
    done = 0
    try:
        with zipfile.ZipFile(archive) as content:
            for entry in entries:
                target = resolve_within(staging, entry.filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                with content.open(entry) as source, target.open("wb") as sink:
                    while chunk := source.read(CHUNK):
                        if cancel.is_set():
                            raise BackupCancelledError
                        sink.write(chunk)
                        done += len(chunk)
                        progress(done)
    except zipfile.BadZipFile as exc:  # e.g. a CRC error while reading
        raise _corrupted("its content is damaged.") from exc
    except OSError as exc:
        raise ConflictError("restore_write_failed", f"Could not write the files: {exc}") from exc


def swap(server_dir: Path, staging: Path) -> None:
    """Put ``staging`` in place of ``server_dir``, keeping what backups leave out."""
    trash = server_dir.parent / f"{TRASH_PREFIX}{uuid.uuid4().hex}"
    try:
        rename_with_retry(server_dir, trash)
    except PermissionError as exc:
        raise ConflictError(
            "server_files_in_use",
            "Some server files are in use by another program: close it and retry.",
        ) from exc
    moved: list[str] = []
    try:
        rename_with_retry(staging, server_dir)
        for name in KEPT:
            for item in trash.iterdir():
                if item.name.casefold() == name:
                    rename_with_retry(item, server_dir / item.name)
                    moved.append(item.name)
    except OSError as exc:
        # Undo: what was moved goes back, then the old folder takes its place.
        for name in moved:
            rename_with_retry(server_dir / name, trash / name)
        if server_dir.exists():
            rename_with_retry(server_dir, staging)
        rename_with_retry(trash, server_dir)
        raise ConflictError(
            "server_files_in_use", "The folder could not be replaced: nothing was changed."
        ) from exc
    shutil.rmtree(trash, ignore_errors=True)


def cleanup(servers_dir: Path) -> None:
    """At startup: extractions cut short by a stop of MineControl are removed."""
    if servers_dir.is_dir():
        for child in servers_dir.iterdir():
            if child.name.startswith(STAGING_PREFIX):
                shutil.rmtree(child, ignore_errors=True)
