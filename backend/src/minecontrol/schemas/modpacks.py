"""Modrinth modpacks (ADR 0025)."""

from datetime import datetime
from urllib.parse import quote

from pydantic import BaseModel, Field

from minecontrol.db.models import (
    MAX_SERVER_PORT,
    MIN_MEMORY_MB,
    MIN_SERVER_PORT,
    Difficulty,
    GameMode,
    JvmProfile,
    ModpackOrigin,
    ServerModpack,
    ServerSoftware,
)
from minecontrol.services.modpack_catalog import (
    ModpackLoader,
    ModpackProject,
    ModpackVersion,
    page_url,
)
from minecontrol.services.modpack_installs import UploadSource
from minecontrol.services.modpack_updates import ChangeKind, KeptReason, UpdatePlan
from minecontrol.services.modpacks import Modpack
from minecontrol.services.plugin_catalog import VersionChannel


class ModpackPreviewResponse(BaseModel):
    """What a received pack holds, shown before a server is made of it."""

    upload_id: str = Field(description="Names the received pack when creating the server")
    origin: ModpackOrigin
    project_id: str | None = Field(description="Modrinth's project, for a catalogue pack")
    version_id: str | None = Field(description="Modrinth's version, for a catalogue pack")
    file_name: str = Field(description="The pack's file, offered to the players")
    name: str
    version: str
    summary: str | None
    minecraft_version: str
    loader: ServerSoftware = Field(description="fabric, neoforge or forge: the server it makes")
    loader_version: str
    files: int = Field(description="Files downloaded for the server")
    download_bytes: int
    overrides: int = Field(description="The pack's own files (settings...)")
    client_only: int = Field(description="Files left out: only for the players' game")
    protected: list[str] = Field(description="Files left out: MineControl owns them")

    @classmethod
    def build(cls, upload_id: str, source: UploadSource, pack: Modpack) -> "ModpackPreviewResponse":
        return cls(
            upload_id=upload_id,
            origin=source.origin,
            project_id=source.project_id,
            version_id=source.version_id,
            file_name=source.file_name,
            name=pack.name,
            version=pack.version,
            summary=pack.summary,
            minecraft_version=pack.minecraft,
            loader=pack.software,
            loader_version=pack.loader_version,
            files=len(pack.files),
            download_bytes=pack.download_bytes,
            overrides=pack.override_count,
            client_only=pack.client_only,
            protected=list(pack.protected),
        )


class ModpackServerCreateRequest(BaseModel):
    """A new server made of a received pack: its software, Minecraft version and
    loader version are the pack's."""

    upload_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    name: str = Field(min_length=1, max_length=64, examples=["Survie moddée"])
    memory_min_mb: int = Field(default=2048, ge=MIN_MEMORY_MB)
    memory_max_mb: int = Field(default=4096, ge=MIN_MEMORY_MB)
    port: int = Field(default=25565, ge=MIN_SERVER_PORT, le=MAX_SERVER_PORT)
    max_players: int = Field(default=20, ge=1, le=1000)
    gamemode: GameMode = GameMode.SURVIVAL
    difficulty: Difficulty = Difficulty.NORMAL
    motd: str = Field(default="A Minecraft Server", max_length=256)
    jvm_profile: JvmProfile = JvmProfile.OPTIMIZED
    accept_eula: bool = Field(
        default=False,
        description="true only if the user explicitly accepted the Minecraft EULA "
        "(https://aka.ms/MinecraftEULA); never set by default",
    )


class ModpackProjectResponse(BaseModel):
    project_id: str
    name: str
    description: str
    author: str
    downloads: int
    icon_url: str | None
    page_url: str
    updated: datetime | None
    game_versions: list[str] = Field(description="Minecraft versions, oldest first")
    loaders: list[ModpackLoader] = Field(description="Loaders MineControl installs it for")

    @classmethod
    def build(cls, project: ModpackProject) -> "ModpackProjectResponse":
        return cls(
            project_id=project.project_id,
            name=project.name,
            description=project.description,
            author=project.author,
            downloads=project.downloads,
            icon_url=project.icon_url,
            page_url=project.page_url,
            updated=project.updated,
            game_versions=project.game_versions,
            loaders=project.loaders,
        )


