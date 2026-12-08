"""The plugin catalogue: Modrinth and Hangar, for Paper (ADR 0020); Modrinth's mods
for Fabric (ADR 0024), NeoForge (ADR 0026) and Forge (ADR 0027).

- Modrinth (``api.modrinth.com/v2``): projects of type ``plugin`` for the
  ``paper``, ``spigot`` or ``bukkit`` loaders (Paper runs all three), for the
  server's Minecraft version. Files on ``cdn.modrinth.com``, with a sha512.
- Hangar (``hangar.papermc.io/api/v1``), PaperMC's own repository: projects
  and versions for the ``PAPER`` platform and the server's version. Files on
  ``hangarcdn.papermc.io``, with a sha256. A version only hosted elsewhere
  (``externalUrl``) cannot be checked: it is listed, never installed.
- Nothing is cached: searches differ every time and are made on demand. Each
  source answers on its own: one being down does not hide the other.
- The two sources do not classify plugins the same way: MineControl offers its
  own categories, each mapped to the tags of each source (``CATEGORY_TAGS``).
  A category a source has no tag for is not searched there.
- Icons are kept only when served over HTTPS by the sources' own CDNs.
- A plugin published on both sources is shown once (``merge``): projects are
  matched by their name, letters and digits only, case ignored. Each keeps its
  source and id, so versions are still read and installed from one source.
- Mods (``FABRIC_CATALOG``, ``NEOFORGE_CATALOG``, ``FORGE_CATALOG``): Modrinth
  only, projects of type ``mod`` for the ``fabric``, ``neoforge`` or ``forge``
  loader. A mod Modrinth
  marks ``server_side: unsupported`` only runs in the players' game: it is
  never listed. What players need is read
  from both of Modrinth's sides (``players_side``): nothing (server only),
  optional, required by every player to join, or mostly a mod for the
  players' game.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal
from urllib.parse import quote, urlencode

import httpx2
from pydantic import BaseModel, ValidationError

from minecontrol.db.models import PluginSource
from minecontrol.services.errors import NotFoundError, ServiceError, UnavailableError
from minecontrol.services.remote import RemoteJson

MODRINTH_API = "https://api.modrinth.com/v2"
HANGAR_API = "https://hangar.papermc.io/api/v1"
DOWNLOAD_HOSTS = frozenset({"cdn.modrinth.com", "hangarcdn.papermc.io"})
ICON_HOSTS = DOWNLOAD_HOSTS
MODRINTH_LOADERS = ("paper", "spigot", "bukkit")
PAGE_SIZE = 20  # Hangar allows at most 25 per page
MAX_QUERY_LENGTH = 100
PROJECT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_DIGESTS = {"sha512": re.compile(r"[0-9a-f]{128}"), "sha256": re.compile(r"[0-9a-f]{64}")}

logger = logging.getLogger(__name__)


class VersionChannel(StrEnum):
    RELEASE = "release"
    BETA = "beta"
    ALPHA = "alpha"  # alpha, snapshot, or any other pre-release channel


class PluginCategory(StrEnum):
    ADMIN = "admin"
    PROTECTION = "protection"
    SOCIAL = "social"
    ECONOMY = "economy"
    GAMEPLAY = "gameplay"
    MINIGAMES = "minigames"
    WORLD = "world"
    OPTIMIZATION = "optimization"
    UTILITY = "utility"
    LIBRARY = "library"


# MineControl category -> (Modrinth categories, Hangar categories). Empty: none.
CATEGORY_TAGS: dict[PluginCategory, tuple[tuple[str, ...], tuple[str, ...]]] = {
    PluginCategory.ADMIN: (("management",), ("admin_tools",)),
    PluginCategory.PROTECTION: ((), ("protection",)),
    PluginCategory.SOCIAL: (("social",), ("chat",)),
    PluginCategory.ECONOMY: (("economy",), ("economy",)),
    PluginCategory.GAMEPLAY: (
        ("game-mechanics", "adventure", "magic", "mobs", "equipment"),
        ("gameplay", "role_playing"),
    ),
    PluginCategory.MINIGAMES: (("minigame",), ("games",)),
    PluginCategory.WORLD: (("worldgen", "decoration"), ("world_management",)),
    PluginCategory.OPTIMIZATION: (("optimization",), ()),
    PluginCategory.UTILITY: (("utility", "storage", "transportation", "technology"), ("misc",)),
    PluginCategory.LIBRARY: (("library",), ("dev_tools",)),
}


@dataclass(frozen=True, slots=True)
class CatalogTarget:
    """What the catalogue searches: plugins for Paper, or mods for a mod loader."""

    noun: str  # in error codes: plugin_project_not_found, mod_project_not_found…
    software: str  # in messages
    project_type: str  # Modrinth's
    loaders: tuple[str, ...]  # Modrinth's
    sources: tuple[PluginSource, ...]
    server_side_only: bool = False  # hide what only runs in the players' game
    file_suffix: str = ".jar"  # the file installed: a jar, or a datapack's .zip


PAPER_CATALOG = CatalogTarget(
    "plugin", "Paper", "plugin", MODRINTH_LOADERS, (PluginSource.MODRINTH, PluginSource.HANGAR)
)
FABRIC_CATALOG = CatalogTarget(
    "mod", "Fabric", "mod", ("fabric",), (PluginSource.MODRINTH,), server_side_only=True
)
NEOFORGE_CATALOG = CatalogTarget(
    "mod", "NeoForge", "mod", ("neoforge",), (PluginSource.MODRINTH,), server_side_only=True
)
FORGE_CATALOG = CatalogTarget(
    "mod", "Forge", "mod", ("forge",), (PluginSource.MODRINTH,), server_side_only=True
)
# Datapacks (ADR 0034): any server from 1.13. Many projects also publish mod
# versions; only their datapack versions are offered.
DATAPACK_CATALOG = CatalogTarget(
    "datapack", "Minecraft", "datapack", ("datapack",), (PluginSource.MODRINTH,), file_suffix=".zip"
)
WORLDGEN_TAG = "worldgen"


def _tags(source: PluginSource, category: PluginCategory) -> tuple[str, ...]:
    modrinth, hangar = CATEGORY_TAGS[category]
    return modrinth if source is PluginSource.MODRINTH else hangar


def _categories(source: PluginSource, tags: list[str]) -> list[PluginCategory]:
    """MineControl's categories for a source's tags, in a stable order."""
    return [category for category in PluginCategory if set(_tags(source, category)) & set(tags)]


class PlayersSide(StrEnum):
    """What a mod asks of the players, from Modrinth's client and server sides."""

    SERVER_ONLY = "server_only"  # client: unsupported
    OPTIONAL = "optional"  # client: optional; players choose
    REQUIRED = "required"  # client and server: required; every player must have it to join
    PLAYERS_FIRST = "players_first"  # client: required, server: optional; a players' mod
    UNKNOWN = "unknown"


