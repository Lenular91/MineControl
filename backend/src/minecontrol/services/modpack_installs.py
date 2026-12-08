"""Servers made from a Modrinth modpack (ADR 0025).

- A ``.mrpack`` sent by the user, or downloaded from Modrinth's catalogue
  (``services/modpack_catalog.py``, checked against Modrinth's sha512), is
  kept in ``cache/uploads`` and read there (``services/modpacks.py``); the
  interface shows what it holds before anything is created. Where it came
  from is noted next to it (``<id>.json``). Uploads are removed at the next
  start of MineControl.
- Creating the server moves the pack to ``modpacks/<server id>.mrpack`` and
  records it in ``server_modpacks``: the server is a Fabric, NeoForge or
  Forge server of the pack's Minecraft version, with the pack's exact loader
  version (not the one MineControl would pick), which must be published.
- The installer (``server_installs.py``) puts the server's jar in place, then
  the pack's files: each download is checked against the pack's sha512, then
  ``overrides/`` and ``server-overrides/`` are written. The pack's
  ``server.properties`` is merged into the server's own, without the keys
  MineControl manages or that open the server to the network; MineControl's
  managed keys are then written again by the installer.
- What was written, with its digests, is kept in ``contents``: an update
  (later) tells the pack's files from the user's changes with it.
"""

import hashlib
import json
import re
import shutil
import threading
import uuid
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import httpx2
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout, resolve_within
from minecontrol.db.models import ModpackOrigin, Server, ServerModpack
from minecontrol.services.downloads import (
    DownloadCancelledError,
    DownloadProgress,
    ExpectedFile,
    download_verified,
    rename_with_retry,
)
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    UnavailableError,
)
from minecontrol.services.forge_install import FORGE, maven_version
from minecontrol.services.loader_install import LoaderInstaller, installer_file
from minecontrol.services.modpack_catalog import FILE_HOSTS, ModpackVersion
from minecontrol.services.modpacks import (
    DOWNLOAD_HOSTS,
    MAX_ARCHIVE_BYTES,
    Modpack,
    PackFile,
    read_modpack,
)
from minecontrol.services.neoforge_install import NEOFORGE
from minecontrol.services.server_creation import ServerCreation
from minecontrol.services.server_files import ServerJarResolver
from minecontrol.services.server_properties import PROPERTIES_FILE, is_managed, read_entries
from minecontrol.services.server_properties import update_properties as merge_properties
from minecontrol.services.servers import NewServer

UPLOADS_DIR = "uploads"  # in the cache folder, emptied at each start (FileManager.cleanup)
FREE_SPACE_MARGIN = 100 * 1024 * 1024
COPY_CHUNK = 1024 * 1024
MAX_FILE_NAME = 255
# Keys of the pack's server.properties never taken: they open the server to
# the network or belong to MineControl (managed keys, management protocol).
NETWORK_KEYS = frozenset(
    {
        "server-ip",
        "enable-rcon",
        "rcon.port",
        "rcon.password",
        "broadcast-rcon-to-ops",
        "enable-query",
        "query.port",
        "enable-jmx-monitoring",
    }
)
_UPLOAD_ID = re.compile(r"[0-9a-f]{32}")
_UNSAFE_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def kept_pack(layout: DataLayout, server_id: str) -> Path:
    """Where the pack a server was made from is kept."""
    return resolve_within(layout.modpacks_dir, f"{server_id}.mrpack")


def pack_file_name(name: str) -> str:
    """The name offered to the players for a pack's file."""
    cleaned = _UNSAFE_NAME.sub("", name).strip(" .") or "modpack"
    return f"{cleaned[: MAX_FILE_NAME - len('.mrpack')]}.mrpack"


# ------------------------------------------------------------------ uploads


@dataclass(frozen=True, slots=True)
class PendingUpload:
    upload_id: str
    temporary: Path


@dataclass(frozen=True, slots=True)
class UploadSource:
    """Where a received pack came from."""

    origin: ModpackOrigin
    file_name: str  # offered to the players
    project_id: str | None = None  # Modrinth's
    version_id: str | None = None


