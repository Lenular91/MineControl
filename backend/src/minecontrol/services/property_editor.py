"""Reading and changing a server's ``server.properties`` from the interface (ADR 0019).

- Known keys have a type and limits, checked before writing; any other key is
  free text. The list does not depend on the Minecraft version: a known key is
  shown only when the file has it, so each version shows its own keys.
- Keys MineControl writes itself (port, players, game mode, difficulty, MOTD,
  ``management-server-*``) are shown but never changed here.
- Secret values (``rcon.password``) are never sent back, only whether one is set.
- Changes are allowed while the server runs, and apply at its next start, but
  not while it starts: Minecraft rewrites the file then, and would undo them.
- Writing takes the same lock as backups and starts.
"""

import re
from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from enum import StrEnum

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import EventLevel, InstallState
from minecontrol.services.backups import BackupManager
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.server_properties import (
    PROPERTIES_FILE,
    is_managed,
    read_entries,
    read_properties,
    update_properties,
)
from minecontrol.services.servers import ServerService
from minecontrol.services.vitals_setup import CLOSED, RCON_KEYS, is_ours
from minecontrol.services.worlds import prepare_world_switch

KEY_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
MAX_VALUE_LENGTH = 1000
MAX_CHANGES = 200
_INTEGER = re.compile(r"-?[0-9]{1,10}")


class PropertyKind(StrEnum):
    BOOLEAN = "boolean"
    INTEGER = "integer"
    TEXT = "text"
    SECRET = "secret"  # noqa: S105 - a kind of value, not a password


class PropertyCategory(StrEnum):
    GAME = "game"
    WORLD = "world"
    PLAYERS = "players"
    NETWORK = "network"
    ADVANCED = "advanced"


class PropertyLock(StrEnum):
    MANAGED = "managed"  # written by MineControl itself
    UNSUPPORTED_KEY = "unsupported_key"  # a name MineControl does not write


@dataclass(frozen=True, slots=True)
class PropertySpec:
    kind: PropertyKind
    category: PropertyCategory
    minimum: int | None = None
    maximum: int | None = None


def _bool(category: PropertyCategory) -> PropertySpec:
    return PropertySpec(PropertyKind.BOOLEAN, category)


def _int(category: PropertyCategory, minimum: int, maximum: int) -> PropertySpec:
    return PropertySpec(PropertyKind.INTEGER, category, minimum, maximum)


def _text(category: PropertyCategory) -> PropertySpec:
    return PropertySpec(PropertyKind.TEXT, category)


_GAME, _WORLD, _PLAYERS, _NETWORK, _ADVANCED = PropertyCategory
_INT_MAX = 2**31 - 1