def players_side(client_side: str | None, server_side: str | None) -> PlayersSide:
    if client_side == "unsupported":
        return PlayersSide.SERVER_ONLY
    if client_side == "optional":
        return PlayersSide.OPTIONAL
    if client_side == "required":
        return PlayersSide.REQUIRED if server_side == "required" else PlayersSide.PLAYERS_FIRST
    return PlayersSide.UNKNOWN


class PluginSort(StrEnum):
    RELEVANCE = "relevance"
    DOWNLOADS = "downloads"
    UPDATED = "updated"
    NEWEST = "newest"


# Hangar's sort keys are ascending unless prefixed with "-".
_HANGAR_SORT = {
    PluginSort.DOWNLOADS: "-downloads",
    PluginSort.UPDATED: "-updated",
    PluginSort.NEWEST: "-newest",
}


def default_sort(query: str) -> PluginSort:
    return PluginSort.RELEVANCE if query.strip() else PluginSort.DOWNLOADS


def _icon(url: str | None) -> str | None:
    """The icon's URL, if the browser may load it: HTTPS, from a source's CDN."""
    if not url:
        return None
    try:
        parsed = httpx2.URL(url)
    except httpx2.InvalidURL:
        return None
    return url if parsed.scheme == "https" and parsed.host in ICON_HOSTS else None


@dataclass(frozen=True, slots=True)
class CatalogProject:
    source: PluginSource
    project_id: str  # Modrinth id, or Hangar slug
    name: str
    description: str
    author: str
    downloads: int
    icon_url: str | None
    page_url: str
    updated: datetime | None
    categories: list[PluginCategory] = field(default_factory=list)
    created: datetime | None = None
    players: PlayersSide = PlayersSide.UNKNOWN  # mods only
    worldgen: bool = False  # Modrinth's worldgen tag: changes how the world is generated


@dataclass(frozen=True, slots=True)
class SourceResult:
    source: PluginSource
    projects: list[CatalogProject] = field(default_factory=list)
    total: int = 0
    error_code: str | None = None  # this source could not be searched
    skipped: bool = False  # the category has no equivalent in this source


