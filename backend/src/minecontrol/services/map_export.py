"""Map-only ZIP. Copy known terrain files from a verified backup, never whole folders."""

import re
import threading
import zipfile
from collections.abc import Callable
from pathlib import Path

from minecontrol.core.paths import validate_component
from minecontrol.services.backup_archive import (
    CHUNK,
    PARTIAL_SUFFIX,
    BackupCancelledError,
    check_free_space,
)
from minecontrol.services.backup_restore import check_archive
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError
from minecontrol.services.server_properties import PROPERTIES_FILE, parse_entries

# Modern and legacy regions, oversized chunks, entities and points of interest.
_TERRAIN = re.compile(
    r"(?:(?:DIM-1|DIM1|dimensions/minecraft/(?:overworld|the_nether|the_end))/)?"
    r"(?:region|entities|poi)/(?:r\.-?\d+\.-?\d+\.mc[ar]|c\.-?\d+\.-?\d+\.mcc)"
)


def write_map(
    archive: Path,
    sha256: str,
    target: Path,
    cancel: threading.Event,
    progress: Callable[[int, int], None],
) -> None:
    entries = check_archive(archive, sha256)
    partial = target.with_name(target.name + PARTIAL_SUFFIX)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(archive) as source:
            config = source.getinfo(PROPERTIES_FILE)
            if config.file_size > 1024 * 1024:
                raise ConflictError("map_unavailable", "Unexpected properties file size.")
            level = dict(parse_entries(source.read(config))).get("level-name") or "world"
            try:
                validate_component(level)
            except ValueError as exc:
                raise ConflictError("map_unavailable", "Unsupported world folder.") from exc
            roots = {level, f"{level}_nether", f"{level}_the_end"}
            selected: list[zipfile.ZipInfo] = []
            for entry in entries:
                root, _, relative = entry.filename.partition("/")
                if root in roots and (relative == "level.dat" or _TERRAIN.fullmatch(relative)):
                    selected.append(entry)
            if not any(item.filename == f"{level}/level.dat" for item in selected):
                raise ConflictError("map_unavailable", "No generated world to share.")
            total = sum(item.file_size for item in selected)
            check_free_space(target.parent, total)
            done = 0
            with zipfile.ZipFile(partial, "w", allowZip64=True) as result:
                for item in selected:
                    with (
                        source.open(item) as reader,
                        result.open(item.filename, "w", force_zip64=True) as writer,
                    ):
                        while chunk := reader.read(CHUNK):
                            if cancel.is_set():
                                raise BackupCancelledError
                            writer.write(chunk)
                            done += len(chunk)
                            progress(done, total)
        rename_with_retry(partial, target)
    finally:
        partial.unlink(missing_ok=True)