# Keys of vanilla server.properties, 1.7 to today; limits are those of the game.
KNOWN: Mapping[str, PropertySpec] = {
    "pvp": _bool(_GAME),
    "hardcore": _bool(_GAME),
    "force-gamemode": _bool(_GAME),
    "allow-flight": _bool(_GAME),
    "spawn-monsters": _bool(_GAME),
    "spawn-animals": _bool(_GAME),
    "spawn-npcs": _bool(_GAME),
    "allow-nether": _bool(_GAME),
    "enable-command-block": _bool(_GAME),
    "spawn-protection": _int(_GAME, 0, _INT_MAX),
    "player-idle-timeout": _int(_GAME, 0, _INT_MAX),
    "level-name": _text(_WORLD),
    "level-seed": _text(_WORLD),
    "level-type": _text(_WORLD),
    "generate-structures": _bool(_WORLD),
    "generator-settings": _text(_WORLD),
    "max-world-size": _int(_WORLD, 1, 29_999_984),
    "max-build-height": _int(_WORLD, 64, 256),
    "view-distance": _int(_WORLD, 2, 32),
    "simulation-distance": _int(_WORLD, 2, 32),
    "white-list": _bool(_PLAYERS),
    "enforce-whitelist": _bool(_PLAYERS),
    "online-mode": _bool(_PLAYERS),
    "op-permission-level": _int(_PLAYERS, 0, 4),
    "function-permission-level": _int(_PLAYERS, 1, 4),
    "broadcast-console-to-ops": _bool(_PLAYERS),
    "hide-online-players": _bool(_PLAYERS),
    "enforce-secure-profile": _bool(_PLAYERS),
    "resource-pack": _text(_PLAYERS),
    "resource-pack-sha1": _text(_PLAYERS),
    "resource-pack-prompt": _text(_PLAYERS),
    "require-resource-pack": _bool(_PLAYERS),
    "server-ip": _text(_NETWORK),
    "enable-status": _bool(_NETWORK),
    "enable-query": _bool(_NETWORK),
    "query.port": _int(_NETWORK, 1, 65535),
    "enable-rcon": _bool(_NETWORK),
    "rcon.port": _int(_NETWORK, 1, 65535),
    "rcon.password": PropertySpec(PropertyKind.SECRET, _NETWORK),
    "broadcast-rcon-to-ops": _bool(_NETWORK),
    "prevent-proxy-connections": _bool(_NETWORK),
    "accepts-transfers": _bool(_NETWORK),
    "network-compression-threshold": _int(_NETWORK, -1, _INT_MAX),
    "rate-limit": _int(_NETWORK, 0, _INT_MAX),
    "max-tick-time": _int(_ADVANCED, -1, _INT_MAX),
    "pause-when-empty-seconds": _int(_ADVANCED, 0, _INT_MAX),
    "entity-broadcast-range-percentage": _int(_ADVANCED, 10, 1000),
    "sync-chunk-writes": _bool(_ADVANCED),
    "use-native-transport": _bool(_ADVANCED),
    "enable-jmx-monitoring": _bool(_ADVANCED),
    "log-ips": _bool(_ADVANCED),
}


@dataclass(frozen=True, slots=True)
class PropertyEntry:
    key: str
    value: str | None  # None for a secret
    has_value: bool
    spec: PropertySpec | None
    lock: PropertyLock | None


@dataclass(frozen=True, slots=True)
class PropertiesView:
    exists: bool
    generated: bool  # Minecraft has written its own keys (after a first start)
    entries: list[PropertyEntry]


def _lock(key: str) -> PropertyLock | None:
    if is_managed(key):
        return PropertyLock.MANAGED
    if not KEY_PATTERN.fullmatch(key):
        return PropertyLock.UNSUPPORTED_KEY
    return None


def _entry(key: str, value: str) -> PropertyEntry:
    spec = KNOWN.get(key)
    secret = spec is not None and spec.kind is PropertyKind.SECRET
    return PropertyEntry(
        key=key,
        value=None if secret else value,
        has_value=value != "",
        spec=spec,
        lock=_lock(key),
    )


def _invalid(key: str, message: str) -> RuleViolationError:
    return RuleViolationError("invalid_property_value", f"{key}: {message}")


def _check_value(key: str, value: str) -> None:
    if len(value) > MAX_VALUE_LENGTH:
        raise _invalid(key, f"at most {MAX_VALUE_LENGTH} characters.")
    if any(not character.isprintable() for character in value):
        raise _invalid(key, "control characters are not allowed.")
    spec = KNOWN.get(key)
    if spec is None:
        return
    if spec.kind is PropertyKind.BOOLEAN and value not in ("true", "false"):
        raise _invalid(key, "expected true or false.")
    if spec.kind is PropertyKind.INTEGER:
        if not _INTEGER.fullmatch(value):
            raise _invalid(key, "expected a whole number.")
        number = int(value)
        if spec.minimum is not None and number < spec.minimum:
            raise _invalid(key, f"at least {spec.minimum}.")
        if spec.maximum is not None and number > spec.maximum:
            raise _invalid(key, f"at most {spec.maximum}.")


def _check_key(key: str) -> None:
    if not KEY_PATTERN.fullmatch(key):
        raise RuleViolationError(
            "invalid_property_key",
            f"{key[:100]!r}: letters, digits, dots, dashes and underscores only.",
        )
    if is_managed(key):
        raise RuleViolationError(
            "protected_property",
            f"{key} is set by MineControl: change it in the server's configuration.",
        )