@dataclass(frozen=True, slots=True)
class CatalogDependency:
    name: str
    project_id: str | None  # in the same source, when known


@dataclass(frozen=True, slots=True)
class CatalogFile:
    name: str
    url: str
    size: int
    algorithm: Literal["sha256", "sha512"]  # Hangar, Modrinth
    digest: str


@dataclass(frozen=True, slots=True)
class CatalogVersion:
    source: PluginSource
    project_id: str
    version_id: str  # Modrinth version id, or Hangar version name
    name: str
    channel: VersionChannel
    published: datetime
    file: CatalogFile | None  # None: hosted elsewhere, cannot be verified
    external_url: str | None
    dependencies: list[CatalogDependency]  # required ones only


def page_url(
    source: PluginSource, project_id: str, owner: str | None = None, project_type: str = "plugin"
) -> str:
    if source is PluginSource.MODRINTH:
        return f"https://modrinth.com/{project_type}/{quote(project_id)}"
    return f"https://hangar.papermc.io/{quote(owner or '')}/{quote(project_id)}"


def check_project_id(project_id: str, target: CatalogTarget = PAPER_CATALOG) -> str:
    if not PROJECT_ID.fullmatch(project_id):
        raise NotFoundError(
            f"{target.noun}_project_not_found", f"No {target.noun} {project_id[:64]!r}."
        )
    return project_id


def _file(
    name: str, url: str, size: int, algorithm: Literal["sha256", "sha512"], digest: str
) -> CatalogFile | None:
    """A file MineControl can download and verify; None if its digest is unusable."""
    digest = digest.lower()
    if size <= 0 or not _DIGESTS[algorithm].fullmatch(digest):
        return None
    return CatalogFile(name, _download_url(url), size, algorithm, digest)


def _download_url(url: str) -> str:
    parsed = httpx2.URL(url)
    if parsed.scheme != "https" or parsed.host not in DOWNLOAD_HOSTS:
        raise UnavailableError("source_invalid", f"Untrusted download URL: {url[:200]}")
    return url


# ------------------------------------------------------------------ raw documents


class _ModrinthHit(BaseModel):
    project_id: str
    slug: str | None = None
    title: str
    description: str = ""
    author: str = ""
    downloads: int = 0
    icon_url: str | None = None
    date_modified: datetime | None = None
    date_created: datetime | None = None
    categories: list[str] = []
    client_side: str | None = None  # required, optional, unsupported, unknown
    server_side: str | None = None


class _ModrinthSearch(BaseModel):
    hits: list[_ModrinthHit]
    total_hits: int


class _ModrinthHashes(BaseModel):
    sha512: str


class _ModrinthFile(BaseModel):
    url: str
    filename: str
    primary: bool = False
    size: int
    hashes: _ModrinthHashes


class _ModrinthDependency(BaseModel):
    project_id: str | None = None
    file_name: str | None = None
    dependency_type: str


class _ModrinthVersion(BaseModel):
    id: str
    project_id: str
    name: str
    version_number: str
    version_type: str
    status: str = "listed"
    date_published: datetime
    files: list[_ModrinthFile]
    dependencies: list[_ModrinthDependency] = []


class _ModrinthProject(BaseModel):
    id: str
    title: str
    client_side: str | None = None
    server_side: str | None = None


class _HangarNamespace(BaseModel):
    owner: str
    slug: str


class _HangarStats(BaseModel):
    downloads: int = 0


class _HangarProject(BaseModel):
    name: str
    namespace: _HangarNamespace
    description: str = ""
    stats: _HangarStats = _HangarStats()
    avatarUrl: str | None = None  # noqa: N815 - Hangar's field name
    lastUpdated: datetime | None = None  # noqa: N815
    createdAt: datetime | None = None  # noqa: N815
    category: str | None = None


class _HangarPagination(BaseModel):
    count: int


class _HangarSearch(BaseModel):
    pagination: _HangarPagination
    result: list[_HangarProject]


class _HangarFileInfo(BaseModel):
    name: str
    sizeBytes: int  # noqa: N815
    sha256Hash: str  # noqa: N815


class _HangarDownload(BaseModel):
    fileInfo: _HangarFileInfo | None = None  # noqa: N815
    externalUrl: str | None = None  # noqa: N815
    downloadUrl: str | None = None  # noqa: N815


class _HangarDependency(BaseModel):
    name: str
    required: bool = True
    projectId: int | None = None  # noqa: N815
    externalUrl: str | None = None  # noqa: N815


