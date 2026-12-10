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
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from pydantic import BaseModel, ConfigDict, ValidationError

from minecontrol.db.models import ServerSoftware
from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.forge_mods import FORGE_MODS
from minecontrol.services.modpacks import PACK_HOSTS, PlayersPack, players_files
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
    )


def _overrides_size(pack: Path, players: PlayersPack) -> int:
    with zipfile.ZipFile(pack) as archive:
        return sum(archive.getinfo(entry).file_size for entry in players.overrides.values())