def validate_changes(changes: Mapping[str, str], remove: Sequence[str]) -> None:
    """Raise a RuleViolationError for the first change that cannot be written."""
    if len(changes) + len(remove) > MAX_CHANGES:
        raise RuleViolationError(
            "too_many_property_changes", f"At most {MAX_CHANGES} changes at once."
        )
    for key, value in changes.items():
        _check_key(key)
        _check_value(key, value)
    for key in remove:
        _check_key(key)
        if key in changes:
            raise RuleViolationError("invalid_property_key", f"{key} is both changed and removed.")


def _as_the_user_left_it(entries: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
    """MineControl's own RCON (ADR 0104) is not the user's: theirs is closed."""
    if not is_ours(dict(entries)):
        return list(entries)
    return [(key, CLOSED.get(key, value)) for key, value in entries if key != "rcon.ip"]


def read_view(entries: Sequence[tuple[str, str]], *, exists: bool) -> PropertiesView:
    entries = _as_the_user_left_it(entries)
    return PropertiesView(
        exists=exists,
        generated=any(not is_managed(key) for key, _ in entries),
        entries=[_entry(key, value) for key, value in entries],
    )


class PropertyEditor:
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

    def read(self, server_id: str) -> PropertiesView:
        self.servers.get(server_id)
        path = self.layout.server_dir(server_id) / PROPERTIES_FILE
        try:
            entries = read_entries(path)
        except OSError as exc:
            raise ConflictError(
                "properties_unreadable", "server.properties cannot be read: retry."
            ) from exc
        return read_view(entries, exists=path.is_file())

    def update(
        self, server_id: str, changes: Mapping[str, str], remove: Sequence[str]
    ) -> PropertiesView:
        """Write the changes; they apply at the server's next start."""
        server = self.servers.get(server_id)
        validate_changes(changes, remove)
        if self.installer.is_installing(server_id):
            raise ConflictError("install_running", "Wait for the installation to finish.")
        directory = self.layout.server_dir(server_id)
        if server.install_state is not InstallState.INSTALLED or not directory.is_dir():
            raise RuleViolationError("server_not_installed", "Install the server first.")
        if not changes and not remove:
            return self.read(server_id)
        count = len(changes) + len(remove)
        with self._no_backup(server_id):
            status = self.lifecycle.status(server_id).status
            if status is ServerStatus.STARTING:
                raise ConflictError(
                    "server_starting",
                    "The server is starting and rewrites its settings: wait until it is ready.",
                )
            try:
                if "level-name" in changes or "level-name" in remove:
                    if status != ServerStatus.STOPPED:
                        raise ConflictError("world_in_use", "Stop the server first.")
                    name = changes.get("level-name", "world")
                    current = (
                        read_properties(directory / PROPERTIES_FILE).get("level-name") or "world"
                    )
                    if name != current:
                        prepare_world_switch(
                            self.servers.session, server, directory, name, allow_new=True
                        )
                if RCON_KEYS & {*changes, *remove}:  # theirs from now on, no longer ours
                    current_values = read_properties(directory / PROPERTIES_FILE)
                    if is_ours(current_values):
                        changes = {**CLOSED, **changes}
                        remove = [*remove, "rcon.ip"]
                update_properties(directory, changes, remove=remove)
            except PermissionError as exc:
                raise ConflictError(
                    "server_files_in_use",
                    "server.properties is in use by another program: close it and retry.",
                ) from exc
        keys = f"{count} clé{'s' if count > 1 else ''}"
        self.servers.events.record(
            EventLevel.INFO,
            "server.properties_updated",
            f"Réglages du serveur « {server.name} » modifiés ({keys})",
            server,
        )
        self.servers.session.commit()
        return self.read(server_id)

    def _no_backup(self, server_id: str) -> AbstractContextManager[None]:
        return nullcontext() if self.backups is None else self.backups.exclusive(server_id)
