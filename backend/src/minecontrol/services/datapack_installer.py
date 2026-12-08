"""Installing a datapack from Modrinth on any server from 1.13 (ADR 0034).

- The version is looked up again in the catalogue, for this server's Minecraft
  version and Modrinth's ``datapack`` loader only: nothing the browser sends is
  trusted but the ids it names.
- The ``.zip`` is downloaded from ``cdn.modrinth.com`` (HTTPS, closed list,
  redirects checked), bounded by the announced size, and must match the
  SHA-512 Modrinth published. It must then hold ``pack.mcmeta`` at its root.
- The download goes to ``cache/uploads`` without holding any lock; the archive
  is moved into ``<level-name>/datapacks/`` under ``FileManager.guard``, and
  remembered in ``installed_datapacks``. The folder is created if the world
  does not exist yet: Minecraft then loads it when it creates the world.
- Required dependencies are reported, never installed on their own.
- Updates are checked on demand and only proposed.
"""

import logging
import shutil
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx2

from minecontrol.core.paths import UnsafePathError, validate_component
from minecontrol.db.models import InstalledDatapack, PluginSource
from minecontrol.db.types import utc_now
from minecontrol.services.datapacks import (
    DATAPACKS_DIR,
    DISABLED_SUFFIX,
    ZIP_SUFFIX,
    DatapackManager,
    DatapacksView,
    enabled_name,
    in_use,
    level_name,
    read_datapack,
)
from minecontrol.services.downloads import ExpectedFile, download_verified, rename_with_retry
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
    UnavailableError,
)
from minecontrol.services.file_browser import is_link
from minecontrol.services.file_manager import FREE_SPACE_MARGIN, UPLOADS_DIR
from minecontrol.services.plugin_catalog import (
    DOWNLOAD_HOSTS,
    CatalogDependency,
    CatalogFile,
    CatalogVersion,
    PluginCatalog,
    check_project_id,
)
from minecontrol.services.plugin_installer import _newer
from minecontrol.services.plugins import MAX_PROJECT_NAME, MAX_VERSION_TEXT

logger = logging.getLogger(__name__)

MAX_DATAPACK_BYTES = 256 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class DatapackInstallResult:
    view: DatapacksView
    file_name: str
    worldgen: bool
    missing_dependencies: list[CatalogDependency]  # required, not installed by MineControl


@dataclass(frozen=True, slots=True)
class DatapackUpdateCheck:
    file_name: str  # as it is now in datapacks/
    installed: InstalledDatapack
    latest: CatalogVersion | None  # None: up to date, or the check failed
    error_code: str | None