class ModpackUploads:
    """``.mrpack`` files sent by the user, waiting for a server to be made of them."""

    def __init__(self, layout: DataLayout) -> None:
        self.directory = layout.cache_dir / UPLOADS_DIR

    def begin(self, size: int | None) -> PendingUpload:
        if size is not None and size > MAX_ARCHIVE_BYTES:
            raise RuleViolationError("modpack_too_large", "The modpack is larger than 1 GiB.")
        self.directory.mkdir(parents=True, exist_ok=True)
        if size is not None and shutil.disk_usage(self.directory).free < size + FREE_SPACE_MARGIN:
            raise RuleViolationError("insufficient_disk_space", "Not enough free disk space.")
        upload_id = uuid.uuid4().hex
        temporary = self.directory / f"{upload_id}.partial"
        temporary.touch(exist_ok=False)
        return PendingUpload(upload_id, temporary)

    def finish(self, upload: PendingUpload, source: UploadSource) -> Modpack:
        """Read the received pack; a pack that is not usable is removed at once."""
        try:
            pack = read_modpack(upload.temporary)
            name = source.file_name.removesuffix(".mrpack") or f"{pack.name} {pack.version}"
            note = {
                "origin": source.origin.value,
                "file_name": pack_file_name(name),
                "project_id": source.project_id,
                "version_id": source.version_id,
            }
            self._note(upload.upload_id).write_text(json.dumps(note), encoding="utf-8")
            rename_with_retry(upload.temporary, self.path(upload.upload_id))
        except BaseException:
            self._note(upload.upload_id).unlink(missing_ok=True)
            raise
        finally:
            upload.temporary.unlink(missing_ok=True)
        return pack

    def download(
        self,
        client: httpx2.Client,
        version: ModpackVersion,
        cancel: threading.Event | None = None,
    ) -> tuple[str, Modpack]:
        """A catalogue version, downloaded and checked against Modrinth's sha512."""
        file = version.file
        if file is None:
            raise RuleViolationError(
                "modpack_not_installable",
                "This version has no modpack file MineControl can verify.",
            )
        upload = self.begin(file.size)
        try:
            expected = ExpectedFile(file.url, file.size, "sha512", file.sha512)
            download_verified(client, expected, upload.temporary, FILE_HOSTS, cancel=cancel)
        except BaseException:
            upload.temporary.unlink(missing_ok=True)
            raise
        source = UploadSource(
            ModpackOrigin.MODRINTH, file.name, version.project_id, version.version_id
        )
        return upload.upload_id, self.finish(upload, source)

    def source(self, upload_id: str) -> UploadSource:
        """Where a received pack came from (a file, unnamed, if the note is unreadable)."""
        try:
            note = json.loads(self._note(upload_id).read_text(encoding="utf-8"))
            return UploadSource(
                origin=ModpackOrigin(note["origin"]),
                file_name=str(note["file_name"]),
                project_id=note.get("project_id"),
                version_id=note.get("version_id"),
            )
        except (OSError, ValueError, KeyError, TypeError):
            return UploadSource(ModpackOrigin.FILE, "")

    def _note(self, upload_id: str) -> Path:
        return self.path(upload_id).with_suffix(".json")

    def path(self, upload_id: str) -> Path:
        if not _UPLOAD_ID.fullmatch(upload_id):
            raise NotFoundError("modpack_upload_not_found", "This modpack was not received.")
        return self.directory / f"{upload_id}.mrpack"

    def existing(self, upload_id: str) -> Path:
        path = self.path(upload_id)
        if not path.is_file():
            raise NotFoundError(
                "modpack_upload_not_found", "This modpack was not received, or was forgotten."
            )
        return path

    def discard(self, upload_id: str) -> None:
        self.path(upload_id).unlink(missing_ok=True)
        self._note(upload_id).unlink(missing_ok=True)


# ------------------------------------------------------------------ creation


def _published(client: httpx2.Client, loader: LoaderInstaller, version: str) -> None:
    try:
        installer_file(client, loader, version)
    except UnavailableError as exc:
        if exc.code != f"{loader.code}_installer_not_found":
            raise
        raise NotFoundError(f"{loader.code}_build_not_found", exc.message) from None


def check_pack_loader(resolver: ServerJarResolver, client: httpx2.Client, pack: Modpack) -> None:
    """The pack's game version and exact loader must be published: Fabric's
    loader by Fabric's API, NeoForge's and Forge's builds by their installer."""
    jar = resolver.resolve(pack.software, pack.minecraft, loader=pack.loader_version)
    if jar.neoforge is not None:
        _published(client, NEOFORGE, jar.neoforge)
    elif jar.forge is not None:
        _published(client, FORGE, maven_version(pack.minecraft, jar.forge))


class ModpackServers:
    """Create a server from a received pack."""

    def __init__(
        self,
        session: Session,
        layout: DataLayout,
        creation: ServerCreation,
        uploads: ModpackUploads,
    ) -> None:
        self.session = session
        self.layout = layout
        self.creation = creation
        self.uploads = uploads

    def create(self, upload_id: str, new: NewServer) -> Server:
        """``new``'s software and version are the pack's; the caller then starts
        the installation, which puts the pack's files on the server."""
        source = self.uploads.existing(upload_id)
        origin = self.uploads.source(upload_id)
        pack = read_modpack(source)
        server = self.creation.create(
            replace(new, software=pack.software, minecraft_version=pack.minecraft),
            loader=pack.loader_version,
        )
        target = kept_pack(self.layout, server.id)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            rename_with_retry(source, target, replace=True)
            self.session.add(
                ServerModpack(
                    server_id=server.id,
                    origin=origin.origin,
                    project_id=origin.project_id,
                    version_id=origin.version_id,
                    name=pack.name,
                    version=pack.version,
                    minecraft_version=pack.minecraft,
                    loader_version=pack.loader_version,
                    file_name=origin.file_name or pack_file_name(f"{pack.name} {pack.version}"),
                )
            )
            self.session.commit()
            self.uploads.discard(upload_id)  # its note
        except Exception:
            self.session.rollback()
            self.session.delete(server)
            self.session.commit()
            target.unlink(missing_ok=True)
            raise
        return server