class _HangarChannel(BaseModel):
    name: str


class _HangarVersion(BaseModel):
    name: str
    createdAt: datetime  # noqa: N815
    channel: _HangarChannel
    downloads: dict[str, _HangarDownload] = {}
    pluginDependencies: dict[str, list[_HangarDependency]] = {}  # noqa: N815


class _HangarVersions(BaseModel):
    result: list[_HangarVersion]


def _parse[M: BaseModel](model: type[M], data: Any, source: PluginSource) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError(
            "source_invalid", f"{source.value} sent an unexpected response."
        ) from exc


# ------------------------------------------------------------------ merge


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """One plugin of a search, found in one source or in both."""

    projects: list[CatalogProject]  # one per source, most downloaded first
    rank: int  # best position in a source's own order

    @property
    def main(self) -> CatalogProject:
        return self.projects[0]

    @property
    def description(self) -> str:
        return next((project.description for project in self.projects if project.description), "")

    @property
    def icon_url(self) -> str | None:
        return next((project.icon_url for project in self.projects if project.icon_url), None)

    @property
    def categories(self) -> list[PluginCategory]:
        found = {category for project in self.projects for category in project.categories}
        return [category for category in PluginCategory if category in found]

    @property
    def downloads(self) -> int:
        return sum(project.downloads for project in self.projects)

    @property
    def updated(self) -> datetime | None:
        return max((p.updated for p in self.projects if p.updated is not None), default=None)

    @property
    def created(self) -> datetime | None:
        return min((p.created for p in self.projects if p.created is not None), default=None)


_NOT_ALNUM = re.compile(r"[^0-9a-z]+")
_OLDEST = datetime.min.replace(tzinfo=UTC)


def merge_key(name: str) -> str:
    """The name, letters and digits only, case ignored: "Hide-Seek" and "hide seek" match."""
    return _NOT_ALNUM.sub("", name.casefold())


def merge(results: list[SourceResult], sort: PluginSort) -> list[CatalogEntry]:
    """The projects of all sources, a plugin found in two sources once, in ``sort`` order.

    Within one source, two projects never merge: the n-th project named "X" of
    a source joins the n-th of the other. A name without letters or digits
    never merges.
    """
    groups: dict[tuple[str, int], list[tuple[int, CatalogProject]]] = {}
    for result in results:
        seen: dict[str, int] = {}
        for rank, project in enumerate(result.projects):
            key = merge_key(project.name) or f"#{project.source.value}:{project.project_id}"
            occurrence = seen.get(key, 0)
            seen[key] = occurrence + 1
            groups.setdefault((key, occurrence), []).append((rank, project))
    entries = [
        CatalogEntry(
            projects=sorted((project for _, project in group), key=lambda p: -p.downloads),
            rank=min(rank for rank, _ in group),
        )
        for group in groups.values()
    ]
    # Python's sort is stable: equal entries keep the sources' order.
    entries.sort(key=lambda entry: entry.rank)
    if sort is PluginSort.DOWNLOADS:
        entries.sort(key=lambda entry: -entry.downloads)
    elif sort is PluginSort.UPDATED:
        entries.sort(key=lambda entry: entry.updated or _OLDEST, reverse=True)
    elif sort is PluginSort.NEWEST:
        entries.sort(key=lambda entry: entry.created or _OLDEST, reverse=True)
    return entries


# ------------------------------------------------------------------ catalogue


def _channel(name: str) -> VersionChannel:
    lowered = name.casefold()
    if lowered == "release":
        return VersionChannel.RELEASE
    if lowered == "beta":
        return VersionChannel.BETA
    return VersionChannel.ALPHA


@dataclass(frozen=True, slots=True)
class _Search:
    query: str
    version: str
    offset: int
    category: PluginCategory | None
    sort: PluginSort


