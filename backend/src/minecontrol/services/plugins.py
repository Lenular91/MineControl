"""Plugins of a Paper server: what is in ``plugins/``, enabling, disabling and deleting (ADR 0020).

- A plugin is a ``.jar`` directly in ``plugins/``; Paper ignores any other
  file, so a disabled plugin is renamed ``<name>.jar.disabled`` and keeps its
  place and its settings folder.
- Its name, version, authors and dependencies come from ``paper-plugin.yml``
  or ``plugin.yml`` inside the jar. The jar is never run nor extracted: only
  that one entry is read, at most 256 KiB, and parsed as plain strings, lists
  and maps (YAML ``BaseLoader``: no object is ever built from the file).
- Changes go through ``FileManager.guard``: same checks and lock as any other
  change to the server's files. They apply at the next start.
"""

import os
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

import yaml
from sqlalchemy import select

from minecontrol.core.paths import UnsafePathError, validate_component
from minecontrol.db.models import (
    EventLevel,
    InstalledPlugin,
    PluginSource,
    Server,
    ServerSoftware,
)
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.file_browser import is_link
from minecontrol.services.file_manager import FileManager
from minecontrol.services.servers import ServerService

PLUGINS_DIR = "plugins"
JAR_SUFFIX = ".jar"
DISABLED_SUFFIX = ".disabled"
DESCRIPTORS = ("paper-plugin.yml", "plugin.yml")  # Paper reads paper-plugin.yml first
MAX_DESCRIPTOR_BYTES = 256 * 1024
MAX_PLUGINS = 500
_MAX_TEXT = 500  # longest name, version or description kept
_MAX_LIST = 50


class PluginProblem(StrEnum):
    INVALID_JAR = "invalid_jar"  # not a zip archive
    NO_DESCRIPTOR = "no_descriptor"  # a library, or not a plugin at all
    INVALID_DESCRIPTOR = "invalid_descriptor"  # unreadable or too large


@dataclass(frozen=True, slots=True)
class PluginOrigin:
    """Where MineControl installed a jar from (``installed_plugins``)."""

    source: PluginSource
    project_id: str
    project_name: str
    version_id: str
    version_name: str


@dataclass(frozen=True, slots=True)
class PluginInfo:
    file_name: str
    enabled: bool
    size: int
    modified: datetime
    name: str | None = None
    version: str | None = None
    description: str | None = None
    authors: list[str] = field(default_factory=list)
    website: str | None = None
    api_version: str | None = None
    paper_plugin: bool = False  # described by paper-plugin.yml
    depend: list[str] = field(default_factory=list)  # required
    soft_depend: list[str] = field(default_factory=list)
    problem: PluginProblem | None = None
    missing_dependencies: list[str] = field(default_factory=list)  # required, not enabled
    duplicate: bool = False  # another enabled jar has the same plugin name
    origin: PluginOrigin | None = None  # None: added by hand


@dataclass(frozen=True, slots=True)
class PluginsView:
    supported: bool  # Paper server
    plugins: list[PluginInfo]


def enabled_name(file_name: str) -> str:
    """``x.jar`` for ``x.jar`` and ``x.jar.disabled``."""
    if file_name.casefold().endswith(DISABLED_SUFFIX):
        return file_name[: -len(DISABLED_SUFFIX)]
    return file_name


def is_plugin_file(name: str) -> bool:
    lowered = name.casefold()
    return lowered.endswith(JAR_SUFFIX) or lowered.endswith(JAR_SUFFIX + DISABLED_SUFFIX)


