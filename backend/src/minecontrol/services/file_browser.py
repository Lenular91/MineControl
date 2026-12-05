"""Browsing a server's folder: list a directory, read a text file, download a file (ADR 0019).

Every path comes from the interface as ``/``-separated names relative to the
server folder ("" is the folder itself). Each name is checked on its own
(no ``..``, drive, stream or reserved Windows name), no link or junction is
ever followed, even one pointing inside the folder, and the resolved path must
still be inside the folder.
"""

import os
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from minecontrol.core.paths import UnsafePathError, resolve_within, validate_component
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError

MAX_PATH_LENGTH = 1000
MAX_ENTRIES = 2000
MAX_TEXT_BYTES = 1024 * 1024
# Files shown as text: settings, lists, logs, scripts. Others can be downloaded.
TEXT_SUFFIXES = frozenset(
    {
        ".properties", ".txt", ".json", ".json5", ".yml", ".yaml", ".toml", ".cfg",
        ".conf", ".config", ".ini", ".log", ".md", ".csv", ".xml", ".mcmeta", ".lang",
        ".sk", ".js", ".ts", ".sh", ".bat", ".cmd", ".ps1", ".html", ".css", ".snbt",
        ".mcfunction", ".secret",
    }
)  # fmt: skip


class EntryKind(StrEnum):
    DIRECTORY = "directory"
    FILE = "file"
    LINK = "link"  # symbolic link or junction: shown, never followed


class TextEncoding(StrEnum):
    UTF8 = "utf-8"
    UTF8_BOM = "utf-8-sig"
    LATIN1 = "latin-1"  # older versions wrote some files this way


@dataclass(frozen=True, slots=True)
class FileEntry:
    name: str
    path: str
    kind: EntryKind
    size: int | None
    modified: datetime | None
    text: bool


@dataclass(frozen=True, slots=True)
class DirectoryListing:
    path: str
    entries: list[FileEntry]
    truncated: bool


@dataclass(frozen=True, slots=True)
class TextFile:
    path: str
    content: str  # line endings as "\n"
    size: int
    modified: datetime
    encoding: TextEncoding
    crlf: bool
    version: str  # changes whenever the file does: checked before writing


def is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def is_text_name(name: str) -> bool:
    return Path(name).suffix.casefold() in TEXT_SUFFIXES


def _invalid(message: str) -> RuleViolationError:
    return RuleViolationError("invalid_path", message)


def split_path(relative: str) -> list[str]:
    """The checked names of a ``/``-separated relative path; [] for the folder itself."""
    if len(relative) > MAX_PATH_LENGTH:
        raise _invalid(f"A path has at most {MAX_PATH_LENGTH} characters.")
    if relative == "":
        return []
    if relative.startswith("/") or relative.endswith("/"):
        raise _invalid("A path is relative to the server folder, without leading or trailing /.")
    parts = relative.split("/")
    try:
        for part in parts:
            validate_component(part)  # also refuses "\\", ":" (drives, streams), "..", devices
    except UnsafePathError as exc:
        raise _invalid(str(exc)) from exc
    return parts


def locate(server_dir: Path, relative: str) -> Path:
    """The path inside ``server_dir``; no link on the way, nothing outside."""
    if not server_dir.is_dir():
        raise RuleViolationError("server_not_installed", "This server's files are not installed.")
    parts = split_path(relative)
    current = server_dir
    for part in parts:
        current = current / part
        if is_link(current):
            raise RuleViolationError(
                "link_not_followed",
                f"{relative} goes through a link: MineControl does not follow it.",
            )
    if parts:
        try:
            resolve_within(server_dir, "/".join(parts))  # a last check, on the resolved path
        except UnsafePathError as exc:
            raise _invalid(str(exc)) from exc
    return current


def _not_found(relative: str) -> NotFoundError:
    return NotFoundError("file_not_found", f"{relative or 'The server folder'} does not exist.")


def _in_use(relative: str) -> ConflictError:
    return ConflictError(
        "server_files_in_use", f"{relative} is in use by another program (or the server): retry."
    )


def _modified(timestamp: float) -> datetime:
    return datetime.fromtimestamp(timestamp, UTC)


