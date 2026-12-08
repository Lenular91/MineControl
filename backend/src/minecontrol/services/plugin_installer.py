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
- Updates are checked on demand and only proposed: an update is the user's
  choice, downloaded and verified like an install, and replaces the jar
  without touching the plugin's settings.
- The same installer puts Modrinth's mods in ``mods/`` of a Fabric, NeoForge or
  Forge server (ADR 0024, 0026, 0027): the manager's ``AddonKind`` gives the
  folder, how a jar is read and the nouns of the error codes
  (``mod_already_installed``…). A jar is
  known by its mod id there, by its plugin name on Paper. A mod only for the
  players' game (``environment: client``) is refused, and so is a jar made for
  another loader.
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
from minecontrol.db.models import InstalledPlugin, PluginSource
from minecontrol.db.types import utc_now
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
    VersionChannel,
    check_project_id,
)
from minecontrol.services.plugins import (
    DISABLED_SUFFIX,
    JAR_SUFFIX,
    MAX_PROJECT_NAME,
    MAX_VERSION_TEXT,
    SOFTWARE_NAMES,
    PluginInfo,
    PluginManager,
    PluginsView,
    check_file_name,
    enabled_name,
    in_use,
    key_of,
    list_plugins,
)

logger = logging.getLogger(__name__)

MAX_PLUGIN_BYTES = 256 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class InstallResult:
    view: PluginsView
    file_name: str
    missing_dependencies: list[CatalogDependency]  # required, not on the server


@dataclass(frozen=True, slots=True)
class UpdateCheck:
    file_name: str  # as it is now in plugins/
    installed: InstalledPlugin
    latest: CatalogVersion | None  # None: up to date, or the check failed
    error_code: str | None


_STABILITY = {VersionChannel.RELEASE: 0, VersionChannel.BETA: 1, VersionChannel.ALPHA: 2}


def _newer(row: InstalledPlugin, versions: list[CatalogVersion]) -> CatalogVersion | None:
    """The newest installable version, no less stable than the installed one (a release
    if it is no longer listed), and published after it."""
    installed = next((item for item in versions if item.version_id == row.version_id), None)
    allowed = _STABILITY[installed.channel] if installed is not None else 0
    for version in versions:  # newest first
        if version.file is None or _STABILITY[version.channel] > allowed:
            continue
        if version.version_id == row.version_id:
            return None
        if installed is not None and version.published <= installed.published:
            return None
        return version
    return None


def _current_jar(directory: Path, file_name: str) -> Path | None:
    for name in (file_name, file_name + DISABLED_SUFFIX):
        path = directory / name
        if path.is_file() and not is_link(path):
            return path
    return None


@dataclass(frozen=True, slots=True)
class _Downloaded:
    part: Path
    name: str  # shown to the user
    key: str  # what other jars name it by: mod id, or plugin name (casefolded)