def _text(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()[:_MAX_TEXT]
    return None


def _texts(value: object) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    return [text for item in value[:_MAX_LIST] if (text := _text(item)) is not None]


def _paper_dependencies(value: object) -> tuple[list[str], list[str]]:
    """paper-plugin.yml: ``dependencies: {server: {Name: {required: true}}}``,
    or the early list form ``[{name: Name, required: true}]``."""
    required: list[str] = []
    optional: list[str] = []
    entries: list[tuple[object, object]] = []
    if isinstance(value, dict):
        server = value.get("server")
        if isinstance(server, dict):
            entries = list(server.items())
    elif isinstance(value, list):
        entries = [(item.get("name"), item) for item in value if isinstance(item, dict)]
    for name, details in entries[:_MAX_LIST]:
        text = _text(name)
        if text is None:
            continue
        flag = details.get("required", "true") if isinstance(details, dict) else "true"
        (required if str(flag).casefold() != "false" else optional).append(text)
    return required, optional


def _describe(info: PluginInfo, descriptor: Mapping[str, object]) -> PluginInfo:
    if info.paper_plugin:
        depend, soft_depend = _paper_dependencies(descriptor.get("dependencies"))
    else:
        depend, soft_depend = _texts(descriptor.get("depend")), _texts(descriptor.get("softdepend"))
    authors = _texts(descriptor.get("authors"))
    single = _text(descriptor.get("author"))
    if single and single not in authors:
        authors.insert(0, single)
    return replace(
        info,
        name=_text(descriptor.get("name")),
        version=_text(descriptor.get("version")),
        description=_text(descriptor.get("description")),
        authors=authors,
        website=_text(descriptor.get("website")),
        api_version=_text(descriptor.get("api-version")),
        depend=depend,
        soft_depend=soft_depend,
    )


def read_descriptor(jar: Path) -> tuple[dict[str, object] | None, bool, PluginProblem | None]:
    """The jar's plugin descriptor as plain strings, whether it is paper-plugin.yml,
    and what is wrong if it cannot be read."""
    try:
        with zipfile.ZipFile(jar) as archive:
            entry = next(
                (
                    info
                    for name in DESCRIPTORS
                    for info in [archive.NameToInfo.get(name)]
                    if info is not None
                ),
                None,
            )
            if entry is None:
                return None, False, PluginProblem.NO_DESCRIPTOR
            if entry.file_size > MAX_DESCRIPTOR_BYTES:
                return None, False, PluginProblem.INVALID_DESCRIPTOR
            with archive.open(entry) as file:
                raw = file.read(MAX_DESCRIPTOR_BYTES + 1)
    except (zipfile.BadZipFile, EOFError, NotImplementedError):
        return None, False, PluginProblem.INVALID_JAR
    except (zipfile.LargeZipFile, RuntimeError, ValueError):
        return None, False, PluginProblem.INVALID_DESCRIPTOR
    paper = entry.filename == DESCRIPTORS[0]
    if len(raw) > MAX_DESCRIPTOR_BYTES:
        return None, paper, PluginProblem.INVALID_DESCRIPTOR
    try:
        # BaseLoader: strings, lists and maps only; nothing is constructed or run.
        data = yaml.load(raw.decode("utf-8", errors="replace"), Loader=yaml.BaseLoader)  # noqa: S506
    except yaml.YAMLError:
        return None, paper, PluginProblem.INVALID_DESCRIPTOR
    if not isinstance(data, dict):
        return None, paper, PluginProblem.INVALID_DESCRIPTOR
    return data, paper, None


def read_plugin(path: Path) -> PluginInfo:
    stat = path.stat()
    descriptor, paper, problem = read_descriptor(path)
    info = PluginInfo(
        file_name=path.name,
        enabled=path.name.casefold().endswith(JAR_SUFFIX),
        size=stat.st_size,
        modified=datetime.fromtimestamp(stat.st_mtime, UTC),
        paper_plugin=paper,
        problem=problem,
    )
    return info if descriptor is None else _describe(info, descriptor)


def _with_checks(plugins: list[PluginInfo]) -> list[PluginInfo]:
    """Flag required dependencies that no enabled plugin provides, and duplicates."""
    enabled = [plugin for plugin in plugins if plugin.enabled and plugin.name]
    names: dict[str, int] = {}
    for plugin in enabled:
        key = (plugin.name or "").casefold()
        names[key] = names.get(key, 0) + 1
    checked: list[PluginInfo] = []
    for plugin in plugins:
        if not plugin.enabled or plugin.name is None:
            checked.append(plugin)
            continue
        missing = [name for name in plugin.depend if name.casefold() not in names]
        duplicate = names.get(plugin.name.casefold(), 0) > 1
        checked.append(replace(plugin, missing_dependencies=missing, duplicate=duplicate))
    return checked


def list_plugins(server_dir: Path) -> list[PluginInfo]:
    """The plugin jars of ``plugins/``, enabled or not, by file name; links are skipped."""
    directory = server_dir / PLUGINS_DIR
    if not directory.is_dir() or is_link(directory):
        return []
    plugins: list[PluginInfo] = []
    with os.scandir(directory) as items:
        for item in items:
            if not is_plugin_file(item.name) or item.is_symlink() or item.is_junction():
                continue
            if not item.is_file(follow_symlinks=False):
                continue
            try:
                plugins.append(read_plugin(Path(item.path)))
            except FileNotFoundError:
                continue  # gone since the listing
            except PermissionError:
                continue  # held by another program: shown again once released
            if len(plugins) >= MAX_PLUGINS:
                break
    plugins.sort(key=lambda plugin: plugin.file_name.casefold())
    return _with_checks(plugins)


def _check_file_name(file_name: str) -> str:
    try:
        validate_component(file_name)
    except UnsafePathError as exc:
        raise RuleViolationError("invalid_path", str(exc)) from exc
    if not is_plugin_file(file_name):
        raise RuleViolationError("not_a_plugin", f"{file_name} is not a .jar plugin file.")
    return file_name


class PluginManager:
    def __init__(self, servers: ServerService, files: FileManager) -> None:
        self.servers = servers
        self.files = files

    def view(self, server_id: str) -> PluginsView:
        server = self.servers.get(server_id)
        if server.software is not ServerSoftware.PAPER:
            return PluginsView(supported=False, plugins=[])
        origins = {
            row.file_name.casefold(): PluginOrigin(
                row.source, row.project_id, row.project_name, row.version_id, row.version_name
            )
            for row in self.installed(server_id)
        }
        plugins = [
            replace(plugin, origin=origins.get(enabled_name(plugin.file_name).casefold()))
            for plugin in list_plugins(self.files.layout.server_dir(server_id))
        ]
        return PluginsView(supported=True, plugins=plugins)

    def installed(self, server_id: str) -> list[InstalledPlugin]:
        """Plugins MineControl installed on this server, whether their jar is still there."""
        statement = select(InstalledPlugin).where(InstalledPlugin.server_id == server_id)
        return list(self.servers.session.scalars(statement))

    def set_enabled(self, server_id: str, file_name: str, *, enabled: bool) -> PluginsView:
        """Rename ``x.jar`` to ``x.jar.disabled`` or back; applies at the next start."""
        self.require_paper(server_id)
        _check_file_name(file_name)
        if file_name.casefold().endswith(JAR_SUFFIX) == enabled:
            return self.view(server_id)  # already so
        target_name = (
            file_name + DISABLED_SUFFIX if not enabled else file_name[: -len(DISABLED_SUFFIX)]
        )
        relative = f"{PLUGINS_DIR}/{file_name}"
        with self.files.guard(server_id, relative, also=f"{PLUGINS_DIR}/{target_name}") as (
            server,
            server_dir,
        ):
            source = self._existing(server_dir, file_name)
            target = source.with_name(target_name)
            if target.exists():
                raise ConflictError("file_exists", f"{target_name} already exists.")
            try:
                rename_with_retry(source, target)
            except PermissionError as exc:
                raise _in_use(file_name) from exc
            state = "activé" if enabled else "désactivé"
            self.record(
                server, f"plugins.{'enabled' if enabled else 'disabled'}", f"{file_name} {state}"
            )
        return self.view(server_id)

    def delete(self, server_id: str, file_name: str, *, confirm: str) -> PluginsView:
        """Destructive: the caller repeats the file name. The plugin's settings folder stays."""
        self.require_paper(server_id)
        _check_file_name(file_name)
        with self.files.guard(server_id, f"{PLUGINS_DIR}/{file_name}") as (server, server_dir):
            path = self._existing(server_dir, file_name)
            if confirm != file_name:
                raise RuleViolationError(
                    "confirmation_mismatch", "Repeat the plugin's file name to delete it."
                )
            try:
                path.unlink()
            except PermissionError as exc:
                raise _in_use(file_name) from exc
            except FileNotFoundError:
                pass
            for row in self.installed(server_id):
                if row.file_name.casefold() == enabled_name(file_name).casefold():
                    self.servers.session.delete(row)
            self.record(server, "plugins.deleted", f"{file_name} supprimé")
        return self.view(server_id)

    def require_paper(self, server_id: str) -> Server:
        server = self.servers.get(server_id)
        if server.software is not ServerSoftware.PAPER:
            raise RuleViolationError(
                "plugins_not_supported", "Plugins need a Paper server; Vanilla has none."
            )
        return server

    @staticmethod
    def _existing(server_dir: Path, file_name: str) -> Path:
        directory = server_dir / PLUGINS_DIR
        path = directory / file_name
        if is_link(directory) or is_link(path):
            raise RuleViolationError(
                "link_not_followed", f"{file_name} is a link: MineControl does not follow it."
            )
        if not path.is_file():
            raise NotFoundError("plugin_not_found", f"{file_name} is not in plugins/.")
        return path

    def record(self, server: Server, kind: str, message: str) -> None:
        self.servers.events.record(
            EventLevel.INFO, kind, f"{server.name} : plugin {message}", server
        )
        self.servers.session.commit()


def _in_use(file_name: str) -> ConflictError:
    return ConflictError(
        "server_files_in_use",
        f"{file_name} is in use, probably by the running server: stop it first.",
    )
