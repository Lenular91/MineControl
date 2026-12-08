from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.db.models import PluginSource
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.plugin_catalog import (
    PAGE_SIZE,
    CatalogEntry,
    CatalogProject,
    CatalogVersion,
    PlayersSide,
    PluginCategory,
    PluginSort,
    SourceResult,
    VersionChannel,
    merge,
)
from minecontrol.services.plugin_installer import UpdateCheck
from minecontrol.services.plugins import PluginInfo, PluginOrigin, PluginProblem, PluginsView


class PluginOriginResponse(BaseModel):
    source: PluginSource
    project_id: str
    project_name: str
    version_id: str
    version_name: str

    @classmethod
    def build(cls, origin: PluginOrigin) -> "PluginOriginResponse":
        return cls(
            source=origin.source,
            project_id=origin.project_id,
            project_name=origin.project_name,
            version_id=origin.version_id,
            version_name=origin.version_name,
        )


class PluginResponse(BaseModel):
    file_name: str = Field(
        description="In plugins/ (Paper) or mods/ (Fabric); ends with .jar, or .jar.disabled"
    )
    enabled: bool
    size: int
    modified: datetime
    name: str | None = Field(
        description="From plugin.yml or paper-plugin.yml; a mod's from fabric.mod.json"
    )
    version: str | None
    description: str | None
    authors: list[str]
    website: str | None
    api_version: str | None
    paper_plugin: bool = Field(description="Described by paper-plugin.yml")
    depend: list[str] = Field(description="Required plugins, or mod ids")
    soft_depend: list[str]
    problem: PluginProblem | None = Field(
        description="invalid_jar, no_descriptor (a library?), invalid_descriptor, "
        "other_loader (a mod for another loader)"
    )
    missing_dependencies: list[str] = Field(description="Required, and not enabled")
    duplicate: bool = Field(description="Another enabled jar has the same plugin name or mod id")
    origin: PluginOriginResponse | None = Field(
        description="Installed by MineControl from a catalogue; None: added by hand"
    )
    mod_id: str | None = Field(description="Fabric mod id; None for a plugin")
    client_only: bool = Field(description="Fabric mod for the players' game: a server ignores it")
    server_only: bool = Field(description="Fabric mod for servers only: nothing for the players")
    from_modpack: bool = Field(description="Put there by the server's modpack (updated with it)")

    @classmethod
    def build(cls, plugin: PluginInfo) -> "PluginResponse":
        return cls(
            file_name=plugin.file_name,
            enabled=plugin.enabled,
            size=plugin.size,
            modified=plugin.modified,
            name=plugin.name,
            version=plugin.version,
            description=plugin.description,
            authors=plugin.authors,
            website=plugin.website,
            api_version=plugin.api_version,
            paper_plugin=plugin.paper_plugin,
            depend=plugin.depend,
            soft_depend=plugin.soft_depend,
            problem=plugin.problem,
            missing_dependencies=plugin.missing_dependencies,
            duplicate=plugin.duplicate,
            origin=None if plugin.origin is None else PluginOriginResponse.build(plugin.origin),
            mod_id=plugin.mod_id,
            client_only=plugin.client_only,
            server_only=plugin.server_only,
            from_modpack=plugin.from_modpack,
        )


class ServerPluginsResponse(BaseModel):
    server_id: str
    supported: bool = Field(
        description="Plugins: a Paper server; mods: a Fabric server. Vanilla has neither"
    )
    status: ServerStatus = Field(description="Changes apply at the next start")
    items: list[PluginResponse] = Field(description="By file name")

    @classmethod
    def build(
        cls, server_id: str, status: ServerStatus, view: PluginsView
    ) -> "ServerPluginsResponse":
        return cls(
            server_id=server_id,
            supported=view.supported,
            status=status,
            items=[PluginResponse.build(plugin) for plugin in view.plugins],
        )


class PluginStateRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    enabled: bool


# ------------------------------------------------------------------ catalogue


class CatalogProjectResponse(BaseModel):
    source: PluginSource
    project_id: str = Field(description="Modrinth id, or Hangar slug")
    name: str
    description: str
    author: str
    downloads: int
    icon_url: str | None = Field(description="HTTPS, from the source's CDN; None otherwise")
    page_url: str
    updated: datetime | None
    categories: list[PluginCategory] = Field(description="MineControl's categories")
    created: datetime | None
    players: PlayersSide = Field(description="Mods: what the players need, from Modrinth")
    worldgen: bool = Field(description="Datapacks: changes how the world is generated")

    @classmethod
    def build(cls, project: CatalogProject) -> "CatalogProjectResponse":
        return cls(
            source=project.source,
            project_id=project.project_id,
            name=project.name,
            description=project.description,
            author=project.author,
            downloads=project.downloads,
            icon_url=project.icon_url,
            page_url=project.page_url,
            updated=project.updated,
            categories=project.categories,
            created=project.created,
            players=project.players,
            worldgen=project.worldgen,
        )