# ------------------------------------------------------------------ installation


@dataclass(frozen=True, slots=True)
class PackProgress:
    """Progress of a pack's installation: bytes downloaded, then files written."""

    downloading: Callable[[int, int], None]
    extracting: Callable[[int, int], None]


def download_pack_file(
    client: httpx2.Client,
    file: PackFile,
    part: Path,
    progress: DownloadProgress,
    cancel: threading.Event | None,
) -> None:
    """The first mirror that serves the right bytes wins."""
    failure: UnavailableError | None = None
    for url in file.urls:
        expected = ExpectedFile(url, file.size, "sha512", file.sha512)
        try:
            download_verified(
                client, expected, part, DOWNLOAD_HOSTS, progress=progress, cancel=cancel
            )
        except UnavailableError as exc:
            failure = exc
            continue
        return
    if failure is None:  # never: a pack file always has an address
        raise UnavailableError("source_unreachable", f"{file.path}: no address.")
    raise UnavailableError(failure.code, f"{file.path}: {failure.message}")


def writable_target(directory: Path, relative: str) -> Path:
    target = resolve_within(directory, relative)
    if target.is_dir():
        raise ConflictError(
            "modpack_target_is_folder", f"The modpack writes {relative!r}, which is a folder."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def put_file(part: Path, target: Path) -> None:
    try:
        rename_with_retry(part, target, replace=True)
    except PermissionError as exc:
        raise ConflictError(
            "server_files_in_use", "The server files are in use: stop the server first."
        ) from exc


def extract_entry(archive: zipfile.ZipFile, entry: str, part: Path) -> str:
    """Copy one entry to ``part``, bounded by its declared size; its sha512."""
    info = archive.getinfo(entry)
    digest = hashlib.sha512()
    written = 0
    with archive.open(info) as source, part.open("wb") as file:
        while chunk := source.read(COPY_CHUNK):
            written += len(chunk)
            if written > info.file_size:
                raise RuleViolationError(
                    "modpack_invalid", f"The modpack entry {entry!r} is damaged."
                )
            digest.update(chunk)
            file.write(chunk)
    return digest.hexdigest()


def _merge_properties(directory: Path, part: Path) -> None:
    """The pack's settings, without MineControl's keys nor network ones."""
    values = {
        key: value
        for key, value in read_entries(part)
        if not is_managed(key) and key not in NETWORK_KEYS
    }
    merge_properties(directory, values)


def install_modpack(
    client: httpx2.Client,
    pack: Modpack,
    archive_path: Path,
    directory: Path,
    *,
    progress: PackProgress | None = None,
    cancel: threading.Event | None = None,
    disk_free: Callable[[Path], int] | None = None,
) -> dict[str, object]:
    """Put the pack's files in ``directory``; return what was written (``contents``)."""
    stop = cancel or threading.Event()
    with zipfile.ZipFile(archive_path) as archive:
        override_bytes = sum(archive.getinfo(entry).file_size for entry in pack.overrides.values())
        needed = pack.download_bytes + override_bytes + FREE_SPACE_MARGIN
        free = (disk_free or (lambda path: shutil.disk_usage(path).free))(directory)
        if free < needed:
            raise RuleViolationError(
                "not_enough_space", "Not enough free disk space to install this modpack."
            )

        files: dict[str, dict[str, object]] = {}
        total = pack.download_bytes
        done = 0
        for file in pack.files:
            if stop.is_set():
                raise DownloadCancelledError
            target = writable_target(directory, file.path)
            part = directory / f".{uuid.uuid4().hex}.part"  # cleaned by recover() if cut

            def report(received: int, _size: int, before: int = done) -> None:
                if progress is not None:
                    progress.downloading(before + received, total)

            try:
                download_pack_file(client, file, part, report, stop)
                put_file(part, target)
            finally:
                part.unlink(missing_ok=True)
            done += file.size
            files[file.path.casefold()] = {
                "path": file.path,
                "sha512": file.sha512,
                "size": file.size,
            }

        overrides: list[dict[str, object]] = []
        for count, (relative, entry) in enumerate(sorted(pack.overrides.items()), start=1):
            if stop.is_set():
                raise DownloadCancelledError
            part = directory / f".{uuid.uuid4().hex}.part"
            try:
                digest = extract_entry(archive, entry, part)
                if relative.casefold() == PROPERTIES_FILE:
                    _merge_properties(directory, part)
                else:
                    put_file(part, writable_target(directory, relative))
            finally:
                part.unlink(missing_ok=True)
            files.pop(relative.casefold(), None)  # the pack's own file replaces a download
            overrides.append({"path": relative, "sha512": digest})
            if progress is not None:
                progress.extracting(count, len(pack.overrides))
    return {"files": list(files.values()), "overrides": overrides}