class PluginCatalog:
    def __init__(self, remote: RemoteJson, target: CatalogTarget = PAPER_CATALOG) -> None:
        self.remote = remote
        self.target = target

    def _get(self, url: str, project_id: str | None = None) -> Any:
        noun = self.target.noun
        missing = NotFoundError(
            f"{noun}_project_not_found", f"No {noun} {project_id or ''!r} in this source."
        )
        return self.remote.fetch(url, missing=missing)

    # -------------------------------------------------------------- search

    def search(
        self,
        query: str,
        minecraft_version: str,
        *,
        sources: list[PluginSource],
        offset: int = 0,
        category: PluginCategory | None = None,
        sort: PluginSort | None = None,
    ) -> list[SourceResult]:
        """One result per source; a source that fails reports its error code."""
        query = query.strip()[:MAX_QUERY_LENGTH]
        search = _Search(query, minecraft_version, offset, category, sort or default_sort(query))
        results: list[SourceResult] = []
        for source in sources:
            if source not in self.target.sources:
                continue
            if category is not None and not _tags(source, category):
                results.append(SourceResult(source, skipped=True))
                continue
            run = self._search_modrinth if source is PluginSource.MODRINTH else self._search_hangar
            try:
                results.append(run(search))
            except ServiceError as exc:
                logger.warning("Plugin search on %s failed: %s", source.value, exc.code)
                results.append(SourceResult(source, error_code=exc.code))
        return results

    def _search_modrinth(self, search: _Search) -> SourceResult:
        target = self.target
        facets = [
            [f"project_type:{target.project_type}"],
            [f"categories:{loader}" for loader in target.loaders],
            [f"versions:{search.version}"],
        ]
        if target.server_side_only:
            facets.append(["server_side!=unsupported"])
        if search.category is not None:
            tags = _tags(PluginSource.MODRINTH, search.category)
            facets.append([f"categories:{tag}" for tag in tags])
        params = {
            "query": search.query,
            "facets": json.dumps(facets),
            "index": search.sort.value,
            "limit": str(PAGE_SIZE),
            "offset": str(search.offset),
        }
        data = _parse(
            _ModrinthSearch,
            self._get(f"{MODRINTH_API}/search?{urlencode(params)}"),
            PluginSource.MODRINTH,
        )
        projects = [
            CatalogProject(
                source=PluginSource.MODRINTH,
                project_id=hit.project_id,
                name=hit.title,
                description=hit.description,
                author=hit.author,
                downloads=hit.downloads,
                icon_url=_icon(hit.icon_url),
                page_url=page_url(
                    PluginSource.MODRINTH,
                    hit.slug or hit.project_id,
                    project_type=target.project_type,
                ),
                updated=hit.date_modified,
                created=hit.date_created,
                categories=_categories(PluginSource.MODRINTH, hit.categories),
                players=(
                    players_side(hit.client_side, hit.server_side)
                    if target.server_side_only
                    else PlayersSide.UNKNOWN
                ),
                worldgen=WORLDGEN_TAG in hit.categories,
            )
            for hit in data.hits
            if PROJECT_ID.fullmatch(hit.project_id)
            and not (target.server_side_only and hit.server_side == "unsupported")
        ]
        return SourceResult(PluginSource.MODRINTH, projects, data.total_hits)

    def _search_hangar(self, search: _Search) -> SourceResult:
        params: list[tuple[str, str]] = [
            ("platform", "PAPER"),
            ("version", search.version),
            ("limit", str(PAGE_SIZE)),
            ("offset", str(search.offset)),
        ]
        if search.query:
            params.append(("query", search.query))
        if search.sort in _HANGAR_SORT:  # relevance: Hangar's own order for a query
            params.append(("sort", _HANGAR_SORT[search.sort]))
        if search.category is not None:
            params += [("category", tag) for tag in _tags(PluginSource.HANGAR, search.category)]
        data = _parse(
            _HangarSearch,
            self._get(f"{HANGAR_API}/projects?{urlencode(params)}"),
            PluginSource.HANGAR,
        )
        projects = [
            CatalogProject(
                source=PluginSource.HANGAR,
                project_id=project.namespace.slug,
                name=project.name,
                description=project.description,
                author=project.namespace.owner,
                downloads=project.stats.downloads,
                icon_url=_icon(project.avatarUrl),
                page_url=page_url(
                    PluginSource.HANGAR, project.namespace.slug, project.namespace.owner
                ),
                updated=project.lastUpdated,
                created=project.createdAt,
                categories=_categories(
                    PluginSource.HANGAR, [project.category] if project.category else []
                ),
            )
            for project in data.result
            if PROJECT_ID.fullmatch(project.namespace.slug)
        ]
        return SourceResult(PluginSource.HANGAR, projects, data.pagination.count)

    # -------------------------------------------------------------- versions

    def versions(
        self, source: PluginSource, project_id: str, minecraft_version: str
    ) -> list[CatalogVersion]:
        """Versions for the target's software and this Minecraft version, newest first."""
        check_project_id(project_id, self.target)
        if source not in self.target.sources:
            raise NotFoundError(
                f"{self.target.noun}_project_not_found",
                f"No {self.target.noun} {project_id!r} in {source.value}.",
            )
        if source is PluginSource.MODRINTH:
            return self._modrinth_versions(project_id, minecraft_version)
        return self._hangar_versions(project_id, minecraft_version)

    def _modrinth_versions(self, project_id: str, version: str) -> list[CatalogVersion]:
        params = {
            "loaders": json.dumps(list(self.target.loaders)),
            "game_versions": json.dumps([version]),
            "include_changelog": "false",
        }
        raw = self._get(
            f"{MODRINTH_API}/project/{quote(project_id)}/version?{urlencode(params)}", project_id
        )
        if not isinstance(raw, list):
            raise UnavailableError("source_invalid", "modrinth sent an unexpected response.")
        parsed = [_parse(_ModrinthVersion, item, PluginSource.MODRINTH) for item in raw]
        listed = [item for item in parsed if item.status == "listed"]
        required = {
            dependency.project_id
            for item in listed
            for dependency in item.dependencies
            if dependency.dependency_type == "required" and dependency.project_id
        }
        names = self._modrinth_names(required)
        versions = [self._modrinth_version(item, names) for item in listed]
        return sorted(versions, key=lambda item: item.published, reverse=True)

    def _modrinth_names(self, project_ids: set[str]) -> dict[str, str]:
        return {project.id: project.title for project in self._modrinth_projects(project_ids)}

    def _modrinth_projects(self, project_ids: set[str]) -> list[_ModrinthProject]:
        ids = sorted(project_id for project_id in project_ids if PROJECT_ID.fullmatch(project_id))
        if not ids:
            return []
        raw = self._get(f"{MODRINTH_API}/projects?{urlencode({'ids': json.dumps(ids)})}")
        if not isinstance(raw, list):
            return []
        return [_parse(_ModrinthProject, item, PluginSource.MODRINTH) for item in raw]

    def players(self, project_ids: set[str]) -> dict[str, PlayersSide]:
        """What each Modrinth mod asks of the players, in one request."""
        return {
            project.id: players_side(project.client_side, project.server_side)
            for project in self._modrinth_projects(project_ids)
        }

    def _modrinth_version(self, item: _ModrinthVersion, names: dict[str, str]) -> CatalogVersion:
        suffix = self.target.file_suffix
        jars = [file for file in item.files if file.filename.casefold().endswith(suffix)]
        chosen = next((file for file in jars if file.primary), jars[0] if jars else None)
        file = (
            _file(chosen.filename, chosen.url, chosen.size, "sha512", chosen.hashes.sha512)
            if chosen is not None
            else None
        )
        dependencies = [
            CatalogDependency(
                name=names.get(dependency.project_id or "", dependency.file_name or "?"),
                project_id=dependency.project_id,
            )
            for dependency in item.dependencies
            if dependency.dependency_type == "required"
        ]
        return CatalogVersion(
            source=PluginSource.MODRINTH,
            project_id=item.project_id,
            version_id=item.id,
            name=item.version_number,
            channel=_channel(item.version_type),
            published=item.date_published,
            file=file,
            external_url=None,
            dependencies=dependencies,
        )

    def _hangar_versions(self, project_id: str, version: str) -> list[CatalogVersion]:
        params = {"platform": "PAPER", "platformVersion": version, "limit": "25", "offset": "0"}
        data = _parse(
            _HangarVersions,
            self._get(
                f"{HANGAR_API}/projects/{quote(project_id)}/versions?{urlencode(params)}",
                project_id,
            ),
            PluginSource.HANGAR,
        )
        versions: list[CatalogVersion] = []
        for item in data.result:
            download = item.downloads.get("PAPER")
            if download is None:
                continue
            file = None
            if download.downloadUrl and download.fileInfo is not None:
                info = download.fileInfo
                file = _file(
                    info.name, download.downloadUrl, info.sizeBytes, "sha256", info.sha256Hash
                )
            dependencies = [
                CatalogDependency(name=dependency.name, project_id=None)
                for dependency in item.pluginDependencies.get("PAPER", [])
                if dependency.required
            ]
            versions.append(
                CatalogVersion(
                    source=PluginSource.HANGAR,
                    project_id=project_id,
                    version_id=item.name,
                    name=item.name,
                    channel=_channel(item.channel.name),
                    published=item.createdAt,
                    file=file,
                    external_url=download.externalUrl if file is None else None,
                    dependencies=dependencies,
                )
            )
        return sorted(versions, key=lambda item: item.published, reverse=True)
