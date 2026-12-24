"""Changing a server's folder: edit text files, upload, create folders, rename, delete (ADR 0019).

Paths are checked by ``file_browser.locate`` (no ``..``, no link followed,
nothing outside the folder). On top of that:

- ``server.jar``, ``eula.txt`` and ``server.properties`` (at the top of the
  folder) are never changed here: they have their own screens, and the EULA is
  only ever accepted by the user in MineControl;
- while the server is not stopped, its worlds are read only: Minecraft keeps
  writing them;
- a text file is only saved over the version the user read (``file_changed``
  otherwise), with its encoding and line endings kept;
- a deletion is confirmed by repeating the entry's name;
- nothing changes while the server is installed or backed up: every change
  takes the backups' lock. An upload is written in ``cache/uploads`` first,
  without the lock, and only moved into place, under the lock, once complete.
"""

import os
import shutil
import stat
import uuid
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path

from minecontrol.core.paths import DataLayout, UnsafePathError, validate_component
from minecontrol.core.system import WINDOWS
from minecontrol.db.models import EventLevel, InstallState, Server
from minecontrol.services.backups import BackupManager
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.file_browser import (
    MAX_TEXT_BYTES,
    DirectoryListing,
    TextEncoding,
    TextFile,
    list_directory,
    locate,
    read_text,
    split_path,
)
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties
from minecontrol.services.servers import ServerService

PROTECTED_FILES = frozenset(
    {
        "server.jar",
        "eula.txt",
        PROPERTIES_FILE,
        "minecraft-server.jar",  # Fabric (ADR 0024)
        "fabric-server-launcher.properties",
    }
)
MAX_UPLOAD_BYTES = 4 * 1024**3
FREE_SPACE_MARGIN = 100 * 1024 * 1024
UPLOADS_DIR = "uploads"  # in the cache folder, on the same drive as the servers
_TEMPORARY_PREFIX = ".minecontrol-"


@dataclass(frozen=True, slots=True)
class Upload:
    """An upload being received: written to ``temporary``, then moved to ``target``."""

    server_id: str
    folder: str
    name: str
    overwrite: bool
    temporary: Path


def _child(folder: str, name: str) -> str:
    return f"{folder}/{name}" if folder else name


def _in_use(relative: str) -> ConflictError:
    return ConflictError(
        "server_files_in_use", f"{relative} is in use by another program (or the server): retry."
    )


def _exists(relative: str) -> ConflictError:
    return ConflictError("file_exists", f"{relative} already exists.")


def _check_name(name: str) -> str:
    try:
        return validate_component(name)
    except UnsafePathError as exc:
        raise RuleViolationError("invalid_path", str(exc)) from exc


# Folders of a world that can change while the server runs.
LIVE_WORLD_FOLDERS = frozenset({"datapacks", "datapacks-disabled"})


def world_folders(server_dir: Path) -> set[str]:
    """Top-level folders holding worlds (case ignored): level-name and its dimensions,
    and any folder with a level.dat."""
    level = read_properties(server_dir / PROPERTIES_FILE).get("level-name", "") or "world"
    names = {level, f"{level}_nether", f"{level}_the_end"}
    try:
        with os.scandir(server_dir) as items:
            names |= {
                item.name
                for item in items
                if item.is_dir(follow_symlinks=False) and (Path(item.path) / "level.dat").is_file()
            }
    except OSError:
        pass  # the folder is checked again by whoever uses it
    return {name.casefold() for name in names}


def _remove_tree(path: Path) -> None:
    """Delete a folder without ever entering a link or junction: the link itself is removed."""
    with os.scandir(path) as items:
        children = list(items)
    for child in children:
        entry = Path(child.path)
        if child.is_junction() or (WINDOWS and child.is_symlink() and child.is_dir()):
            entry.rmdir()  # the link only, not what it points to
        elif child.is_symlink():
            entry.unlink()
        elif child.is_dir(follow_symlinks=False):
            _remove_tree(Path(child.path))
        else:
            _unlink(Path(child.path))
    path.rmdir()


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except PermissionError:
        # A read-only file (some plugins ship them): clear the flag, then retry.
        path.chmod(stat.S_IWRITE)
        path.unlink()


def _encode(content: str, encoding: TextEncoding, crlf: bool, relative: str) -> bytes:
    if "\x00" in content:
        raise RuleViolationError("file_not_text", f"{relative}: a text file has no NUL character.")
    text = content.replace("\r\n", "\n")
    if crlf:
        text = text.replace("\n", "\r\n")
    try:
        data = text.encode("latin-1" if encoding is TextEncoding.LATIN1 else "utf-8")
    except UnicodeEncodeError as exc:
        raise RuleViolationError(
            "file_not_encodable",
            f"{relative} is saved in Latin-1: "
            f"{exc.object[exc.start : exc.end]!r} cannot be written.",
        ) from exc
    if encoding is TextEncoding.UTF8_BOM:
        data = b"\xef\xbb\xbf" + data
    if len(data) > MAX_TEXT_BYTES:
        raise RuleViolationError(
            "file_too_large", f"{relative}: at most {MAX_TEXT_BYTES // 1024} KiB of text."
        )
    return data


