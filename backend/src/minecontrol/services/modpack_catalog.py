"""Modrinth's catalogue of modpacks for Fabric, NeoForge and Forge (ADR 0025).

- Search: projects of type ``modpack`` for one of these loaders (or the one
  asked for), never one Modrinth marks ``server_side: unsupported`` (a pack
  only for the players' game). The Minecraft version is optional: a new
  server takes the pack's. Each project tells its loaders.
- Versions: the pack's versions for these loaders (or the one asked for),
  newest first, each with its loaders, its game versions and its ``.mrpack``
  file (on ``cdn.modrinth.com``, with a sha512). A version without such a
  file is listed but cannot be installed. Which loader a version really runs
  on is read from the pack itself once downloaded (``services/modpacks.py``).
- A version to install is read again from Modrinth by its id, and must belong
  to the project the user chose: nothing the browser sends is trusted but ids.
- Nothing is cached: like the mods' catalogue, every search is made on demand.
"""

import json
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from urllib.parse import quote, urlencode

import httpx2
from pydantic import BaseModel, ValidationError

from minecontrol.services.errors import NotFoundError, RuleViolationError, UnavailableError
from minecontrol.services.modpacks import MAX_ARCHIVE_BYTES
from minecontrol.services.plugin_catalog import (
    MAX_QUERY_LENGTH,
    MODRINTH_API,
    PAGE_SIZE,
    PROJECT_ID,
    PluginSort,
    VersionChannel,
    default_sort,
)
from minecontrol.services.remote import RemoteJson

FILE_HOSTS = frozenset({"cdn.modrinth.com"})


class ModpackLoader(StrEnum):
    """Modrinth's names of the loaders MineControl installs packs for."""

    FABRIC = "fabric"
    NEOFORGE = "neoforge"
    FORGE = "forge"


LOADERS = tuple(ModpackLoader)
_SHA512 = re.compile(r"[0-9a-f]{128}")
_VERSION_ID = re.compile(r"[A-Za-z0-9]{1,64}")
MAX_GAME_VERSIONS = 100


# ------------------------------------------------------------------ raw documents


class _Hit(BaseModel):
    project_id: str
    slug: str | None = None
    title: str
    description: str = ""
    author: str = ""
    downloads: int = 0
    icon_url: str | None = None
    date_modified: datetime | None = None
    versions: list[str] = []  # game versions
    categories: list[str] = []  # loaders among them
    server_side: str | None = None


class _Search(BaseModel):
    hits: list[_Hit]
    total_hits: int


class _Hashes(BaseModel):
    sha512: str


class _File(BaseModel):
    url: str
    filename: str
    primary: bool = False
    size: int
    hashes: _Hashes


class _Version(BaseModel):
    id: str
    project_id: str
    name: str
    version_number: str
    version_type: str
    status: str = "listed"
    date_published: datetime
    loaders: list[str] = []
    game_versions: list[str] = []
    files: list[_File]


# ------------------------------------------------------------------ results


@dataclass(frozen=True, slots=True)
class ModpackProject:
    project_id: str
    name: str
    description: str
    author: str
    downloads: int
    icon_url: str | None
    page_url: str
    updated: datetime | None
    game_versions: list[str]
    loaders: list[ModpackLoader]


@dataclass(frozen=True, slots=True)
class ModpackSearch:
    projects: list[ModpackProject]
    total: int


@dataclass(frozen=True, slots=True)
class ModpackFile:
    name: str
    url: str
    size: int
    sha512: str


@dataclass(frozen=True, slots=True)
class ModpackVersion:
    project_id: str
    version_id: str
    name: str
    channel: VersionChannel
    published: datetime
    game_versions: list[str]
    loaders: list[ModpackLoader]
    file: ModpackFile | None  # None: no .mrpack MineControl can verify


def _loaders(names: list[str]) -> list[ModpackLoader]:
    """The loaders MineControl installs among Modrinth's names, in a fixed order."""
    return [loader for loader in LOADERS if loader.value in names]


def _wanted(loader: ModpackLoader | None) -> tuple[ModpackLoader, ...]:
    return (loader,) if loader is not None else LOADERS


def _parse[M: BaseModel](model: type[M], data: Any) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError("source_invalid", "modrinth sent an unexpected response.") from exc


def _channel(name: str) -> VersionChannel:
    lowered = name.casefold()
    if lowered in (VersionChannel.RELEASE, VersionChannel.BETA):
        return VersionChannel(lowered)
    return VersionChannel.ALPHA


def _trusted(url: str | None) -> bool:
    if not url:
        return False
    try:
        parsed = httpx2.URL(url)
    except httpx2.InvalidURL:
        return False
    return parsed.scheme == "https" and parsed.host in FILE_HOSTS


