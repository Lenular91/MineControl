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
ROLLBACK_PREFIX = ".rollback-"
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
    if not kept:
        raise _corrupted("it contains no server files.")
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


def _rollback(server: Path, previous: Path, staging: Path) -> None:
    """Idempotent even if the recovery itself was interrupted."""
    if previous.is_symlink() or previous.is_junction() or not previous.is_dir():
        raise OSError("Unusable restore journal")
    if server.is_symlink() or server.is_junction():
        raise OSError("Unexpected link during recovery")
    if server.exists():
        for item in server.iterdir():
            if item.name.casefold() in KEPT:
                rename_with_retry(item, previous / item.name)
        rename_with_retry(server, staging)
    rename_with_retry(previous, server)


def swap(server_dir: Path, staging: Path) -> None:
    """A directory rename is the durable journal. Only committed swaps enter trash."""
    previous = server_dir.with_name(f"{ROLLBACK_PREFIX}{server_dir.name}")
    trash = server_dir.with_name(f"{TRASH_PREFIX}{uuid.uuid4().hex}")
    try:
        rename_with_retry(server_dir, previous)
    except OSError as exc:
        raise ConflictError(
            "server_files_in_use",
            "Cannot move this server. Check open files and restart MineControl.",
        ) from exc
    try:
        rename_with_retry(staging, server_dir)
        for item in previous.iterdir():
            if item.name.casefold() in KEPT:
                rename_with_retry(item, server_dir / item.name)
        rename_with_retry(previous, trash)  # commit point
    except OSError as exc:
        _rollback(server_dir, previous, staging)
        raise ConflictError(
            "server_files_in_use", "The folder could not be replaced: nothing was changed."
        ) from exc
    shutil.rmtree(trash, ignore_errors=True)


def _preserve_legacy_swap(servers_dir: Path) -> None:
    """Pre-journal builds used a random trash name for the original world.

    When both old and staged folders remain, guessing their server or deleting
    them could lose the only usable copy. Preserve the pair for manual recovery.
    """
    pending = servers_dir / ".recovery-pending"
    if pending.is_symlink() or pending.is_junction():
        raise OSError("Unexpected recovery link")
    staged = list(servers_dir.glob(f"{STAGING_PREFIX}*"))
    trash = list(servers_dir.glob(f"{TRASH_PREFIX}*"))
    if not pending.exists() and not (staged and trash):
        return
    pending.mkdir(exist_ok=True)
    for folder in staged + trash:
        rename_with_retry(folder, pending / folder.name)
    rename_with_retry(pending, servers_dir / f".recovery-{uuid.uuid4().hex}")


def recovery_count(servers_dir: Path) -> int | None:
    """Count only MineControl's recovery folders. Never scan world contents."""
    try:
        return sum(
            1
            for child in servers_dir.iterdir()
            if re.fullmatch(r"\.recovery-(?:[0-9a-f]{32}|pending)", child.name)
            and not child.is_symlink()
            and not child.is_junction()
            and child.is_dir()
        )
    except OSError:
        return None


def cleanup(servers_dir: Path) -> None:
    """Recover old folders BEFORE discarding extractions. Fail closed on I/O errors."""
    if not servers_dir.is_dir():
        return
    _preserve_legacy_swap(servers_dir)
    for previous in servers_dir.glob(f"{ROLLBACK_PREFIX}*"):
        server_id = previous.name.removeprefix(ROLLBACK_PREFIX)
        if not re.fullmatch(r"[0-9a-f]{32}", server_id):
            raise OSError("Cannot identify server from restore journal")
        staging = servers_dir / f"{STAGING_PREFIX}{uuid.uuid4().hex}"
        _rollback(servers_dir / server_id, previous, staging)
    for child in servers_dir.glob(f"{STAGING_PREFIX}*"):
        shutil.rmtree(child, ignore_errors=True)
