"""Updating the modpack of a server (ADR 0025).

The plan compares three states of each path: what the installed pack wrote
(``server_modpacks.contents``, with digests), what the new pack brings, and
what is on the disk now. A file is replaced or removed only if it is still
exactly as the pack wrote it; a file the user changed, deleted or added at a
path of the new pack is kept as it is and reported. A mod the user disabled
(``.jar.disabled``) is updated under that name, so it stays disabled.

The pack's ``server.properties`` is never written whole: only the keys whose
value changed between the old and the new pack are set (still without the
keys MineControl manages, nor the network ones).

A pack for another Minecraft version, or another loader, is refused: that
is not an update of the server, the worlds would be converted and the mods
would not load. A new version of the same loader is put in place before the
pack's files: Fabric's jars, or NeoForge's or Forge's installer run again
(it leaves the old build's libraries, unused). Nothing is written by the plan;
``apply_update`` downloads and checks every new file before any change, so
a failed download leaves the server as it was. A backup is made before
(``server_installs.py``).
"""

import hashlib
import shutil
import threading
import uuid
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import httpx2
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout, UnsafePathError, resolve_within
from minecontrol.db.models import Server, ServerModpack, ServerSoftware
from minecontrol.services.downloads import DownloadCancelledError
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.modpack_installs import (
    COPY_CHUNK,
    FREE_SPACE_MARGIN,
    NETWORK_KEYS,
    ModpackUploads,
    PackProgress,
    UploadSource,
    download_pack_file,
    extract_entry,
    kept_pack,
    put_file,
    writable_target,
)
from minecontrol.services.modpacks import Modpack, PackFile, loader_name, read_modpack
from minecontrol.services.server_properties import (
    PROPERTIES_FILE,
    is_managed,
    parse_entries,
    update_properties,
)

DISABLED_SUFFIX = ".disabled"  # the Mods tab's disabled jars
MAX_PROPERTIES_BYTES = 1024 * 1024


class ChangeKind(StrEnum):
    ADD = "add"
    UPDATE = "update"
    REMOVE = "remove"


class KeptReason(StrEnum):
    MODIFIED = "modified"  # changed by the user since the pack wrote it
    DELETED = "deleted"  # removed by the user; the new pack changes it
    YOURS = "yours"  # the user's own file, at a path of the new pack


@dataclass(frozen=True, slots=True)
class Change:
    path: str
    kind: ChangeKind
    override: bool  # one of the pack's own files (settings...), not a download
    target: str  # the path really written or removed (``.disabled`` kept)


@dataclass(frozen=True, slots=True)
class Kept:
    path: str
    reason: KeptReason


@dataclass(frozen=True, slots=True)
class UpdatePlan:
    name: str
    version_from: str
    version_to: str
    loader_from: str
    loader_to: str
    changes: list[Change] = field(default_factory=list)
    kept: list[Kept] = field(default_factory=list)
    settings: dict[str, str] = field(default_factory=dict)  # server.properties keys set
    download_bytes: int = 0
    contents: dict[str, object] = field(default_factory=dict)  # recorded once applied


