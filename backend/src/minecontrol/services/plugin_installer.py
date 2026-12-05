"""Installing a plugin from Modrinth or Hangar on a Paper server (ADR 0020).

- The version is looked up again in the catalogue, for this server's Minecraft
  version: nothing the browser sends is trusted but the ids it names.
- The jar is downloaded from the source's own file host (HTTPS, closed list,
  redirects checked), bounded by the announced size, and must match the digest
  the source published (SHA-512 for Modrinth, SHA-256 for Hangar). A version
  hosted elsewhere has no digest: it is never installed.
- The download goes to ``cache/uploads`` without holding any lock; the jar must
  then be a plugin (a readable ``plugin.yml`` or ``paper-plugin.yml``). It is
  moved into ``plugins/`` under ``FileManager.guard``, checked again, and
  remembered in ``installed_plugins``. It applies at the next start.
- Required dependencies are reported, never installed on their own.
"""

import logging
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

import httpx2

from minecontrol.core.paths import UnsafePathError, validate_component
from minecontrol.db.models import InstalledPlugin, PluginSource
from minecontrol.services.downloads import ExpectedFile, download_verified, rename_with_retry
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    UnavailableError,
)
from minecontrol.services.file_browser import is_link
from minecontrol.services.file_manager import FREE_SPACE_MARGIN, UPLOADS_DIR
from minecontrol.services.plugin_catalog import (
    DOWNLOAD_HOSTS,
    CatalogDependency,
    CatalogVersion,
    PluginCatalog,
    check_project_id,
)
from minecontrol.services.plugins import (
    DISABLED_SUFFIX,
    JAR_SUFFIX,
    PLUGINS_DIR,
    PluginManager,
    PluginsView,
    list_plugins,
    read_plugin,
)

logger = logging.getLogger(__name__)

MAX_PLUGIN_BYTES = 256 * 1024 * 1024
MAX_PROJECT_NAME = 200
MAX_VERSION_TEXT = 100


@dataclass(frozen=True, slots=True)
class InstallResult:
    view: PluginsView
    file_name: str
    missing_dependencies: list[CatalogDependency]  # required, not on the server


def _jar_name(name: str) -> str:
    try:
        validate_component(name)
    except UnsafePathError as exc:
        raise UnavailableError("source_invalid", f"Unusable file name: {name[:100]!r}") from exc
    if not name.casefold().endswith(JAR_SUFFIX):
        raise RuleViolationError("not_a_plugin", f"{name} is not a .jar file.")
    return name


