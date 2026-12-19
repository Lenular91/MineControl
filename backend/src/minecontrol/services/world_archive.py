"""Read a Java world ZIP, keeping only the same data as a map-only export."""

import gzip
import io
import os
import stat
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from minecontrol.core.paths import UnsafePathError, resolve_within, validate_component
from minecontrol.services.backup_archive import CHUNK, check_free_space
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.map_export import TERRAIN

DIMENSIONS = ("_nether", "_the_end")
MAX_FILES = 100_000
MAX_EXPANDED = 16 * 1024**3
MAX_LEVEL = 32 * 1024**2
MAX_DIRECTORY = 16 * 1024**2


def _invalid() -> RuleViolationError:
    return RuleViolationError("invalid_world_zip", "Expected one Java world in a safe ZIP.")


class _ZipReader(io.FileIO):
    """Bound the central directory read before ZipFile builds its list of entries."""

    def read(self, size: int | None = -1, /) -> bytes:
        # ZipFile also reads the small end record from its offset to EOF.
        if size is None or size < 0:
            size = max(0, os.fstat(self.fileno()).st_size - self.tell())
        if size > MAX_DIRECTORY:
            raise _invalid()
        data = super().read(size)
        if data is None:
            raise _invalid()
        return data


def check_level(path: Path) -> None:
    """Check gzip integrity and a bounded NBT root compound with a Data tag."""
    try:
        with gzip.open(path, "rb") as stream:
            prefix = stream.read(10)
            if prefix != b"\x0a\x00\x00\x0a\x00\x04Data":
                raise _invalid()
            size = len(prefix)
            while chunk := stream.read(CHUNK):
                size += len(chunk)
                if size > MAX_LEVEL:
                    raise _invalid()
            if size < len(prefix) + 2:
                raise _invalid()
    except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
        raise _invalid() from exc


@dataclass(frozen=True)
class Selection:
    entries: list[tuple[zipfile.ZipInfo, str]]
    ignored: int


def _select(archive: zipfile.ZipFile, *, paper: bool) -> Selection:
    if len(archive.filelist) > MAX_FILES:
        raise _invalid()
    files: dict[str, zipfile.ZipInfo] = {}
    seen: set[str] = set()
    levels: list[str] = []
    for item in archive.infolist():
        name = item.filename.removesuffix("/")
        parts = name.split("/")
        kind = stat.S_IFMT(item.external_attr >> 16)
        if (
            item.orig_filename != item.filename
            or kind not in {0, stat.S_IFREG, stat.S_IFDIR}
            or item.external_attr & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or item.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
            or item.flag_bits & 1
            or name.casefold() in seen
            or len(name) > 1024
        ):
            raise _invalid()
        for part in parts:
            validate_component(part)
        seen.add(name.casefold())
        if item.is_dir():
            continue
        files[name] = item
        if parts[-1] == "level.dat":
            levels.append(name.removesuffix("level.dat"))

    # Empty prefix for a ZIP made inside the world. MineControl includes the
    # folder, with optional sibling directories for Paper's separate dimensions.
    roots = [p for p in levels if not p.rstrip("/").lower().endswith(DIMENSIONS)]
    if len(roots) != 1:
        raise _invalid()
    main = roots[0]
    prefixes = {main: "main"}
    if main:
        for suffix in DIMENSIONS:
            prefixes[main[:-1] + suffix + "/"] = "main" + suffix
    if not set(levels).issubset(prefixes):
        raise _invalid()
    selected: list[tuple[zipfile.ZipInfo, str]] = []
    total = 0
    for name, item in files.items():
        for prefix, destination in prefixes.items():
            if not name.startswith(prefix):
                continue
            relative = name[len(prefix) :]
            if relative != "level.dat" and not TERRAIN.fullmatch(relative):
                continue
            if destination != "main" and not paper:
                raise RuleViolationError(
                    "world_requires_paper", "This world contains separate Paper dimensions."
                )
            total += item.file_size
            if total > MAX_EXPANDED or (relative == "level.dat" and item.file_size > MAX_LEVEL):
                raise _invalid()
            selected.append((item, f"{destination}/{relative}"))
            break
    return Selection(selected, len(files) - len(selected))


def unpack_world(package: Path, staging: Path, *, paper: bool) -> int:
    """Write to a fresh, private staging directory. Never use an archive member as a world name."""
    try:
        with _ZipReader(package, "rb") as stream, zipfile.ZipFile(stream) as archive:
            selected = _select(archive, paper=paper)
            check_free_space(staging, sum(item.file_size for item, _ in selected.entries))
            for item, relative in selected.entries:
                target = resolve_within(staging, relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, target.open("xb") as sink:
                    count = 0
                    while chunk := source.read(CHUNK):
                        count += len(chunk)
                        if count > item.file_size:
                            raise _invalid()
                        sink.write(chunk)
                    if count != item.file_size:
                        raise _invalid()
                if target.name == "level.dat":
                    check_level(target)
            return selected.ignored
    except (
        zipfile.BadZipFile,
        EOFError,
        zlib.error,
        NotImplementedError,
        UnsafePathError,
        UnicodeError,
        FileExistsError,
    ) as exc:
        raise _invalid() from exc
