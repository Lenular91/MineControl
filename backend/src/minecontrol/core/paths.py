"""MineControl data directory layout and safe path resolution.

Every file operation on user data must go through :func:`resolve_within`, which
guarantees that the result stays inside an authorized directory, including on
Windows-specific tricks (drive letters, UNC and device paths, alternate data
streams, reserved device names, junctions).
"""

import re
from dataclasses import dataclass
from pathlib import Path


class UnsafePathError(ValueError):
    """A path is invalid on Windows or would escape its authorized directory."""


class DataDirectoryError(RuntimeError):
    """The data directory cannot be created or used."""


_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"{device}{n}" for device in ("COM", "LPT") for n in "123456789¹²³"}
)
# Characters forbidden in Windows file names, plus all control characters.
# ":" also blocks drive letters ("C:x") and NTFS alternate data streams ("f:s").
_FORBIDDEN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_SEPARATORS = re.compile(r"[\\/]")


def validate_component(name: str) -> str:
    """Validate a single file or directory name and return it unchanged."""
    if name in {"", ".", ".."}:
        raise UnsafePathError(f"invalid path component: {name!r}")
    if _FORBIDDEN_CHARS.search(name):
        raise UnsafePathError(f"forbidden character in name: {name!r}")
    if name[-1] in {".", " "}:
        raise UnsafePathError(f"name cannot end with a dot or a space: {name!r}")
    if name.split(".", 1)[0].rstrip(" ").upper() in _RESERVED_NAMES:
        raise UnsafePathError(f"reserved Windows device name: {name!r}")
    return name


def resolve_within(root: Path, relative: str) -> Path:
    """Resolve ``relative`` (``/`` or ``\\`` separated) strictly inside ``root``.

    Absolute paths and any ``..`` are refused up front; the final check on the
    fully resolved path also catches junctions and symlinks leading outside.
    """
    if relative[:1] in {"/", "\\"}:
        raise UnsafePathError(f"absolute paths are not allowed: {relative!r}")
    parts = [validate_component(part) for part in _SEPARATORS.split(relative)]

    base = root.resolve()
    candidate = base.joinpath(*parts).resolve()
    if not candidate.is_relative_to(base):
        raise UnsafePathError(f"path escapes its authorized directory: {relative!r}")
    return candidate


@dataclass(frozen=True, slots=True)
class DataLayout:
    """Directory structure of the MineControl data directory."""

    root: Path

    @property
    def database_dir(self) -> Path:
        return self.root / "database"

    @property
    def servers_dir(self) -> Path:
        return self.root / "servers"

    @property
    def backups_dir(self) -> Path:
        return self.root / "backups"

    @property
    def runtimes_dir(self) -> Path:
        """Java runtimes installed by MineControl."""
        return self.root / "runtimes"

    @property
    def modpacks_dir(self) -> Path:
        """The .mrpack each modpack server was made from (ADR 0025)."""
        return self.root / "modpacks"

    @property
    def cache_dir(self) -> Path:
        return self.root / "cache"

    @property
    def exports_dir(self) -> Path:
        """Servers exported to a file, until downloaded (ADR 0035); made on demand."""
        return self.cache_dir / "exports"

    @property
    def shares_dir(self) -> Path:
        """Mods prepared for the players, until downloaded (ADR 0037); made on demand."""
        return self.cache_dir / "shares"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    @property
    def database_file(self) -> Path:
        return self.database_dir / "minecontrol.db"

    @property
    def directories(self) -> tuple[Path, ...]:
        return (
            self.database_dir,
            self.servers_dir,
            self.backups_dir,
            self.runtimes_dir,
            self.modpacks_dir,
            self.cache_dir,
            self.logs_dir,
        )

    def ensure(self) -> None:
        """Create every directory of the layout (idempotent)."""
        try:
            for directory in self.directories:
                directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise DataDirectoryError(
                f"cannot create the MineControl data directory at {self.root}: {exc}"
            ) from exc

    def server_dir(self, server_id: str) -> Path:
        """Directory of one server, named by its immutable identifier."""
        return resolve_within(self.servers_dir, server_id)