def page_url(slug: str) -> str:
    return f"https://modrinth.com/modpack/{quote(slug)}"


def check_ids(project_id: str, version_id: str | None = None) -> None:
    if not PROJECT_ID.fullmatch(project_id) or (
        version_id is not None and not _VERSION_ID.fullmatch(version_id)
    ):
        raise NotFoundError("modpack_not_found", "No such modpack on Modrinth.")


def _mrpack(files: list[_File]) -> ModpackFile | None:
    packs = [file for file in files if file.filename.casefold().endswith(".mrpack")]
    chosen = next((file for file in packs if file.primary), packs[0] if packs else None)
    if chosen is None:
        return None
    digest = chosen.hashes.sha512.lower()
    if (
        not _SHA512.fullmatch(digest)
        or not 0 < chosen.size <= MAX_ARCHIVE_BYTES
        or not _trusted(chosen.url)
    ):
        return None
    return ModpackFile(chosen.filename, chosen.url, chosen.size, digest)


def _version(item: _Version) -> ModpackVersion:
    return ModpackVersion(
        project_id=item.project_id,
        version_id=item.id,
        name=item.version_number,
        channel=_channel(item.version_type),
        published=item.date_published,
        game_versions=item.game_versions[:MAX_GAME_VERSIONS],
        loaders=_loaders(item.loaders),
        file=_mrpack(item.files),
    )


class ModpackCatalog:
    def __init__(self, remote: RemoteJson) -> None:
        self.remote = remote

    def _get(self, url: str) -> Any:
        missing = NotFoundError("modpack_not_found", "No such modpack on Modrinth.")
        return self.remote.fetch(url, missing=missing)

    def search(
        self,
        query: str,
        *,
        minecraft_version: str | None = None,
        loader: ModpackLoader | None = None,
        offset: int = 0,
        sort: PluginSort | None = None,
    ) -> ModpackSearch:
        query = query.strip()[:MAX_QUERY_LENGTH]
        facets = [
            ["project_type:modpack"],
            [f"categories:{name.value}" for name in _wanted(loader)],  # any of them
            ["server_side!=unsupported"],
        ]
        if minecraft_version:
            facets.append([f"versions:{minecraft_version}"])
        params = {
            "query": query,
            "facets": json.dumps(facets),
            "index": (sort or default_sort(query)).value,
            "limit": str(PAGE_SIZE),
            "offset": str(offset),
        }
        data = _parse(_Search, self._get(f"{MODRINTH_API}/search?{urlencode(params)}"))
        projects = [
            ModpackProject(
                project_id=hit.project_id,
                name=hit.title,
                description=hit.description,
                author=hit.author,
                downloads=hit.downloads,
                icon_url=hit.icon_url if _trusted(hit.icon_url) else None,
                page_url=page_url(hit.slug or hit.project_id),
                updated=hit.date_modified,
                game_versions=hit.versions[-MAX_GAME_VERSIONS:],
                loaders=_loaders(hit.categories),
            )
            for hit in data.hits
            if PROJECT_ID.fullmatch(hit.project_id)
            and hit.server_side != "unsupported"
            and _loaders(hit.categories)
        ]
        return ModpackSearch(projects, data.total_hits)

    def versions(
        self, project_id: str, *, loader: ModpackLoader | None = None
    ) -> list[ModpackVersion]:
        """The pack's versions for ``loader`` (or any loader MineControl
        installs), newest first."""
        check_ids(project_id)
        wanted = _wanted(loader)
        params = {
            "loaders": json.dumps([name.value for name in wanted]),
            "include_changelog": "false",
        }
        raw = self._get(f"{MODRINTH_API}/project/{quote(project_id)}/version?{urlencode(params)}")
        if not isinstance(raw, list):
            raise UnavailableError("source_invalid", "modrinth sent an unexpected response.")
        listed = [
            item
            for item in (_parse(_Version, entry) for entry in raw)
            if item.status == "listed" and any(name.value in item.loaders for name in wanted)
        ]
        versions = [_version(item) for item in listed]
        return sorted(versions, key=lambda item: item.published, reverse=True)

    def version(self, project_id: str, version_id: str) -> ModpackVersion:
        """One version to install, read again from Modrinth; it must be installable."""
        check_ids(project_id, version_id)
        item = _parse(_Version, self._get(f"{MODRINTH_API}/version/{quote(version_id)}"))
        if item.project_id != project_id or not _loaders(item.loaders):
            raise NotFoundError("modpack_not_found", "This version is not one of this modpack.")
        version = _version(item)
        if version.file is None:
            raise RuleViolationError(
                "modpack_not_installable",
                "This version has no modpack file MineControl can verify.",
            )
        return version