def _write_atomically(path: Path, data: bytes, relative: str) -> None:
    temporary = path.with_name(f"{_TEMPORARY_PREFIX}{uuid.uuid4().hex}.partial")
    try:
        with temporary.open("xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        rename_with_retry(temporary, path, replace=True)
    except PermissionError as exc:
        raise _in_use(relative) from exc
    finally:
        temporary.unlink(missing_ok=True)


class FileManager:
    def __init__(
        self,
        servers: ServerService,
        layout: DataLayout,
        lifecycle: Lifecycle,
        installer: ServerInstaller,
        backups: BackupManager | None = None,
    ) -> None:
        self.servers = servers
        self.layout = layout
        self.lifecycle = lifecycle
        self.installer = installer
        self.backups = backups

    # ------------------------------------------------------------------ text

    def write_text(
        self, server_id: str, relative: str, content: str, base_version: str | None
    ) -> TextFile:
        """Save a text file; ``base_version`` None creates it (it must not exist yet)."""
        with self.guard(server_id, relative) as (server, server_dir):
            path = locate(server_dir, relative)
            if base_version is None:
                if path.exists():
                    raise _exists(relative)
                if not path.parent.is_dir():
                    raise NotFoundError("file_not_found", "The folder does not exist.")
                encoding, crlf = TextEncoding.UTF8, False
            else:
                current = read_text(server_dir, relative)
                if current.version != base_version:
                    raise ConflictError(
                        "file_changed",
                        f"{relative} changed since it was opened: reload it before saving.",
                    )
                encoding, crlf = current.encoding, current.crlf
            _write_atomically(path, _encode(content, encoding, crlf, relative), relative)
            self._record(server, "files.written", f"Fichier « {relative} » enregistré")
        return read_text(server_dir, relative)

    # ------------------------------------------------------------------ folders and entries

    def create_folder(self, server_id: str, relative: str) -> DirectoryListing:
        with self.guard(server_id, relative) as (server, server_dir):
            path = locate(server_dir, relative)
            if not path.parent.is_dir():
                raise NotFoundError("file_not_found", "The parent folder does not exist.")
            try:
                path.mkdir()
            except FileExistsError as exc:
                raise _exists(relative) from exc
            self._record(server, "files.folder_created", f"Dossier « {relative} » créé")
        return list_directory(server_dir, _parent(relative))

    def rename(self, server_id: str, relative: str, new_name: str) -> DirectoryListing:
        """Rename an entry in its folder (a change of case alone works too)."""
        _check_name(new_name)
        target_relative = _child(_parent(relative), new_name)
        with self.guard(server_id, relative, also=target_relative) as (server, server_dir):
            source = self._existing(server_dir, relative)
            target = locate(server_dir, target_relative)
            if target.exists() and new_name.casefold() != source.name.casefold():
                raise _exists(target_relative)
            try:
                rename_with_retry(source, target)
            except PermissionError as exc:
                raise _in_use(relative) from exc
            self._record(server, "files.renamed", f"« {relative} » renommé en « {new_name} »")
        return list_directory(server_dir, _parent(relative))

    def delete(self, server_id: str, relative: str, *, confirm: str) -> DirectoryListing:
        """Destructive: the caller repeats the entry's name. A folder goes with its content."""
        with self.guard(server_id, relative) as (server, server_dir):
            path = self._existing(server_dir, relative)
            if confirm != path.name:
                raise RuleViolationError(
                    "confirmation_mismatch", "Repeat the name of the file or folder to delete it."
                )
            try:
                if path.is_dir():
                    _remove_tree(path)
                else:
                    _unlink(path)
            except PermissionError as exc:
                raise _in_use(relative) from exc
            except FileNotFoundError:
                pass  # gone meanwhile: the result is the same
            self._record(server, "files.deleted", f"« {relative} » supprimé")
        return list_directory(server_dir, _parent(relative))

    # ------------------------------------------------------------------ upload

    def begin_upload(
        self, server_id: str, folder: str, name: str, *, overwrite: bool, size: int | None
    ) -> Upload:
        """Check everything that can be checked before receiving the bytes."""
        _check_name(name)
        relative = _child(folder, name)
        if size is not None and size > MAX_UPLOAD_BYTES:
            raise too_large()
        with self.guard(server_id, relative) as (_server, server_dir):
            self._check_target(server_dir, folder, relative, overwrite=overwrite)
        uploads = self.layout.cache_dir / UPLOADS_DIR
        uploads.mkdir(parents=True, exist_ok=True)
        if size is not None and shutil.disk_usage(uploads).free < size + FREE_SPACE_MARGIN:
            raise RuleViolationError("insufficient_disk_space", "Not enough free disk space.")
        temporary = uploads / f"{uuid.uuid4().hex}.partial"
        temporary.touch(exist_ok=False)
        return Upload(server_id, folder, name, overwrite, temporary)

    def finish_upload(self, upload: Upload) -> DirectoryListing:
        """Move the received file into place; checked again, since time has passed."""
        relative = _child(upload.folder, upload.name)
        try:
            with self.guard(upload.server_id, relative) as (server, server_dir):
                target = self._check_target(
                    server_dir, upload.folder, relative, overwrite=upload.overwrite
                )
                try:
                    rename_with_retry(upload.temporary, target, replace=upload.overwrite)
                except PermissionError as exc:
                    raise _in_use(relative) from exc
                except FileExistsError as exc:
                    raise _exists(relative) from exc
                self._record(server, "files.uploaded", f"Fichier « {relative} » envoyé")
        finally:
            upload.temporary.unlink(missing_ok=True)
        return list_directory(server_dir, upload.folder)

    @staticmethod
    def cleanup(layout: DataLayout) -> None:
        """At startup: remove uploads cut short."""
        shutil.rmtree(layout.cache_dir / UPLOADS_DIR, ignore_errors=True)

    # ------------------------------------------------------------------ checks

    @contextmanager
    def guard(
        self, server_id: str, relative: str, *, also: str | None = None
    ) -> Iterator[tuple[Server, Path]]:
        """Every check before a change (installed, not installing, protected files,
        worlds of a running server), then the backups' lock for the block."""
        server = self.servers.get(server_id)
        parts = split_path(relative)
        if not parts:
            raise RuleViolationError("invalid_path", "The server folder itself cannot be changed.")
        if self.installer.is_installing(server_id):
            raise ConflictError("install_running", "Wait for the installation to finish.")
        server_dir = self.layout.server_dir(server_id)
        if server.install_state is not InstallState.INSTALLED or not server_dir.is_dir():
            raise RuleViolationError("server_not_installed", "Install the server first.")
        with self._no_backup(server_id):
            for path in (relative, also):
                if path is not None:
                    self._check_protected(server_id, server_dir, split_path(path))
            yield server, server_dir

    def _check_protected(self, server_id: str, server_dir: Path, parts: list[str]) -> None:
        top = parts[0].casefold()
        if len(parts) == 1 and top in PROTECTED_FILES:
            raise RuleViolationError(
                "protected_file",
                f"{parts[0]} is managed by MineControl: it cannot be changed here.",
            )
        # Minecraft reads a world's datapacks only when it starts or reloads (ADR 0034).
        datapacks = len(parts) >= 3 and parts[1].casefold() in LIVE_WORLD_FOLDERS
        if (
            not datapacks
            and self.lifecycle.status(server_id).status is not ServerStatus.STOPPED
            and top in world_folders(server_dir)
        ):
            raise ConflictError(
                "world_in_use", "The server is running and writes its worlds: stop it first."
            )

    def _check_target(
        self, server_dir: Path, folder: str, relative: str, *, overwrite: bool
    ) -> Path:
        directory = locate(server_dir, folder)
        if not directory.is_dir():
            raise NotFoundError(
                "file_not_found", f"{folder or 'The server folder'} does not exist."
            )
        target = locate(server_dir, relative)
        if target.exists():
            if target.is_dir():
                raise RuleViolationError("not_a_file", f"{relative} is a folder.")
            if not overwrite:
                raise _exists(relative)
        return target

    @staticmethod
    def _existing(server_dir: Path, relative: str) -> Path:
        path = locate(server_dir, relative)  # refuses links
        if not path.exists():
            raise NotFoundError("file_not_found", f"{relative} does not exist.")
        return path

    def _no_backup(self, server_id: str) -> AbstractContextManager[None]:
        return nullcontext() if self.backups is None else self.backups.exclusive(server_id)

    def _record(self, server: Server, kind: str, message: str) -> None:
        self.servers.events.record(EventLevel.INFO, kind, f"{server.name} : {message}", server)
        self.servers.session.commit()


def _parent(relative: str) -> str:
    return relative.rpartition("/")[0]


def too_large() -> RuleViolationError:
    return RuleViolationError(
        "file_too_large", f"A file sent has at most {MAX_UPLOAD_BYTES // 1024**3} GiB."
    )