def _entry(directory: str, item: os.DirEntry[str]) -> FileEntry | None:
    path = f"{directory}/{item.name}" if directory else item.name
    try:
        if item.is_symlink() or item.is_junction():
            return FileEntry(item.name, path, EntryKind.LINK, None, None, False)
        stat = item.stat(follow_symlinks=False)
        if item.is_dir(follow_symlinks=False):
            return FileEntry(
                item.name, path, EntryKind.DIRECTORY, None, _modified(stat.st_mtime), False
            )
        return FileEntry(
            item.name,
            path,
            EntryKind.FILE,
            stat.st_size,
            _modified(stat.st_mtime),
            is_text_name(item.name),
        )
    except FileNotFoundError:
        return None  # gone since the listing


def list_directory(server_dir: Path, relative: str) -> DirectoryListing:
    """Folders first, then files, by name (case ignored); at most MAX_ENTRIES."""
    directory = locate(server_dir, relative)
    if not directory.exists():
        raise _not_found(relative)
    if not directory.is_dir():
        raise RuleViolationError("not_a_directory", f"{relative} is a file, not a folder.")
    try:
        with os.scandir(directory) as items:
            entries = [entry for item in items if (entry := _entry(relative, item)) is not None]
    except PermissionError as exc:
        raise _in_use(relative) from exc
    entries.sort(key=lambda entry: (entry.kind is not EntryKind.DIRECTORY, entry.name.casefold()))
    return DirectoryListing(relative, entries[:MAX_ENTRIES], len(entries) > MAX_ENTRIES)


def regular_file(server_dir: Path, relative: str) -> Path:
    """An existing file (not a folder, not a link) inside the server folder."""
    if relative == "":
        raise RuleViolationError("not_a_file", "The server folder is not a file.")
    path = locate(server_dir, relative)
    if not path.exists():
        raise _not_found(relative)
    if not path.is_file():
        raise RuleViolationError("not_a_file", f"{relative} is a folder, not a file.")
    return path


def readable_file(server_dir: Path, relative: str) -> Path:
    """A regular file that can be read now: checked before streaming a download,
    which could not report an error once started."""
    path = regular_file(server_dir, relative)
    try:
        with path.open("rb") as file:
            file.read(1)
    except PermissionError as exc:
        raise _in_use(relative) from exc
    except FileNotFoundError as exc:
        raise _not_found(relative) from exc
    return path


def file_version(size: int, modified_ns: int) -> str:
    return f"{modified_ns}-{size}"


def decode_text(raw: bytes, relative: str) -> tuple[str, TextEncoding]:
    if b"\x00" in raw:
        raise RuleViolationError("file_not_text", f"{relative} is not a text file.")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="strict"), TextEncoding.UTF8_BOM
    try:
        return raw.decode("utf-8"), TextEncoding.UTF8
    except UnicodeDecodeError:
        return raw.decode("latin-1"), TextEncoding.LATIN1


def read_text(server_dir: Path, relative: str) -> TextFile:
    """A text file of at most MAX_TEXT_BYTES, with how to write it back the same way."""
    path = regular_file(server_dir, relative)
    try:
        with path.open("rb") as file:
            stat = os.fstat(file.fileno())
            if stat.st_size > MAX_TEXT_BYTES:
                raise RuleViolationError(
                    "file_too_large",
                    f"{relative} is larger than {MAX_TEXT_BYTES // 1024} KiB: download it instead.",
                )
            raw = file.read(MAX_TEXT_BYTES + 1)
    except PermissionError as exc:
        raise _in_use(relative) from exc
    except FileNotFoundError as exc:
        raise _not_found(relative) from exc
    try:
        text, encoding = decode_text(raw, relative)
    except UnicodeDecodeError as exc:
        raise RuleViolationError("file_not_text", f"{relative} is not a text file.") from exc
    return TextFile(
        path=relative,
        content=text.replace("\r\n", "\n"),
        size=len(raw),
        modified=_modified(stat.st_mtime),
        encoding=encoding,
        crlf="\r\n" in text,
        version=file_version(stat.st_size, stat.st_mtime_ns),
    )
