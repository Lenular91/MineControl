"""MineControl's own Java runtimes, installed in ``runtimes/`` (ADR 0008).

The folder is the source of truth: each runtime is ``runtimes/<id>/`` holding
the Java home plus ``minecontrol-runtime.json``. An installation becomes
visible only once complete:

1. download the package to ``.downloads/`` (redirects checked hop by hop, size
   bounded by the size Adoptium announced, SHA-256 computed on the fly);
2. extract it to a ``.staging-*`` folder with zip-slip and zip-bomb checks;
3. check the extracted home (``bin/java``, ``release`` major version);
4. rename the home into place (atomic on the same volume).

Nothing downloaded is executed here.

On Linux, a runtime can also be the Java of the system's packages, used where it is
so that the system keeps it up to date (ADR 0066): its folder then holds the sheet
alone, which names a version and never a path.
"""

import json
import logging
import re
import shutil
import stat
import tarfile
import threading
import uuid
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Any

import httpx2

from minecontrol.core.paths import UnsafePathError, resolve_within, validate_component
from minecontrol.core.system import JAVA_FILE, SYSTEM_JAVA_DIR
from minecontrol.db.types import utc_now
from minecontrol.services.adoptium import ARCHITECTURES, JavaPackage, machine_architecture
from minecontrol.services.downloads import (
    CHUNK_SIZE,
    DownloadCancelledError,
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
from minecontrol.services.java_detection import read_java_home, system_java_homes

logger = logging.getLogger(__name__)

METADATA_FILE = "minecontrol-runtime.json"
# Adoptium packages are GitHub release assets, served from GitHub's CDN.
DOWNLOAD_HOSTS = frozenset(
    {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
)
MAX_EXTRACTED_BYTES = 1024 * 1024 * 1024  # a JRE is ~100-200 MB
MAX_ARCHIVE_ENTRIES = 20_000
DISK_MARGIN = 4  # free space needed: package size x DISK_MARGIN (zip + extracted)
_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")


class InstallPhase(StrEnum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    VERIFYING = "verifying"
    EXTRACTING = "extracting"
    BACKING_UP = "backing_up"  # a modpack update backs the server up first
    RUNNING_INSTALLER = "running_installer"  # NeoForge's installer sets the server up
    PREPARING_WORLD = "preparing_world"  # a first, short world pre-generation (ADR 0039)
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


ProgressCallback = Callable[[InstallPhase, int, int], None]  # phase, done, total bytes


InstallCancelledError = DownloadCancelledError


def _java(home: Path) -> Path:
    return home / "bin" / JAVA_FILE


@dataclass(frozen=True, slots=True)
class ManagedRuntime:
    id: str
    major: int
    version: str
    release_name: str
    architecture: str
    home: Path
    sha256: str  # empty for the Java of the system, checked by its own packages
    installed_at: datetime
    system: bool = False

    @property
    def java_exe(self) -> Path:
        return _java(self.home)


def runtime_id(package: JavaPackage) -> str:
    """``temurin-jdk-21.0.13.1_2-x64`` from release ``jdk-21.0.13.1+2``."""
    slug = re.sub(r"[^a-z0-9._-]+", "_", package.release_name.lower()).strip("._-")
    return f"temurin-{slug}-{package.architecture}"


def system_runtime_id(major: int) -> str:
    return f"system-java-{major}"


def only_root_writes(path: Path) -> bool:
    """Like everything a package installs: nobody else could have replaced it."""
    try:
        info = path.stat()
    except OSError:
        return False
    return info.st_uid == 0 and not info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)


class RuntimeStore:
    def __init__(self, directory: Path, system_directory: Path | None = SYSTEM_JAVA_DIR) -> None:
        self.directory = directory
        self.system_directory = system_directory

    # ------------------------------------------------------------------ read

    def list(self) -> list[ManagedRuntime]:
        try:
            children = sorted(self.directory.iterdir())
        except FileNotFoundError:
            return []
        runtimes = [
            runtime
            for child in children
            if not child.name.startswith(".") and (runtime := self._load(child)) is not None
        ]
        return sorted(runtimes, key=lambda runtime: (-runtime.major, runtime.id))

    def get(self, runtime_id: str) -> ManagedRuntime:
        runtime = self._load(self._path(runtime_id)) if _ID.fullmatch(runtime_id) else None
        if runtime is None:
            raise NotFoundError("runtime_not_found", "This Java runtime is not installed.")
        return runtime

    def _path(self, runtime_id: str) -> Path:
        return resolve_within(self.directory, runtime_id)

    def _load(self, home: Path) -> ManagedRuntime | None:
        try:
            metadata = json.loads((home / METADATA_FILE).read_text(encoding="utf-8"))
            if metadata.get("system") is True:
                return self._load_system(home.name, metadata)
            runtime = ManagedRuntime(
                id=home.name,
                major=int(metadata["major"]),
                version=str(metadata["version"]),
                release_name=str(metadata["release_name"]),
                architecture=str(metadata["architecture"]),
                home=home,
                sha256=str(metadata["sha256"]),
                installed_at=datetime.fromisoformat(metadata["installed_at"]),
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        if read_java_home(home) is None:
            return None  # damaged: java.exe or release file missing
        return runtime

    def _load_system(self, name: str, metadata: dict[str, Any]) -> ManagedRuntime | None:
        major = int(metadata["major"])
        home = self.system_homes().get(major)
        info = read_java_home(home) if home is not None else None
        if home is None or info is None or name != system_runtime_id(major):
            return None  # its package was removed
        return ManagedRuntime(
            id=name,
            major=major,
            version=info[0],  # read each time: the system updates it
            release_name=name,
            architecture=machine_architecture(),
            home=home,
            sha256="",
            installed_at=datetime.fromisoformat(metadata["installed_at"]),
            system=True,
        )

    def system_homes(self) -> dict[int, Path]:
        """The Java of the system's packages servers may use, by major version."""
        homes: dict[int, Path] = {}
        for home in system_java_homes(self.system_directory):
            info = read_java_home(home)
            if info is None or ARCHITECTURES.get((info[3] or "").lower()) != machine_architecture():
                continue
            if all(map(only_root_writes, (home.parent, home, home / "bin", _java(home)))):
                homes.setdefault(info[1], home)
        return homes

    # ------------------------------------------------------------------ write

    def use_system(self, major: int) -> ManagedRuntime:
        """Let servers run on the Java ``major`` of the system's packages, where it is."""
        if major not in self.system_homes():
            raise NotFoundError(
                "system_java_not_found", "The system's packages do not provide this Java."
            )
        name = system_runtime_id(major)
        target = self._path(name)
        if (existing := self._load(target)) is not None:
            return existing
        target.mkdir(parents=True, exist_ok=True)
        sheet = {"system": True, "major": major, "installed_at": utc_now().isoformat()}
        (target / METADATA_FILE).write_text(json.dumps(sheet, indent=2), encoding="utf-8")
        logger.info("Using the Java %s of the system", major)
        return self.get(name)

    def remove(self, runtime_id: str) -> None:
        """Move the runtime out of sight first, so a failure never leaves half of it."""
        runtime = self.get(runtime_id)
        trash = self.directory / f".trash-{uuid.uuid4().hex}"
        try:
            rename_with_retry(self._path(runtime.id), trash)  # never the home of a system Java
        except PermissionError as exc:
            raise ConflictError(
                "runtime_in_use", "This Java runtime is in use: stop the servers using it."
            ) from exc
        shutil.rmtree(trash, ignore_errors=True)

    def cleanup(self) -> None:
        """Remove leftovers of interrupted installs and removals (startup)."""
        try:
            children = list(self.directory.iterdir())
        except FileNotFoundError:
            return
        for child in children:
            if child.name.startswith((".staging-", ".trash-", ".downloads")):
                shutil.rmtree(child, ignore_errors=True)

    def install(
        self,
        package: JavaPackage,
        client: httpx2.Client,
        *,
        progress: ProgressCallback | None = None,
        cancel: threading.Event | None = None,
        disk_free: Callable[[Path], int] | None = None,
    ) -> ManagedRuntime:
        """Install ``package``; returns the existing runtime if already installed."""
        target_id = runtime_id(package)
        validate_component(target_id)
        target = self._path(target_id)
        if (existing := self._load(target)) is not None:
            return existing

        self.directory.mkdir(parents=True, exist_ok=True)
        free = (disk_free or (lambda path: shutil.disk_usage(path).free))(self.directory)
        if free < package.size * DISK_MARGIN:
            raise RuleViolationError(
                "not_enough_space", "Not enough free disk space to install this Java runtime."
            )

        report = progress or (lambda phase, done, total: None)
        stop = cancel or threading.Event()
        downloads = self.directory / ".downloads"
        downloads.mkdir(exist_ok=True)
        archive = downloads / f"{uuid.uuid4().hex}.part"
        staging = self.directory / f".staging-{uuid.uuid4().hex}"
        try:
            download_verified(
                client,
                ExpectedFile(package.url, package.size, "sha256", package.sha256),
                archive,
                DOWNLOAD_HOSTS,
                progress=lambda done, total: report(InstallPhase.DOWNLOADING, done, total),
                cancel=stop,
            )
            report(InstallPhase.VERIFYING, package.size, package.size)
            report(InstallPhase.EXTRACTING, package.size, package.size)
            extract = _extract_zip if package.file_name.endswith(".zip") else _extract_tar
            home = extract(archive, staging, stop)
            info = read_java_home(home)
            if info is None or info[1] != package.major:
                raise UnavailableError(
                    "package_invalid", "The downloaded package is not the expected Java runtime."
                )
            installed_at = utc_now()
            (home / METADATA_FILE).write_text(
                json.dumps(
                    {
                        "major": package.major,
                        "version": package.version,
                        "release_name": package.release_name,
                        "architecture": package.architecture,
                        "sha256": package.sha256,
                        "source": package.url,
                        "installed_at": installed_at.isoformat(),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            rename_with_retry(home, target)
        finally:
            archive.unlink(missing_ok=True)
            shutil.rmtree(staging, ignore_errors=True)

        runtime = self._load(target)
        if runtime is None:  # pragma: no cover - checked above
            raise UnavailableError("package_invalid", "The installed runtime cannot be read.")
        logger.info("Installed Java runtime %s", runtime.id)
        return runtime


# ---------------------------------------------------------------------- helpers


def _extract_zip(archive: Path, staging: Path, cancel: threading.Event) -> Path:
    """Extract safely and return the Java home (the archive's single root folder)."""
    try:
        with zipfile.ZipFile(archive) as bundle:
            entries = bundle.infolist()
            _check_size(len(entries), sum(entry.file_size for entry in entries))
            staging.mkdir()
            roots: set[str] = set()
            for entry in entries:
                if cancel.is_set():
                    raise InstallCancelledError
                parts = PurePosixPath(entry.filename.replace("\\", "/")).parts
                if not parts or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    raise UnavailableError(
                        "package_invalid", "The package contains unsafe entries."
                    )
                roots.add(parts[0])
                target = resolve_within(staging, "/".join(parts))
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(entry) as source, target.open("wb") as file:
                    shutil.copyfileobj(source, file, CHUNK_SIZE)
    except UnsafePathError as exc:
        raise UnavailableError("package_invalid", "The package contains unsafe paths.") from exc
    except (zipfile.BadZipFile, OSError) as exc:
        raise UnavailableError("package_invalid", "The package cannot be extracted.") from exc

    return _single_root(staging, roots)


def _extract_tar(archive: Path, staging: Path, cancel: threading.Event) -> Path:
    """The same for Linux packages, which hold executable files and links between them.

    Python's ``data`` filter refuses devices, absolute paths and whatever, link
    or not, would lead outside of ``staging``."""
    try:
        with tarfile.open(archive, "r:gz") as bundle:
            entries: list[tarfile.TarInfo] = []
            total = 0
            for entry in bundle:  # read one by one: a bomb is stopped on the way
                entries.append(entry)
                total += entry.size
                _check_size(len(entries), total)
            staging.mkdir()
            roots: set[str] = set()
            for entry in entries:
                if cancel.is_set():
                    raise InstallCancelledError
                parts = PurePosixPath(entry.name).parts
                resolve_within(staging, "/".join(parts))
                roots.add(parts[0])
                bundle.extract(entry, staging, filter="data")
    except UnsafePathError as exc:
        raise UnavailableError("package_invalid", "The package contains unsafe paths.") from exc
    except tarfile.FilterError as exc:
        raise UnavailableError("package_invalid", "The package contains unsafe entries.") from exc
    except (tarfile.TarError, EOFError, zlib.error, OSError) as exc:
        raise UnavailableError("package_invalid", "The package cannot be extracted.") from exc
    return _single_root(staging, roots)


def _check_size(count: int, total: int) -> None:
    if count > MAX_ARCHIVE_ENTRIES:
        raise UnavailableError("package_invalid", "The package has too many files.")
    if total > MAX_EXTRACTED_BYTES:
        raise UnavailableError("package_invalid", "The package is too large once extracted.")


def _single_root(staging: Path, roots: set[str]) -> Path:
    if len(roots) != 1:
        raise UnavailableError("package_invalid", "Unexpected package layout.")
    return staging / roots.pop()