class PluginInstaller:
    def __init__(
        self, manager: PluginManager, catalog: PluginCatalog, client: httpx2.Client
    ) -> None:
        self.manager = manager
        self.catalog = catalog
        self.client = client

    def install(
        self, server_id: str, source: PluginSource, project_id: str, version_id: str
    ) -> InstallResult:
        server = self.manager.require_paper(server_id)
        check_project_id(project_id)
        self._check_not_installed(server_id, source, project_id)
        version = self._find(source, project_id, version_id, server.minecraft_version)
        file = version.file
        if file is None:
            raise RuleViolationError(
                "plugin_not_installable",
                "This version is hosted elsewhere, without a checksum: install it by hand.",
            )
        if file.size > MAX_PLUGIN_BYTES:
            raise RuleViolationError("plugin_too_large", "This plugin is larger than 256 MiB.")
        file_name = _jar_name(file.name)
        relative = f"{PLUGINS_DIR}/{file_name}"
        with self.manager.files.guard(server_id, relative) as (_server, server_dir):
            self._check_target(server_dir, file_name)  # fail before downloading

        uploads = self.manager.files.layout.cache_dir / UPLOADS_DIR
        uploads.mkdir(parents=True, exist_ok=True)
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
            plugin = read_plugin(part)
            if plugin.problem is not None or plugin.name is None:
                raise UnavailableError(
                    "package_invalid", "The downloaded file is not a Paper plugin."
                )
            with self.manager.files.guard(server_id, relative, also=relative + DISABLED_SUFFIX) as (
                server,
                server_dir,
            ):
                self._check_not_installed(server_id, source, project_id)
                target = self._check_target(server_dir, file_name)
                self._check_duplicate(server_dir, plugin.name)
                target.parent.mkdir(exist_ok=True)
                try:
                    rename_with_retry(part, target)
                except FileExistsError as exc:
                    raise ConflictError("file_exists", f"{file_name} already exists.") from exc
                self.manager.servers.session.add(
                    InstalledPlugin(
                        server_id=server_id,
                        source=source,
                        project_id=project_id,
                        project_name=plugin.name[:MAX_PROJECT_NAME],
                        version_id=version.version_id[:MAX_VERSION_TEXT],
                        version_name=version.name[:MAX_VERSION_TEXT],
                        file_name=file_name,
                        size_bytes=file.size,
                        algorithm=file.algorithm,
                        digest=file.digest,
                    )
                )
                self.manager.record(
                    server,
                    "plugins.installed",
                    f"{plugin.name} {version.name} installé depuis {source.value.capitalize()}",
                )
        finally:
            part.unlink(missing_ok=True)
        logger.info("Installed %s %s on %s", project_id, version.name, server_id)
        view = self.manager.view(server_id)
        return InstallResult(view, file_name, self._missing(version, view))

    # ------------------------------------------------------------------ checks

    def _find(
        self, source: PluginSource, project_id: str, version_id: str, minecraft_version: str
    ) -> CatalogVersion:
        for version in self.catalog.versions(source, project_id, minecraft_version):
            if version.version_id == version_id:
                return version
        raise NotFoundError(
            "plugin_version_not_found",
            f"This version is not available for Paper {minecraft_version}.",
        )

    def _check_not_installed(self, server_id: str, source: PluginSource, project_id: str) -> None:
        """A project is installed once; a row whose jar was removed by hand is forgotten."""
        directory = self.manager.files.layout.server_dir(server_id) / PLUGINS_DIR
        for row in self.manager.installed(server_id):
            if (row.source, row.project_id) != (source, project_id):
                continue
            jar = directory / row.file_name
            if jar.exists() or jar.with_name(row.file_name + DISABLED_SUFFIX).exists():
                raise ConflictError(
                    "plugin_already_installed",
                    f"This plugin is already installed as {row.file_name}.",
                )
            self.manager.servers.session.delete(row)
            self.manager.servers.session.flush()

    @staticmethod
    def _check_target(server_dir: Path, file_name: str) -> Path:
        directory = server_dir / PLUGINS_DIR
        if is_link(directory):
            raise RuleViolationError(
                "link_not_followed", "plugins/ is a link: MineControl does not follow it."
            )
        target = directory / file_name
        for path in (target, target.with_name(file_name + DISABLED_SUFFIX)):
            if path.exists() or is_link(path):
                raise ConflictError("file_exists", f"{path.name} already exists in plugins/.")
        return target

    @staticmethod
    def _check_duplicate(server_dir: Path, name: str) -> None:
        for plugin in list_plugins(server_dir):
            if plugin.name is not None and plugin.name.casefold() == name.casefold():
                raise ConflictError(
                    "plugin_already_present",
                    f"{name} is already in plugins/ as {plugin.file_name}.",
                )

    def _missing(self, version: CatalogVersion, view: PluginsView) -> list[CatalogDependency]:
        """Required dependencies that no plugin on the server provides."""
        names = {
            plugin.name.casefold() for plugin in view.plugins if plugin.name and plugin.enabled
        }
        projects = {
            (plugin.origin.source, plugin.origin.project_id)
            for plugin in view.plugins
            if plugin.origin is not None and plugin.enabled
        }
        return [
            dependency
            for dependency in version.dependencies
            if dependency.name.casefold() not in names
            and (version.source, dependency.project_id) not in projects
        ]
