"""MineControl's own Java runtimes, installed in ``runtimes/`` (ADR 0008).

The folder is the source of truth: each runtime is ``runtimes/<id>/`` holding
the Java home plus ``minecontrol-runtime.json``. An installation becomes
visible only once complete:

1. download the package to ``.downloads/`` (redirects checked hop by hop, size
   bounded by the size Adoptium announced, SHA-256 computed on the fly);
2. extract it to a ``.staging-*`` folder with zip-slip and zip-bomb checks;
3. check the extracted home (``bin/java.exe``, ``release`` major version);
4. rename the home into place (atomic on the same volume).

Nothing downloaded is executed here.
"""

import hashlib
import json
import logging
import re
import shutil
import threading
import time
import uuid
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath

import httpx2

from minecontrol.core.paths import UnsafePathError, resolve_within, validate_component
from minecontrol.db.types import utc_now
from minecontrol.services.adoptium import JavaPackage
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    UnavailableError,
)
from minecontrol.services.java_detection import read_java_home

logger = logging.getLogger(__name__)

METADATA_FILE = "minecontrol-runtime.json"
# Adoptium packages are GitHub release assets, served from GitHub's CDN.
DOWNLOAD_HOSTS = frozenset(
    {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
)
MAX_REDIRECTS = 5
CHUNK_SIZE = 1024 * 1024
MAX_EXTRACTED_BYTES = 1024 * 1024 * 1024  # a JRE is ~100-200 MB
MAX_ARCHIVE_ENTRIES = 20_000
RENAME_ATTEMPTS = 20
RENAME_DELAY_SECONDS = 0.25  # up to 5 s
DISK_MARGIN = 4  # free space needed: package size x DISK_MARGIN (zip + extracted)
_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")


class InstallPhase(StrEnum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    VERIFYING = "verifying"
    EXTRACTING = "extracting"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


ProgressCallback = Callable[[InstallPhase, int, int], None]  # phase, done, total bytes


class InstallCancelledError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ManagedRuntime:
    id: str
    major: int
    version: str
    release_name: str
    architecture: str
    home: Path
    sha256: str
    installed_at: datetime

    @property
    def java_exe(self) -> Path:
        return self.home / "bin" / "java.exe"


def runtime_id(package: JavaPackage) -> str:
    """``temurin-jdk-21.0.13.1_2-x64`` from release ``jdk-21.0.13.1+2``."""
    slug = re.sub(r"[^a-z0-9._-]+", "_", package.release_name.lower()).strip("._-")
    return f"temurin-{slug}-{package.architecture}"


class RuntimeStore:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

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
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if read_java_home(home) is None:
            return None  # damaged: java.exe or release file missing
        return runtime

    # ------------------------------------------------------------------ write

    def remove(self, runtime_id: str) -> None:
        """Move the runtime out of sight first, so a failure never leaves half of it."""
        runtime = self.get(runtime_id)
        trash = self.directory / f".trash-{uuid.uuid4().hex}"
        try:
            _rename(runtime.home, trash)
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
        archive = downloads / f"{uuid.uuid4().hex}.zip.part"
        staging = self.directory / f".staging-{uuid.uuid4().hex}"
        try:
            _download(client, package, archive, report, stop)
            report(InstallPhase.EXTRACTING, package.size, package.size)
            home = _extract(archive, staging, stop)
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
            _rename(home, target)
        finally:
            archive.unlink(missing_ok=True)
            shutil.rmtree(staging, ignore_errors=True)

        runtime = self._load(target)
        if runtime is None:  # pragma: no cover - checked above
            raise UnavailableError("package_invalid", "The installed runtime cannot be read.")
        logger.info("Installed Java runtime %s", runtime.id)
        return runtime


# ---------------------------------------------------------------------- helpers


def _rename(source: Path, target: Path) -> None:
    """Rename, retrying briefly: antivirus scans lock freshly written files on Windows."""
    for attempt in range(RENAME_ATTEMPTS):
        try:
            source.rename(target)
            return
        except PermissionError:
            if attempt == RENAME_ATTEMPTS - 1:
                raise
            time.sleep(RENAME_DELAY_SECONDS)


def _check_download_url(url: httpx2.URL) -> None:
    if url.scheme != "https" or url.host not in DOWNLOAD_HOSTS:
        raise UnavailableError("package_invalid", "Download redirected to an untrusted host.")


def _download(
    client: httpx2.Client,
    package: JavaPackage,
    destination: Path,
    report: ProgressCallback,
    cancel: threading.Event,
) -> None:
    url = httpx2.URL(package.url)
    digest = hashlib.sha256()
    received = 0
    try:
        for _ in range(MAX_REDIRECTS + 1):
            _check_download_url(url)
            request = client.build_request(
                "GET", url, headers={"Accept": "application/octet-stream"}
            )
            response = client.send(request, stream=True, follow_redirects=False)
            try:
                if response.is_redirect:
                    url = url.join(response.headers["Location"])
                    continue
                response.raise_for_status()
                report(InstallPhase.DOWNLOADING, 0, package.size)
                with destination.open("wb") as file:
                    for chunk in response.iter_bytes(CHUNK_SIZE):
                        if cancel.is_set():
                            raise InstallCancelledError
                        received += len(chunk)
                        if received > package.size:
                            raise UnavailableError(
                                "package_invalid", "The download is larger than announced."
                            )
                        digest.update(chunk)
                        file.write(chunk)
                        report(InstallPhase.DOWNLOADING, received, package.size)
                break
            finally:
                response.close()
        else:
            raise UnavailableError("source_unreachable", "Too many redirects.")
    except httpx2.HTTPError as exc:
        logger.warning("Java download failed: %s", exc)
        raise UnavailableError("source_unreachable", "The download failed.") from exc

    report(InstallPhase.VERIFYING, received, package.size)
    if received != package.size or digest.hexdigest() != package.sha256:
        raise UnavailableError(
            "checksum_mismatch", "The downloaded file does not match its SHA-256 checksum."
        )


def _extract(archive: Path, staging: Path, cancel: threading.Event) -> Path:
    """Extract safely and return the Java home (the archive's single root folder)."""
    try:
        with zipfile.ZipFile(archive) as bundle:
            entries = bundle.infolist()
            if len(entries) > MAX_ARCHIVE_ENTRIES:
                raise UnavailableError("package_invalid", "The package has too many files.")
            if sum(entry.file_size for entry in entries) > MAX_EXTRACTED_BYTES:
                raise UnavailableError(
                    "package_invalid", "The package is too large once extracted."
                )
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

    if len(roots) != 1:
        raise UnavailableError("package_invalid", "Unexpected package layout.")
    return staging / roots.pop()
