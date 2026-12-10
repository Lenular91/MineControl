"""The mods to give the players of a modded server (ADR 0037).

- Every enabled jar of ``mods/`` is recognised on Modrinth by its sha512, in
  one request; what Modrinth says of each project's client side decides
  whether the players need it. A jar Modrinth does not know is joined to the
  files as it is.
- A server made from a modpack adds the pack's files the server does not use
  (the players' mods), and the pack's own files for the players.
- Without Modrinth nothing is left out: every jar is offered, joined as it is.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import zipfile
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import httpx2
from pydantic import BaseModel, ConfigDict, ValidationError

from minecontrol.core.paths import DataLayout, UnsafePathError, validate_component
from minecontrol.db.models import ServerSoftware
from minecontrol.db.types import utc_now
from minecontrol.services.downloads import ExpectedFile, download_verified
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
    UnavailableError,
)
from minecontrol.services.forge_mods import FORGE_MODS
from minecontrol.services.modpacks import (
    DOWNLOAD_HOSTS,
    INDEX_FILE,
    MAX_NAME_LENGTH,
    PACK_HOSTS,
    PlayersPack,
    players_files,
    read_modpack,
)
from minecontrol.services.mods import FABRIC_MODS
from minecontrol.services.neoforge_mods import NEOFORGE_MODS
from minecontrol.services.plugin_catalog import (
    MODRINTH_API,
    PROJECT_ID,
    PlayersSide,
    players_side,
)
from minecontrol.services.plugins import AddonKind, PluginInfo, list_plugins
from minecontrol.services.remote import RemoteJson

logger = logging.getLogger(__name__)

MOD_KINDS: Mapping[ServerSoftware, AddonKind] = {
    ServerSoftware.FABRIC: FABRIC_MODS,
    ServerSoftware.NEOFORGE: NEOFORGE_MODS,
    ServerSoftware.FORGE: FORGE_MODS,
}
_CHUNK = 1024 * 1024


class ShareSource(StrEnum):
    MODRINTH = "modrinth"  # a jar of the server, found on Modrinth: a link
    BY_HAND = "by_hand"  # a jar of the server Modrinth does not know: joined
    PACK = "pack"  # a players' file of the server's modpack: a link


@dataclass(frozen=True, slots=True)
class ShareItem:
    file_name: str
    name: str
    size: int
    sha1: str
    sha512: str
    url: str | None  # None: the jar is joined to the files (BY_HAND)
    source: ShareSource
    side: PlayersSide
    included: bool  # checked by default
    locked: bool  # every player needs it: cannot be unchecked


@dataclass(frozen=True, slots=True)
class ShareView:
    minecraft: str
    software: ServerSoftware
    loader_version: str
    modrinth_reachable: bool
    items: list[ShareItem]  # included first, then by name
    overrides_bytes: int  # the modpack's own files for the players
    pack: PlayersPack | None = None  # the modpack's players' side, if any
    pack_path: Path | None = None  # the kept .mrpack the overrides are read from


class _Hashes(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sha1: str
    sha512: str


class _VersionFile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hashes: _Hashes
    url: str


class _Version(BaseModel):
    model_config = ConfigDict(extra="ignore")

    project_id: str
    files: list[_VersionFile]


class _Project(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    title: str
    client_side: str | None = None
    server_side: str | None = None


@dataclass(frozen=True, slots=True)
class _Found:
    url: str
    name: str
    side: PlayersSide


def _digests(path: Path) -> tuple[str, str]:
    sha1 = hashlib.sha1(usedforsecurity=False)
    sha512 = hashlib.sha512()
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK):
            sha1.update(chunk)
            sha512.update(chunk)
    return sha1.hexdigest(), sha512.hexdigest()


def _trusted(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and (parts.hostname or "").casefold() in PACK_HOSTS


def _lookup(remote: RemoteJson, digests: list[str]) -> dict[str, _Found]:
    """sha512 -> what Modrinth knows of that file; raise UnavailableError."""
    if not digests:
        return {}
    raw = remote.post(f"{MODRINTH_API}/version_files", {"hashes": digests, "algorithm": "sha512"})
    versions: dict[str, tuple[str, str]] = {}  # sha512 -> (project, url)
    for digest, item in (raw if isinstance(raw, dict) else {}).items():
        try:
            version = _Version.model_validate(item)
        except ValidationError:
            continue
        file = next((f for f in version.files if f.hashes.sha512.lower() == digest), None)
        if file is not None and _trusted(file.url) and PROJECT_ID.fullmatch(version.project_id):
            versions[digest] = (version.project_id, file.url)
    ids = sorted({project for project, _ in versions.values()})
    projects: dict[str, _Project] = {}
    if ids:
        missing = NotFoundError("mod_project_not_found", "No such Modrinth project.")
        listed = remote.fetch(
            f"{MODRINTH_API}/projects?{urlencode({'ids': json.dumps(ids)})}", missing=missing
        )
        for item in listed if isinstance(listed, list) else []:
            try:
                project = _Project.model_validate(item)
            except ValidationError:
                continue
            projects[project.id] = project
    found: dict[str, _Found] = {}
    for digest, (project_id, url) in versions.items():
        known = projects.get(project_id)
        if known is None:
            found[digest] = _Found(url, project_id, PlayersSide.UNKNOWN)
        else:
            side = players_side(known.client_side, known.server_side)
            found[digest] = _Found(url, known.title, side)
    return found


def _choice(side: PlayersSide) -> tuple[bool, bool]:
    """(included, locked) for what a mod asks of the players."""
    if side is PlayersSide.SERVER_ONLY:
        return False, False
    if side in {PlayersSide.REQUIRED, PlayersSide.PLAYERS_FIRST}:
        return True, True
    return True, False


def _by_hand(mod: PluginInfo, size: int, sha1: str, sha512: str) -> ShareItem:
    side = PlayersSide.SERVER_ONLY if mod.server_only else PlayersSide.UNKNOWN
    included, locked = _choice(side)
    return ShareItem(
        file_name=mod.file_name,
        name=mod.name or mod.file_name,
        size=size,
        sha1=sha1,
        sha512=sha512,
        url=None,
        source=ShareSource.BY_HAND,
        side=side,
        included=included,
        locked=locked,
    )


def share_view(
    server_dir: Path,
    software: ServerSoftware,
    *,
    minecraft: str,
    loader_version: str,
    remote: RemoteJson,
    pack: Path | None,
) -> ShareView:
    """What the players of this server need, as the share dialog offers it."""
    kind = MOD_KINDS[software]
    jars: list[tuple[PluginInfo, int, str, str]] = []
    for mod in list_plugins(server_dir, kind):
        if not mod.enabled:
            continue
        try:
            sha1, sha512 = _digests(server_dir / kind.folder / mod.file_name)
        except OSError:
            continue  # gone or held since the listing
        jars.append((mod, mod.size, sha1, sha512))

    reachable = True
    try:
        found = _lookup(remote, [sha512 for _, _, _, sha512 in jars])
    except UnavailableError:
        logger.info("Modrinth unreachable: every mod is offered as it is")
        reachable, found = False, {}

    items: list[ShareItem] = []
    for mod, size, sha1, sha512 in jars:
        known = found.get(sha512)
        if known is None:
            items.append(_by_hand(mod, size, sha1, sha512))
            continue
        included, locked = _choice(known.side)
        items.append(
            ShareItem(
                file_name=mod.file_name,
                name=known.name,
                size=size,
                sha1=sha1,
                sha512=sha512,
                url=known.url,
                source=ShareSource.MODRINTH,
                side=known.side,
                included=included,
                locked=locked,
            )
        )

    players = players_files(pack) if pack is not None and pack.is_file() else None
    overrides_bytes = 0
    if pack is not None and players is not None:
        on_server = {item.file_name.casefold() for item in items}
        for file in players.files:
            name = file.path.rsplit("/", 1)[-1]
            url = next((url for url in file.urls if _trusted(url)), None)
            if not file.path.casefold().startswith("mods/") or url is None:
                continue
            if name.casefold() in on_server:
                continue
            on_server.add(name.casefold())
            optional = file.path in players.optional
            side = PlayersSide.OPTIONAL if optional else PlayersSide.PLAYERS_FIRST
            included, locked = _choice(side)
            items.append(
                ShareItem(
                    file_name=name,
                    name=name.removesuffix(".jar"),
                    size=file.size,
                    sha1=file.sha1,
                    sha512=file.sha512,
                    url=url,
                    source=ShareSource.PACK,
                    side=side,
                    included=included,
                    locked=locked and reachable,
                )
            )
        overrides_bytes = _overrides_size(pack, players)

    items.sort(key=lambda item: (not item.included, item.name.casefold()))
    return ShareView(
        minecraft=minecraft,
        software=software,
        loader_version=loader_version,
        modrinth_reachable=reachable,
        items=items,
        overrides_bytes=overrides_bytes,
        pack=players,
        pack_path=pack if players is not None else None,
    )


def _overrides_size(pack: Path, players: PlayersPack) -> int:
    with zipfile.ZipFile(pack) as archive:
        return sum(archive.getinfo(entry).file_size for entry in players.overrides.values())


# ----------------------------------------------------------------- the files

KEPT_FOR = timedelta(hours=24)
PARTIAL = ".partial"
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

# The loader's key in a pack's ``dependencies`` (Modrinth's format).
DEPENDENCY_KEYS: Mapping[ServerSoftware, str] = {
    ServerSoftware.FABRIC: "fabric-loader",
    ServerSoftware.NEOFORGE: "neoforge",
    ServerSoftware.FORGE: "forge",
}
INSTALLERS: Mapping[ServerSoftware, tuple[str, str]] = {
    ServerSoftware.FABRIC: ("Fabric", "https://fabricmc.net/use/installer/"),
    ServerSoftware.NEOFORGE: ("NeoForge", "https://neoforged.net/"),
    ServerSoftware.FORGE: ("Forge", "https://files.minecraftforge.net/"),
}


class ShareFormat(StrEnum):
    MRPACK = "mrpack"  # for launchers that import modpacks
    ZIP = "zip"  # for the official launcher


class SharePhase(StrEnum):
    PREPARING = "preparing"
    DONE = "done"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ShareJob:
    server_id: str
    format: ShareFormat
    phase: SharePhase
    done_bytes: int
    total_bytes: int
    file_name: str | None  # offered to the browser once done
    error_code: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None = None

    @property
    def finished(self) -> bool:
        return self.phase in {SharePhase.DONE, SharePhase.FAILED}


Download = Callable[[ShareItem, Path], None]
Progress = Callable[[int], None]  # bytes written since the last call


def share_name(server_name: str, format: ShareFormat) -> str:
    """``<name>-mods.mrpack`` or ``.zip``, valid as a Windows file name."""
    name = _FORBIDDEN.sub("-", server_name).strip(" .") or "serveur"
    return f"{name}-mods.{format.value}"


def readme_text(view: ShareView) -> str:
    """The LISEZMOI.txt of the .zip, for players of the official launcher."""
    loader, url = INSTALLERS[view.software]
    return "\n".join(
        [
            "Mods du serveur — à installer dans votre jeu",
            "",
            f"Ce serveur utilise Minecraft {view.minecraft} avec {loader} {view.loader_version}.",
            "",
            f"1. Installez {loader} {view.loader_version} pour Minecraft {view.minecraft}",
            f"   avec l'installateur officiel : {url}",
            "   (choisissez « Client » si l'installateur le demande).",
            f"2. Lancez une fois le jeu avec le profil {loader} depuis le launcher, puis",
            "   quittez-le.",
            "3. Copiez le dossier « mods » de ce fichier (et les autres dossiers, s'il y",
            "   en a) dans %APPDATA%\\.minecraft, en remplaçant les fichiers existants.",
            f"4. Relancez le jeu avec le profil {loader} et rejoignez le serveur.",
            "",
            "Gardez les mêmes versions que le serveur : un mod d'une autre version peut",
            "vous empêcher de vous connecter.",
            "",
        ]
    )


def _entry_name(file_name: str) -> str:
    try:
        return validate_component(file_name)
    except UnsafePathError:
        raise RuleViolationError(
            "share_invalid", f"A mod has an unusable file name: {file_name!r}."
        ) from None


def _copy_into(archive: zipfile.ZipFile, source: Path, name: str, progress: Progress) -> None:
    with source.open("rb") as stream, archive.open(name, "w", force_zip64=True) as target:
        while chunk := stream.read(_CHUNK):
            target.write(chunk)
            progress(len(chunk))


def _write_overrides(
    archive: zipfile.ZipFile, view: ShareView, prefix: str, progress: Progress
) -> None:
    if view.pack is None or view.pack_path is None:
        return
    with zipfile.ZipFile(view.pack_path) as pack:
        for target, entry in sorted(view.pack.overrides.items()):
            with pack.open(entry) as stream, archive.open(prefix + target, "w") as out:
                while chunk := stream.read(_CHUNK):
                    out.write(chunk)
                    progress(len(chunk))


def write_mrpack(
    view: ShareView,
    items: list[ShareItem],
    server_name: str,
    server_dir: Path,
    target: Path,
    progress: Progress,
) -> None:
    """The players' pack: links to Modrinth, unknown jars joined in overrides."""
    kind = MOD_KINDS[view.software]
    files = [
        {
            "path": f"mods/{_entry_name(item.file_name)}",
            "hashes": {"sha1": item.sha1, "sha512": item.sha512},
            "env": {
                "client": "optional" if item.side is PlayersSide.OPTIONAL else "required",
                "server": "unsupported",
            },
            "downloads": [item.url],
            "fileSize": item.size,
        }
        for item in items
        if item.url is not None
    ]
    index = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": date.today().isoformat(),
        "name": f"{server_name} — mods des joueurs"[:MAX_NAME_LENGTH],
        "summary": "Les mods du serveur, préparés par MineControl.",
        "files": files,
        "dependencies": {
            "minecraft": view.minecraft,
            DEPENDENCY_KEYS[view.software]: view.loader_version,
        },
    }
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(INDEX_FILE, json.dumps(index, ensure_ascii=False, indent=2))
        for item in items:
            if item.url is None:
                name = _entry_name(item.file_name)
                _copy_into(
                    archive, server_dir / kind.folder / name, f"overrides/mods/{name}", progress
                )
            else:
                progress(item.size)
        _write_overrides(archive, view, "overrides/", progress)