class DatapackInstaller:
    def __init__(
        self, manager: DatapackManager, catalog: PluginCatalog, client: httpx2.Client
    ) -> None:
        self.manager = manager
        self.catalog = catalog
        self.client = client

    def _folder(self, server_dir: Path) -> str:
        return f"{level_name(server_dir)}/{DATAPACKS_DIR}"

    def _installable(self, version: CatalogVersion) -> tuple[CatalogFile, str]:
        file = version.file
        if file is None:
            raise RuleViolationError(
                "datapack_not_installable", "This version cannot be verified: install it by hand."
            )
        if file.size > MAX_DATAPACK_BYTES:
            raise RuleViolationError("datapack_too_large", "This datapack is larger than 256 MiB.")
        try:
            validate_component(file.name)
        except UnsafePathError as exc:
            raise UnavailableError(
                "source_invalid", f"Unusable file name: {file.name[:100]!r}"
            ) from exc
        if not file.name.casefold().endswith(ZIP_SUFFIX):
            raise RuleViolationError("not_a_datapack", f"{file.name} is not a .zip file.")
        return file, file.name

    # ------------------------------------------------------------------ install

    def install(self, server_id: str, project_id: str, version_id: str) -> DatapackInstallResult:
        server = self.manager.require_supported(server_id)
        check_project_id(project_id, self.catalog.target)
        self._check_not_installed(server_id, project_id)
        version = self._find(project_id, version_id, server.minecraft_version)
        file, file_name = self._installable(version)
        server_dir = self.manager.files.layout.server_dir(server_id)
        relative = f"{self._folder(server_dir)}/{file_name}"
        with self.manager.files.guard(server_id, relative) as (_server, server_dir):
            self._check_target(server_dir, file_name)  # fail before downloading

        with (
            self._downloaded(file) as (part, worldgen),
            self.manager.files.guard(server_id, relative, also=relative + DISABLED_SUFFIX) as (
                server,
                server_dir,
            ),
        ):
            self._check_not_installed(server_id, project_id)
            target = self._check_target(server_dir, file_name)
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                rename_with_retry(part, target)
            except FileExistsError as exc:
                raise ConflictError("file_exists", f"{file_name} already exists.") from exc
            name = self._project_name(project_id)
            self.manager.servers.session.add(
                InstalledDatapack(
                    server_id=server_id,
                    project_id=project_id,
                    project_name=name[:MAX_PROJECT_NAME],
                    version_id=version.version_id[:MAX_VERSION_TEXT],
                    version_name=version.name[:MAX_VERSION_TEXT],
                    file_name=file_name,
                    size_bytes=file.size,
                    sha512=file.digest,
                )
            )
            self.manager.record(
                server, "installed", f"{name} {version.name} installé depuis Modrinth"
            )
        logger.info("Installed datapack %s %s on %s", project_id, version.name, server_id)
        return DatapackInstallResult(
            self.manager.view(server_id), file_name, worldgen, self._missing(server_id, version)
        )

    # ------------------------------------------------------------------ updates

    def check_updates(self, server_id: str) -> list[DatapackUpdateCheck]:
        server = self.manager.require_supported(server_id)
        server_dir = self.manager.files.layout.server_dir(server_id)
        checks: list[DatapackUpdateCheck] = []
        for row in sorted(self.manager.installed(server_id), key=lambda row: row.file_name):
            current = self._current(server_dir, row.file_name)
            if current is None:
                continue  # removed by hand
            try:
                versions = self.catalog.versions(
                    PluginSource.MODRINTH, row.project_id, server.minecraft_version
                )
            except ServiceError as exc:
                logger.warning("Update check of %s failed: %s", row.project_id, exc.code)
                checks.append(DatapackUpdateCheck(current.name, row, None, exc.code))
                continue
            checks.append(
                DatapackUpdateCheck(current.name, row, _newer(row.version_id, versions), None)
            )
        return checks

    def update(self, server_id: str, file_name: str, version_id: str) -> DatapackInstallResult:
        """Replace a datapack MineControl installed by another verified version; it
        keeps its state (enabled or disabled)."""
        server = self.manager.require_supported(server_id)
        row = self._row(server_id, file_name)
        version = self._find(row.project_id, version_id, server.minecraft_version)
        if version.version_id == row.version_id:
            raise ConflictError("datapack_up_to_date", "This version is already installed.")
        file, new_name = self._installable(version)
        server_dir = self.manager.files.layout.server_dir(server_id)
        current = self._current(server_dir, row.file_name)
        if current is None:
            raise NotFoundError("datapack_not_found", f"{file_name} is not in datapacks/.")
        enabled = current.name.casefold().endswith(ZIP_SUFFIX)
        target_name = new_name if enabled else new_name + DISABLED_SUFFIX
        folder = self._folder(server_dir)
        old_relative, new_relative = f"{folder}/{current.name}", f"{folder}/{target_name}"
        with self.manager.files.guard(server_id, old_relative, also=new_relative) as (_, sdir):
            self._check_replace(sdir, current.name, new_name)

        with (
            self._downloaded(file) as (part, worldgen),
            self.manager.files.guard(server_id, old_relative, also=new_relative) as (
                server,
                server_dir,
            ),
        ):
            row = self._row(server_id, file_name)
            old = self._current(server_dir, row.file_name)
            if old is None:
                raise NotFoundError("datapack_not_found", f"{file_name} is not in datapacks/.")
            target = self._check_replace(server_dir, old.name, new_name)
            self._swap(old, part, target)
            previous = row.version_name
            row.file_name = new_name
            row.version_id = version.version_id[:MAX_VERSION_TEXT]
            row.version_name = version.name[:MAX_VERSION_TEXT]
            row.size_bytes = file.size
            row.sha512 = file.digest
            row.installed_at = utc_now()
            self.manager.record(
                server, "updated", f"{row.project_name} mis à jour : {previous} → {version.name}"
            )
        logger.info("Updated datapack %s to %s on %s", row.project_id, version.name, server_id)
        return DatapackInstallResult(
            self.manager.view(server_id), target_name, worldgen, self._missing(server_id, version)
        )

    def _swap(self, old: Path, part: Path, target: Path) -> None:
        aside = self._uploads() / f"{uuid.uuid4().hex}.previous"
        try:
            rename_with_retry(old, aside)
        except PermissionError as exc:
            raise in_use(old.name) from exc
        try:
            rename_with_retry(part, target)
        except OSError:
            rename_with_retry(aside, old)
            raise
        aside.unlink(missing_ok=True)

    # ------------------------------------------------------------------ download

    def _uploads(self) -> Path:
        uploads = self.manager.files.layout.cache_dir / UPLOADS_DIR
        uploads.mkdir(parents=True, exist_ok=True)
        return uploads

    @contextmanager
    def _downloaded(self, file: CatalogFile) -> Iterator[tuple[Path, bool]]:
        """The verified archive in ``cache/uploads`` and whether it changes world
        generation; removed afterwards unless moved."""
        uploads = self._uploads()
        if shutil.disk_usage(uploads).free < file.size + FREE_SPACE_MARGIN:
            raise RuleViolationError("insufficient_disk_space", "Not enough free disk space.")
        part = uploads / f"{uuid.uuid4().hex}.partial"
        try:
            download_verified(
                self.client,
                ExpectedFile(file.url, file.size, file.algorithm, file.digest),
                part,
                DOWNLOAD_HOSTS,
            )
            info = read_datapack(part, enabled=True)
            if info.problem is not None:
                raise RuleViolationError(
                    "not_a_datapack", "The downloaded file has no pack.mcmeta at its root."
                )
            yield part, info.worldgen
        finally:
            part.unlink(missing_ok=True)

    # ------------------------------------------------------------------ checks

    def _project_name(self, project_id: str) -> str:
        try:
            names = self.catalog._modrinth_names({project_id})
        except ServiceError:
            names = {}
        return names.get(project_id, project_id)

    def _find(self, project_id: str, version_id: str, minecraft_version: str) -> CatalogVersion:
        for version in self.catalog.versions(PluginSource.MODRINTH, project_id, minecraft_version):
            if version.version_id == version_id:
                return version
        raise NotFoundError(
            "datapack_version_not_found",
            f"This version is not available for Minecraft {minecraft_version}.",
        )

    def _current(self, server_dir: Path, file_name: str) -> Path | None:
        directory = server_dir / self._folder(server_dir)
        for name in (file_name, file_name + DISABLED_SUFFIX):
            path = directory / name
            if path.is_file() and not is_link(path) and not is_link(directory):
                return path
        return None

    def _check_not_installed(self, server_id: str, project_id: str) -> None:
        """A project is installed once; a row whose archive was removed by hand is forgotten."""
        server_dir = self.manager.files.layout.server_dir(server_id)
        for row in self.manager.installed(server_id):
            if row.project_id != project_id:
                continue
            if self._current(server_dir, row.file_name) is not None:
                raise ConflictError(
                    "datapack_already_installed",
                    f"This datapack is already installed as {row.file_name}.",
                )
            self.manager.servers.session.delete(row)
            self.manager.servers.session.flush()

    def _check_target(self, server_dir: Path, file_name: str) -> Path:
        directory = server_dir / self._folder(server_dir)
        if is_link(directory) or is_link(directory.parent):
            raise RuleViolationError(
                "link_not_followed", "datapacks/ is a link: MineControl does not follow it."
            )
        target = directory / file_name
        for path in (target, target.with_name(file_name + DISABLED_SUFFIX)):
            if path.exists() or is_link(path):
                raise ConflictError("file_exists", f"{path.name} already exists in datapacks/.")
        return target

    def _row(self, server_id: str, file_name: str) -> InstalledDatapack:
        name = enabled_name(file_name).casefold()
        for row in self.manager.installed(server_id):
            if row.file_name.casefold() == name:
                return row
        raise RuleViolationError(
            "datapack_not_from_catalogue",
            f"{file_name} was not installed by MineControl: update it by hand.",
        )

    def _check_replace(self, server_dir: Path, current: str, new_name: str) -> Path:
        directory = server_dir / self._folder(server_dir)
        target_name = (
            new_name if current.casefold().endswith(ZIP_SUFFIX) else new_name + DISABLED_SUFFIX
        )
        if enabled_name(current).casefold() != new_name.casefold():
            self._check_target(server_dir, new_name)
        return directory / target_name

    def _missing(self, server_id: str, version: CatalogVersion) -> list[CatalogDependency]:
        installed = {row.project_id for row in self.manager.installed(server_id)}
        return [
            dependency
            for dependency in version.dependencies
            if dependency.project_id not in installed
        ]