class PluginInstaller:
    def __init__(
        self, manager: PluginManager, catalog: PluginCatalog, client: httpx2.Client
    ) -> None:
        self.manager = manager
        self.catalog = catalog
        self.client = client
        self.kind = manager.kind
        self.noun = manager.kind.noun

    def _code(self, suffix: str) -> str:
        return f"{self.noun}_{suffix}"  # plugin_already_installed, mod_already_installed…

    def _installable(self, version: CatalogVersion) -> tuple[CatalogFile, str]:
        file = version.file
        if file is None:
            raise RuleViolationError(
                self._code("not_installable"),
                "This version is hosted elsewhere, without a checksum: install it by hand.",
            )
        if file.size > MAX_PLUGIN_BYTES:
            raise RuleViolationError(
                self._code("too_large"), f"This {self.noun} is larger than 256 MiB."
            )
        return file, self._jar_name(file.name)

    def _jar_name(self, name: str) -> str:
        try:
            validate_component(name)
        except UnsafePathError as exc:
            raise UnavailableError("source_invalid", f"Unusable file name: {name[:100]!r}") from exc
        if not name.casefold().endswith(JAR_SUFFIX):
            raise RuleViolationError(self.kind.not_a_file, f"{name} is not a .jar file.")
        return name

    # ------------------------------------------------------------------ install

    def install(
        self, server_id: str, source: PluginSource, project_id: str, version_id: str
    ) -> InstallResult:
        server = self.manager.require_supported(server_id)
        check_project_id(project_id, self.catalog.target)
        self._check_not_installed(server_id, source, project_id)
        version = self._find(source, project_id, version_id, server.minecraft_version)
        file, file_name = self._installable(version)
        relative = f"{self.kind.folder}/{file_name}"
        with self.manager.files.guard(server_id, relative) as (_server, server_dir):
            self._check_target(server_dir, file_name)  # fail before downloading

        with (
            self._downloaded(file) as downloaded,
            self.manager.files.guard(server_id, relative, also=relative + DISABLED_SUFFIX) as (
                server,
                server_dir,
            ),
        ):
            plugin_name = downloaded.name
            self._check_not_installed(server_id, source, project_id)
            target = self._check_target(server_dir, file_name)
            self._check_duplicate(server_dir, downloaded)
            target.parent.mkdir(exist_ok=True)
            try:
                rename_with_retry(downloaded.part, target)
            except FileExistsError as exc:
                raise ConflictError("file_exists", f"{file_name} already exists.") from exc
            self.manager.servers.session.add(
                InstalledPlugin(
                    server_id=server_id,
                    source=source,
                    project_id=project_id,
                    project_name=plugin_name[:MAX_PROJECT_NAME],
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
                f"{self.kind.events}.installed",
                f"{plugin_name} {version.name} installé depuis {source.value.capitalize()}",
            )
        logger.info("Installed %s %s on %s", project_id, version.name, server_id)
        view = self.manager.view(server_id)
        return InstallResult(view, file_name, self._missing(version, view))

    # ------------------------------------------------------------------ updates

    def check_updates(self, server_id: str) -> list[UpdateCheck]:
        """For each plugin MineControl installed and still there: the newest version
        on the same channel or a more stable one, if newer than the installed one.

        Nothing is downloaded nor changed; a source that fails reports its code.
        """
        server = self.manager.require_supported(server_id)
        directory = self.manager.files.layout.server_dir(server_id) / self.kind.folder
        checks: list[UpdateCheck] = []
        for row in sorted(self.manager.installed(server_id), key=lambda row: row.file_name):
            current = _current_jar(directory, row.file_name)
            if current is None:
                continue  # removed by hand
            try:
                versions = self.catalog.versions(
                    row.source, row.project_id, server.minecraft_version
                )
            except ServiceError as exc:
                logger.warning("Update check of %s failed: %s", row.project_id, exc.code)
                checks.append(UpdateCheck(current.name, row, None, exc.code))
                continue
            checks.append(UpdateCheck(current.name, row, _newer(row, versions), None))
        return checks

    def update(self, server_id: str, file_name: str, version_id: str) -> InstallResult:
        """Replace a plugin MineControl installed by another verified version.

        The jar keeps its state (enabled or disabled); its settings folder is
        untouched. The old jar is set aside until the new one is in place, and
        put back if that fails.
        """
        server = self.manager.require_supported(server_id)
        check_file_name(file_name, self.kind)
        row = self._row(server_id, file_name)
        version = self._find(row.source, row.project_id, version_id, server.minecraft_version)
        if version.version_id == row.version_id:
            raise ConflictError(self._code("up_to_date"), "This version is already installed.")
        file, new_name = self._installable(version)
        folder = self.kind.folder
        directory = self.manager.files.layout.server_dir(server_id) / folder
        current = _current_jar(directory, row.file_name)
        if current is None:
            raise NotFoundError(self.kind.not_found, f"{file_name} is not in {folder}/.")
        enabled = current.name.casefold().endswith(JAR_SUFFIX)
        target_name = new_name if enabled else new_name + DISABLED_SUFFIX
        old_relative = f"{folder}/{current.name}"
        new_relative = f"{folder}/{target_name}"
        with self.manager.files.guard(server_id, old_relative, also=new_relative) as (
            _server,
            server_dir,
        ):
            self._check_replace(server_dir, current.name, new_name)
            expected = key_of(self.kind.read(current)) or row.project_name.casefold()

        with self._downloaded(file) as downloaded:
            plugin_name = downloaded.name
            if downloaded.key != expected:
                raise ConflictError(
                    self._code("mismatch"),
                    f"The new version is the {self.noun} {plugin_name}, not {row.project_name}.",
                )
            with self.manager.files.guard(server_id, old_relative, also=new_relative) as (
                server,
                server_dir,
            ):
                row = self._row(server_id, file_name)
                old = self.manager.existing(server_dir, current.name)
                target = self._check_replace(server_dir, current.name, new_name)
                self._swap(old, downloaded.part, target)
                previous = row.version_name
                row.file_name = new_name
                row.version_id = version.version_id[:MAX_VERSION_TEXT]
                row.version_name = version.name[:MAX_VERSION_TEXT]
                row.size_bytes = file.size
                row.algorithm = file.algorithm
                row.digest = file.digest
                row.installed_at = utc_now()
                self.manager.record(
                    server,
                    f"{self.kind.events}.updated",
                    f"{plugin_name} mis à jour : {previous} → {version.name}",
                )
        logger.info("Updated %s to %s on %s", row.project_id, version.name, server_id)
        view = self.manager.view(server_id)
        return InstallResult(view, target_name, self._missing(version, view))

    def _swap(self, old: Path, part: Path, target: Path) -> None:
        aside = self._uploads() / f"{uuid.uuid4().hex}.previous"
        try:
            rename_with_retry(old, aside)  # a jar loaded by the running server is locked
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
    def _downloaded(self, file: CatalogFile) -> Iterator[_Downloaded]:
        """The verified jar in ``cache/uploads`` and what it is; removed afterwards
        unless moved."""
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
            yield self._identify(part)
        finally:
            part.unlink(missing_ok=True)

    def _identify(self, part: Path) -> _Downloaded:
        info: PluginInfo = self.kind.read(part)
        key = key_of(info)
        if info.problem is not None or info.name is None or key is None:
            software = SOFTWARE_NAMES[self.kind.software]
            raise UnavailableError(
                "package_invalid", f"The downloaded file is not a {software} {self.noun}."
            )
        if info.client_only:
            raise RuleViolationError(
                self._code("client_only"),
                f"{info.name} only runs in the players' game, not on a server.",
            )
        return _Downloaded(part, info.name, key)

    # ------------------------------------------------------------------ checks

    def _find(
        self, source: PluginSource, project_id: str, version_id: str, minecraft_version: str
    ) -> CatalogVersion:
        for version in self.catalog.versions(source, project_id, minecraft_version):
            if version.version_id == version_id:
                return version
        software = SOFTWARE_NAMES[self.kind.software]
        raise NotFoundError(
            self._code("version_not_found"),
            f"This version is not available for {software} {minecraft_version}.",
        )

    def _check_not_installed(self, server_id: str, source: PluginSource, project_id: str) -> None:
        """A project is installed once; a row whose jar was removed by hand is forgotten."""
        directory = self.manager.files.layout.server_dir(server_id) / self.kind.folder
        for row in self.manager.installed(server_id):
            if (row.source, row.project_id) != (source, project_id):
                continue
            jar = directory / row.file_name
            if jar.exists() or jar.with_name(row.file_name + DISABLED_SUFFIX).exists():
                raise ConflictError(
                    self._code("already_installed"),
                    f"This {self.noun} is already installed as {row.file_name}.",
                )
            self.manager.servers.session.delete(row)
            self.manager.servers.session.flush()

    def _check_target(self, server_dir: Path, file_name: str) -> Path:
        folder = self.kind.folder
        directory = server_dir / folder
        if is_link(directory):
            raise RuleViolationError(
                "link_not_followed", f"{folder}/ is a link: MineControl does not follow it."
            )
        target = directory / file_name
        for path in (target, target.with_name(file_name + DISABLED_SUFFIX)):
            if path.exists() or is_link(path):
                raise ConflictError("file_exists", f"{path.name} already exists in {folder}/.")
        return target

    def _row(self, server_id: str, file_name: str) -> InstalledPlugin:
        name = enabled_name(file_name).casefold()
        for row in self.manager.installed(server_id):
            if row.file_name.casefold() == name:
                return row
        raise RuleViolationError(
            self._code("not_from_catalogue"),
            f"{file_name} was not installed by MineControl: update it by hand.",
        )

    def _check_replace(self, server_dir: Path, current: str, new_name: str) -> Path:
        """Where the new jar goes; another file there is refused, the current jar is not."""
        target_name = (
            new_name if current.casefold().endswith(JAR_SUFFIX) else new_name + DISABLED_SUFFIX
        )
        if enabled_name(current).casefold() == new_name.casefold():
            return server_dir / self.kind.folder / target_name
        self._check_target(server_dir, new_name)
        return server_dir / self.kind.folder / target_name

    def _check_duplicate(self, server_dir: Path, downloaded: _Downloaded) -> None:
        for plugin in list_plugins(server_dir, self.kind):
            if key_of(plugin) == downloaded.key:
                raise ConflictError(
                    self._code("already_present"),
                    f"{downloaded.name} is already in {self.kind.folder}/ as {plugin.file_name}.",
                )

    def _missing(self, version: CatalogVersion, view: PluginsView) -> list[CatalogDependency]:
        """Required dependencies that no enabled jar on the server provides (by name,
        mod id, or catalogue project)."""
        enabled = [plugin for plugin in view.plugins if plugin.enabled]
        names = {plugin.name.casefold() for plugin in enabled if plugin.name}
        names |= {key for plugin in enabled if (key := key_of(plugin)) is not None}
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