def write_zip(
    view: ShareView,
    items: list[ShareItem],
    server_dir: Path,
    target: Path,
    download: Download,
    progress: Progress,
) -> None:
    """The mods themselves and a LISEZMOI.txt, for the official launcher."""
    kind = MOD_KINDS[view.software]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("LISEZMOI.txt", readme_text(view).replace("\n", "\r\n"))
        for item in items:
            name = _entry_name(item.file_name)
            if item.source is not ShareSource.PACK:
                _copy_into(archive, server_dir / kind.folder / name, f"mods/{name}", progress)
                continue
            fetched = target.with_name(f"{target.name}.{item.sha1}{PARTIAL}")
            try:
                download(item, fetched)
                _copy_into(archive, fetched, f"mods/{name}", lambda _: None)
                progress(item.size)
            finally:
                fetched.unlink(missing_ok=True)
        _write_overrides(archive, view, "", progress)


class ModSharer:
    """Prepares the players' files in ``cache/shares/``, one server at a time."""

    def __init__(
        self,
        layout: DataLayout,
        *,
        client: httpx2.Client | None = None,
        download: Download | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._stop = threading.Event()  # downloads stop when MineControl closes
        if download is None:
            if client is None:
                raise ValueError("ModSharer needs an HTTP client or a download function")
            download = _verified(client, self._stop)
        self.layout = layout
        self.download = download
        self.clock = clock
        self._executor = ThreadPoolExecutor(1, thread_name_prefix="share")
        self._lock = threading.RLock()
        self._jobs: dict[str, ShareJob] = {}

    # ------------------------------------------------------------------ public

    def start(
        self,
        server_id: str,
        server_name: str,
        server_dir: Path,
        view: ShareView,
        format: ShareFormat,
        excluded: set[str],
    ) -> ShareJob:
        """Prepare ``format`` with the included mods, less ``excluded`` (file names)."""
        self.cleanup()
        left_out = {name.casefold() for name in excluded}
        locked = [
            item.file_name
            for item in view.items
            if item.locked and item.file_name.casefold() in left_out
        ]
        if locked:
            raise RuleViolationError(
                "share_locked_mod", f"Every player needs {locked[0]}: it cannot be left out."
            )
        items = [
            item
            for item in view.items
            if item.included and item.file_name.casefold() not in left_out
        ]
        total = view.overrides_bytes + sum(item.size for item in items)
        with self._lock:
            current = self._jobs.get(server_id)
            if current is not None and not current.finished:
                raise ConflictError("share_running", "The mods of this server are being prepared.")
            self._remove_files(server_id)
            job = ShareJob(
                server_id=server_id,
                format=format,
                phase=SharePhase.PREPARING,
                done_bytes=0,
                total_bytes=total,
                file_name=None,
                error_code=None,
                error_message=None,
                started_at=self.clock(),
            )
            self._jobs[server_id] = job
        self._executor.submit(self._run, job, server_name, server_dir, view, items)
        return job

    def job(self, server_id: str) -> ShareJob | None:
        with self._lock:
            return self._jobs.get(server_id)

    def file(self, server_id: str) -> Path:
        """The finished file; ``share_not_ready`` otherwise."""
        self.cleanup()
        job = self.job(server_id)
        if job is None or job.phase is not SharePhase.DONE:
            raise ConflictError("share_not_ready", "Prepare the mods first.")
        path = self._path(server_id, job.format)
        if not path.is_file():
            raise ConflictError("share_not_ready", "Prepare the mods first.")
        return path

    def cleanup(self) -> None:
        """Files older than 24 hours go, and any file no share knows (at startup: all)."""
        directory = self.layout.shares_dir
        with self._lock:
            now = self.clock()
            for server_id, job in list(self._jobs.items()):
                if job.finished_at is not None and now - job.finished_at > KEPT_FOR:
                    del self._jobs[server_id]
            known = {
                self._path(server_id, job.format).name for server_id, job in self._jobs.items()
            }
            busy = {sid for sid, job in self._jobs.items() if not job.finished}
            if directory.is_dir():
                for child in directory.iterdir():
                    if child.name in known or child.name.split(".", 1)[0] in busy:
                        continue
                    child.unlink(missing_ok=True)

    def shutdown(self) -> None:
        self._stop.set()
        self._executor.shutdown(wait=True, cancel_futures=True)

    # ------------------------------------------------------------------ worker

    def _path(self, server_id: str, format: ShareFormat) -> Path:
        return self.layout.shares_dir / f"{server_id}.{format.value}"

    def _remove_files(self, server_id: str) -> None:
        for format in ShareFormat:
            path = self._path(server_id, format)
            path.unlink(missing_ok=True)
            path.with_name(path.name + PARTIAL).unlink(missing_ok=True)

    def _update(self, server_id: str, **changes: object) -> None:
        with self._lock:
            self._jobs[server_id] = replace(self._jobs[server_id], **changes)  # type: ignore[arg-type]

    def _advance(self, server_id: str, count: int) -> None:
        with self._lock:
            job = self._jobs[server_id]
            done = min(job.done_bytes + count, job.total_bytes)
            self._jobs[server_id] = replace(job, done_bytes=done)

    def _run(
        self,
        job: ShareJob,
        server_name: str,
        server_dir: Path,
        view: ShareView,
        items: list[ShareItem],
    ) -> None:
        server_id = job.server_id
        target = self._path(server_id, job.format)
        partial = target.with_name(target.name + PARTIAL)
        progress: Progress = lambda count: self._advance(server_id, count)  # noqa: E731
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if job.format is ShareFormat.MRPACK:
                write_mrpack(view, items, server_name, server_dir, partial, progress)
                try:
                    read_modpack(partial)
                except RuleViolationError as exc:
                    raise RuleViolationError(
                        "share_invalid", f"The prepared pack is not valid: {exc.message}"
                    ) from exc
            else:
                write_zip(view, items, server_dir, partial, self.download, progress)
            partial.replace(target)
            self._update(
                server_id,
                phase=SharePhase.DONE,
                done_bytes=job.total_bytes,
                file_name=share_name(server_name, job.format),
                finished_at=self.clock(),
            )
        except ServiceError as exc:
            logger.warning("Sharing the mods of %s failed: %s", server_id, exc.code)
            self._fail(server_id, partial, exc.code, exc.message)
        except OSError as exc:
            logger.warning("Sharing the mods of %s failed: %s", server_id, exc)
            self._fail(server_id, partial, "share_failed", "The mods could not be prepared.")
        except Exception:
            logger.exception("Sharing the mods of %s failed", server_id)
            self._fail(server_id, partial, "share_failed", "The mods could not be prepared.")

    def _fail(self, server_id: str, partial: Path, code: str, message: str) -> None:
        partial.unlink(missing_ok=True)
        self._update(
            server_id,
            phase=SharePhase.FAILED,
            error_code=code,
            error_message=message,
            finished_at=self.clock(),
        )


def _verified(client: httpx2.Client, stop: threading.Event) -> Download:
    def download(item: ShareItem, target: Path) -> None:
        if item.url is None:
            raise UnavailableError("share_failed", f"{item.file_name} has no download.")
        expected = ExpectedFile(item.url, item.size, "sha512", item.sha512)
        download_verified(client, expected, target, DOWNLOAD_HOSTS, cancel=stop)

    return download