class CatalogEntryResponse(BaseModel):
    """A plugin found in one source, or in both under the same name."""

    name: str
    description: str
    author: str
    icon_url: str | None
    categories: list[PluginCategory]
    downloads: int = Field(description="All sources together")
    updated: datetime | None = Field(description="The latest of its sources")
    projects: list[CatalogProjectResponse] = Field(
        description="One per source, most downloaded first: versions are read from one of them"
    )
    players: PlayersSide = Field(description="Mods: what the players need, from Modrinth")
    worldgen: bool = Field(description="Datapacks: changes how the world is generated")

    @classmethod
    def build(cls, entry: CatalogEntry) -> "CatalogEntryResponse":
        return cls(
            name=entry.main.name,
            description=entry.description,
            author=entry.main.author,
            icon_url=entry.icon_url,
            categories=entry.categories,
            downloads=entry.downloads,
            updated=entry.updated,
            projects=[CatalogProjectResponse.build(project) for project in entry.projects],
            players=entry.main.players,
            worldgen=any(project.worldgen for project in entry.projects),
        )


class CatalogSourceResponse(BaseModel):
    source: PluginSource
    total: int
    error_code: str | None = Field(description="This source could not be searched")
    skipped: bool = Field(description="Not searched: the category has no equivalent there")


class PluginSearchResponse(BaseModel):
    minecraft_version: str = Field(description="The server's; results are filtered by it")
    offset: int
    page_size: int
    category: PluginCategory | None
    sort: PluginSort = Field(description="The order used: relevance with a query by default")
    sources: list[CatalogSourceResponse] = Field(description="How each source answered")
    items: list[CatalogEntryResponse] = Field(description="Both sources merged, in sort order")

    @classmethod
    def build(
        cls,
        minecraft_version: str,
        offset: int,
        results: list[SourceResult],
        *,
        category: PluginCategory | None,
        sort: PluginSort,
    ) -> "PluginSearchResponse":
        return cls(
            minecraft_version=minecraft_version,
            offset=offset,
            page_size=PAGE_SIZE,
            category=category,
            sort=sort,
            sources=[
                CatalogSourceResponse(
                    source=result.source,
                    total=result.total,
                    error_code=result.error_code,
                    skipped=result.skipped,
                )
                for result in results
            ],
            items=[CatalogEntryResponse.build(entry) for entry in merge(results, sort)],
        )


class CatalogFileResponse(BaseModel):
    name: str
    size: int
    algorithm: str = Field(description="sha512 (Modrinth) or sha256 (Hangar)")
    digest: str


class CatalogDependencyResponse(BaseModel):
    name: str
    project_id: str | None


class CatalogVersionResponse(BaseModel):
    version_id: str
    name: str
    channel: VersionChannel
    published: datetime
    file: CatalogFileResponse | None = Field(
        description="None: hosted elsewhere, cannot be verified nor installed"
    )
    external_url: str | None
    dependencies: list[CatalogDependencyResponse] = Field(description="Required ones only")

    @classmethod
    def build(cls, version: CatalogVersion) -> "CatalogVersionResponse":
        file = version.file
        return cls(
            version_id=version.version_id,
            name=version.name,
            channel=version.channel,
            published=version.published,
            file=(
                CatalogFileResponse(
                    name=file.name, size=file.size, algorithm=file.algorithm, digest=file.digest
                )
                if file is not None
                else None
            ),
            external_url=version.external_url,
            dependencies=[
                CatalogDependencyResponse(name=item.name, project_id=item.project_id)
                for item in version.dependencies
            ],
        )


class PluginVersionsResponse(BaseModel):
    source: PluginSource
    project_id: str
    minecraft_version: str
    items: list[CatalogVersionResponse] = Field(description="Newest first")


class PluginInstallRequest(BaseModel):
    source: PluginSource
    project_id: str = Field(min_length=1, max_length=64)
    version_id: str = Field(min_length=1, max_length=100, description="From the versions list")


class PluginInstallResponse(ServerPluginsResponse):
    installed: str = Field(description="The new jar's file name in plugins/")
    missing_dependencies: list[CatalogDependencyResponse] = Field(
        description="Required by this version and not on the server: install them too"
    )


class PluginUpdateResponse(BaseModel):
    file_name: str = Field(description="As it is now in plugins/")
    source: PluginSource
    project_id: str
    project_name: str
    current_version_id: str
    current_version_name: str
    latest: CatalogVersionResponse | None = Field(
        description="Newer, no less stable than the installed version; None: up to date"
    )
    error_code: str | None = Field(description="This plugin could not be checked")


class PluginUpdatesResponse(BaseModel):
    server_id: str
    minecraft_version: str
    items: list[PluginUpdateResponse] = Field(description="Plugins installed by MineControl")

    @classmethod
    def build(
        cls, server_id: str, minecraft_version: str, checks: list[UpdateCheck]
    ) -> "PluginUpdatesResponse":
        return cls(
            server_id=server_id,
            minecraft_version=minecraft_version,
            items=[
                PluginUpdateResponse(
                    file_name=check.file_name,
                    source=check.installed.source,
                    project_id=check.installed.project_id,
                    project_name=check.installed.project_name,
                    current_version_id=check.installed.version_id,
                    current_version_name=check.installed.version_name,
                    latest=(
                        None if check.latest is None else CatalogVersionResponse.build(check.latest)
                    ),
                    error_code=check.error_code,
                )
                for check in checks
            ],
        )


class PluginUpdateRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255, description="The jar in plugins/")
    version_id: str = Field(min_length=1, max_length=100, description="The version to install")


class ModPlayersResponse(BaseModel):
    """What players need of each installed mod, when known."""

    items: dict[str, PlayersSide] = Field(description="By file name; a mod not listed is unknown")
    error_code: str | None = Field(description="Modrinth could not be asked")