class ModpackSearchResponse(BaseModel):
    items: list[ModpackProjectResponse]
    total: int
    offset: int


class ModpackVersionResponse(BaseModel):
    project_id: str
    version_id: str
    name: str
    channel: VersionChannel
    published: datetime
    game_versions: list[str]
    loaders: list[ModpackLoader]
    installable: bool = Field(description="false: no .mrpack MineControl can verify")
    size_bytes: int | None

    @classmethod
    def build(cls, version: ModpackVersion) -> "ModpackVersionResponse":
        return cls(
            project_id=version.project_id,
            version_id=version.version_id,
            name=version.name,
            channel=version.channel,
            published=version.published,
            game_versions=version.game_versions,
            loaders=version.loaders,
            installable=version.file is not None,
            size_bytes=version.file.size if version.file is not None else None,
        )


class ModpackVersionListResponse(BaseModel):
    project_id: str
    items: list[ModpackVersionResponse]


class ServerModpackResponse(BaseModel):
    """The pack a server was made from."""

    server_id: str
    origin: ModpackOrigin
    project_id: str | None
    version_id: str | None
    name: str
    version: str
    minecraft_version: str
    loader_version: str
    file_name: str
    installed: bool = Field(description="false: its files are not on the server yet")
    files: int
    overrides: int
    page_url: str | None = Field(description="The pack on Modrinth, for a catalogue pack")
    version_url: str | None = Field(description="This exact version on Modrinth")
    download_url: str = Field(description="The pack's .mrpack, to give to the players")
    file_size: int | None = Field(description="None: the pack's file is missing")

    @classmethod
    def build(cls, modpack: ServerModpack, file_size: int | None) -> "ServerModpackResponse":
        files = modpack.contents.get("files", [])
        overrides = modpack.contents.get("overrides", [])
        return cls(
            server_id=modpack.server_id,
            origin=modpack.origin,
            project_id=modpack.project_id,
            version_id=modpack.version_id,
            name=modpack.name,
            version=modpack.version,
            minecraft_version=modpack.minecraft_version,
            loader_version=modpack.loader_version,
            file_name=modpack.file_name,
            installed=modpack.applied_at is not None,
            files=len(files) if isinstance(files, list) else 0,
            overrides=len(overrides) if isinstance(overrides, list) else 0,
            page_url=page_url(modpack.project_id) if modpack.project_id else None,
            version_url=(
                f"{page_url(modpack.project_id)}/version/{quote(modpack.version_id)}"
                if modpack.project_id and modpack.version_id
                else None
            ),
            download_url=f"/api/v1/servers/{modpack.server_id}/modpack/file",
            file_size=file_size,
        )


class ModpackUpdateRequest(BaseModel):
    upload_id: str = Field(pattern=r"^[0-9a-f]{32}$", description="The received new version")


class ModpackChangeResponse(BaseModel):
    path: str
    kind: ChangeKind
    override: bool = Field(description="One of the pack's own files (settings...)")


class ModpackKeptResponse(BaseModel):
    path: str
    reason: KeptReason


class ModpackUpdatePlanResponse(BaseModel):
    """What an update would change; files the user changed are kept and listed."""

    name: str
    version_from: str
    version_to: str
    loader_from: str
    loader_to: str
    changes: list[ModpackChangeResponse]
    kept: list[ModpackKeptResponse]
    settings: list[str] = Field(description="server.properties keys the new pack sets")
    download_bytes: int

    @classmethod
    def build(cls, plan: UpdatePlan) -> "ModpackUpdatePlanResponse":
        return cls(
            name=plan.name,
            version_from=plan.version_from,
            version_to=plan.version_to,
            loader_from=plan.loader_from,
            loader_to=plan.loader_to,
            changes=[
                ModpackChangeResponse(path=item.path, kind=item.kind, override=item.override)
                for item in plan.changes
            ],
            kept=[ModpackKeptResponse(path=item.path, reason=item.reason) for item in plan.kept],
            settings=sorted(plan.settings),
            download_bytes=plan.download_bytes,
        )