def sha512_of(path: Path) -> str:
    digest = hashlib.sha512()
    with path.open("rb") as file:
        while chunk := file.read(COPY_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _entry_sha512(archive: zipfile.ZipFile, entry: str) -> str:
    digest = hashlib.sha512()
    with archive.open(entry) as source:
        while chunk := source.read(COPY_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def pack_settings(archive_path: Path | None, pack: Modpack | None) -> dict[str, str]:
    """The settings a pack gives in its server.properties, as MineControl takes them."""
    if archive_path is None or pack is None:
        return {}
    entry = next(
        (entry for target, entry in pack.overrides.items() if target.casefold() == PROPERTIES_FILE),
        None,
    )
    if entry is None:
        return {}
    with zipfile.ZipFile(archive_path) as archive:
        info = archive.getinfo(entry)
        if info.file_size > MAX_PROPERTIES_BYTES:
            return {}
        raw = archive.read(info)
    return {
        key: value
        for key, value in parse_entries(raw)
        if not is_managed(key) and key not in NETWORK_KEYS
    }


def _old_entries(contents: dict[str, object]) -> dict[str, tuple[str, str, bool]]:
    """casefold path -> (path, sha512, override) of what the installed pack wrote."""
    found: dict[str, tuple[str, str, bool]] = {}
    for key, override in (("files", False), ("overrides", True)):
        items = contents.get(key, [])
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            path, digest = item.get("path"), item.get("sha512")
            if isinstance(path, str) and isinstance(digest, str):
                found[path.casefold()] = (path, digest, override)
    return found


def _on_disk(directory: Path, path: str) -> tuple[str, str | None]:
    """(the path really there, its sha512); a disabled jar counts as the jar."""
    for candidate in (path, f"{path}{DISABLED_SUFFIX}"):
        try:
            target = resolve_within(directory, candidate)
        except UnsafePathError:
            continue
        if target.is_file():
            return candidate, sha512_of(target)
    return path, None


def plan_update(
    directory: Path,
    contents: dict[str, object],
    loader_from: str,
    version_from: str,
    old_archive: Path | None,
    new_pack: Modpack,
    new_archive: Path,
    *,
    minecraft_version: str,
    software: ServerSoftware,
) -> UpdatePlan:
    """What updating to ``new_pack`` would change; nothing is written. The pack
    keeps the server's Minecraft version and loader (its loader's version may
    change)."""
    if new_pack.minecraft != minecraft_version:
        raise RuleViolationError(
            "modpack_minecraft_change",
            f"This version of the modpack is for Minecraft {new_pack.minecraft}, "
            f"the server runs {minecraft_version}: create a new server for it.",
        )
    if new_pack.software is not software:
        raise RuleViolationError(
            "modpack_loader_change",
            f"This version of the modpack runs on {loader_name(new_pack.software)}, "
            f"the server on {loader_name(software)}: create a new server for it.",
        )
    old = _old_entries(contents)
    old.pop(PROPERTIES_FILE, None)
    new: dict[str, tuple[str, str, bool, PackFile | None]] = {}
    for file in new_pack.files:
        new[file.path.casefold()] = (file.path, file.sha512, False, file)
    with zipfile.ZipFile(new_archive) as archive:
        for target, entry in new_pack.overrides.items():
            if target.casefold() == PROPERTIES_FILE:
                continue
            new[target.casefold()] = (target, _entry_sha512(archive, entry), True, None)

    changes: list[Change] = []
    kept: list[Kept] = []
    download_bytes = 0
    for key in sorted(set(old) | set(new)):
        before, after = old.get(key), new.get(key)
        path = after[0] if after is not None else old[key][0]
        actual, on_disk = _on_disk(directory, path)
        decision = _decide(
            before[1] if before is not None else None,
            after[1] if after is not None else None,
            on_disk,
        )
        if isinstance(decision, KeptReason):
            kept.append(Kept(path, decision))
        elif decision is not None:
            override = after[2] if after is not None else old[key][2]
            changes.append(Change(path, decision, override, actual))
            download = after[3] if after is not None else None
            if decision is not ChangeKind.REMOVE and download is not None:
                download_bytes += download.size

    old_settings = pack_settings(old_archive, _read_or_none(old_archive))
    new_settings = pack_settings(new_archive, new_pack)
    settings = {key: value for key, value in new_settings.items() if old_settings.get(key) != value}
    recorded = {
        "files": [
            {"path": path, "sha512": digest, "size": file.size}
            for path, digest, override, file in new.values()
            if not override and file is not None
        ],
        "overrides": [
            {"path": path, "sha512": digest}
            for path, digest, override, _file in new.values()
            if override
        ],
    }
    return UpdatePlan(
        name=new_pack.name,
        version_from=version_from,
        version_to=new_pack.version,
        loader_from=loader_from,
        loader_to=new_pack.loader_version,
        changes=changes,
        kept=kept,
        settings=settings,
        download_bytes=download_bytes,
        contents=recorded,
    )


def check_same_pack(modpack: ServerModpack, source: UploadSource) -> None:
    """A pack from Modrinth's catalogue updates only the same Modrinth project."""
    if (
        modpack.project_id is not None
        and source.project_id is not None
        and modpack.project_id != source.project_id
    ):
        raise RuleViolationError(
            "modpack_other_pack", "This is another modpack: create a new server for it."
        )


def _decide(
    before: str | None, after: str | None, on_disk: str | None
) -> ChangeKind | KeptReason | None:
    """What to do with one path, from the sha512 the old pack wrote, the new
    pack's and the file's now (None: absent)."""
    if after is None:  # the new pack drops it
        if on_disk is None:
            return None
        return ChangeKind.REMOVE if on_disk == before else KeptReason.MODIFIED
    if on_disk == after:
        return None  # already as the new pack has it
    if before is None:  # new in the pack
        return ChangeKind.ADD if on_disk is None else KeptReason.YOURS
    if after == before:
        return None  # unchanged by the pack: the user's state stays
    if on_disk is None:
        return KeptReason.DELETED
    return ChangeKind.UPDATE if on_disk == before else KeptReason.MODIFIED


def _read_or_none(path: Path | None) -> Modpack | None:
    if path is None or not path.is_file():
        return None
    try:
        return read_modpack(path)
    except RuleViolationError:
        return None


def apply_update(
    client: httpx2.Client,
    plan: UpdatePlan,
    new_pack: Modpack,
    new_archive: Path,
    directory: Path,
    *,
    progress: PackProgress | None = None,
    cancel: threading.Event | None = None,
    before_changes: Callable[[], None] | None = None,
    disk_free: Callable[[Path], int] | None = None,
) -> None:
    """Download and check every new file, then change the server's folder.

    ``before_changes`` runs once everything is ready, before the first change
    (the new loader goes there: Fabric's jars, or NeoForge's or Forge's
    installer run again).
    """
    stop = cancel or threading.Event()
    files = {file.path.casefold(): file for file in new_pack.files}
    free = (disk_free or (lambda path: shutil.disk_usage(path).free))(directory)
    if free < plan.download_bytes + FREE_SPACE_MARGIN:
        raise RuleViolationError(
            "not_enough_space", "Not enough free disk space to update this modpack."
        )
    staged: list[tuple[Path, Change]] = []
    try:
        done = 0
        with zipfile.ZipFile(new_archive) as archive:
            for change in plan.changes:
                if change.kind is ChangeKind.REMOVE:
                    continue
                if stop.is_set():
                    raise DownloadCancelledError
                part = directory / f".{uuid.uuid4().hex}.part"  # cleaned by recover()
                staged.append((part, change))
                if change.override:
                    extract_entry(
                        archive, new_pack.overrides[_original(new_pack, change.path)], part
                    )
                    continue
                file = files[change.path.casefold()]

                def report(received: int, _size: int, before: int = done) -> None:
                    if progress is not None:
                        progress.downloading(before + received, plan.download_bytes)

                download_pack_file(client, file, part, report, stop)
                done += file.size
        if before_changes is not None:
            before_changes()
        if progress is not None:
            progress.extracting(0, len(plan.changes))
        for part, change in staged:
            put_file(part, writable_target(directory, change.target))
        for change in plan.changes:
            if change.kind is ChangeKind.REMOVE:
                try:
                    resolve_within(directory, change.target).unlink(missing_ok=True)
                except PermissionError as exc:
                    raise ConflictError(
                        "server_files_in_use",
                        "The server files are in use: stop the server first.",
                    ) from exc
        if plan.settings:
            update_properties(directory, plan.settings)
    finally:
        for part, _change in staged:
            part.unlink(missing_ok=True)


def _original(pack: Modpack, path: str) -> str:
    return next(target for target in pack.overrides if target.casefold() == path.casefold())


def server_modpack(session: Session, server_id: str) -> ServerModpack:
    """The pack a server was made from; a server without one has none to update."""
    modpack = session.get(ServerModpack, server_id)
    if modpack is None:
        raise NotFoundError("server_has_no_modpack", "This server was not made from a modpack.")
    return modpack


def plan_for_server(
    session: Session, layout: DataLayout, server: Server, uploads: ModpackUploads, upload_id: str
) -> tuple[UpdatePlan, Modpack]:
    """What updating ``server`` to a received pack would change."""
    modpack = server_modpack(session, server.id)
    if modpack.applied_at is None:
        raise ConflictError(
            "modpack_not_installed", "Install the server first: its modpack is not on it yet."
        )
    archive = uploads.existing(upload_id)
    check_same_pack(modpack, uploads.source(upload_id))
    pack = read_modpack(archive)
    kept = kept_pack(layout, server.id)
    plan = plan_update(
        layout.server_dir(server.id),
        dict(modpack.contents),
        modpack.loader_version,
        modpack.version,
        kept if kept.is_file() else None,
        pack,
        archive,
        minecraft_version=server.minecraft_version,
        software=server.software,
    )
    return plan, pack
