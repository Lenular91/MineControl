"""Datapacks of a server's world (ADR 0034)."""

from pydantic import BaseModel, Field

from minecontrol.db.models import PluginSource
from minecontrol.schemas.plugins import (
    CatalogDependencyResponse,
    CatalogVersionResponse,
    PluginUpdateResponse,
)
from minecontrol.services.datapack_changes import Pending
from minecontrol.services.datapack_installer import DatapackInstallResult, DatapackUpdateCheck
from minecontrol.services.datapacks import DatapackInfo, DatapackProblem, DatapacksView
from minecontrol.services.lifecycle import ServerStatus


class DatapackOriginResponse(BaseModel):
    project_id: str = Field(description="Modrinth id")
    project_name: str
    version_id: str
    version_name: str


class DatapackResponse(BaseModel):
    file_name: str = Field(description="An archive (.zip, .zip.disabled) or a folder")
    enabled: bool
    is_folder: bool
    size_bytes: int = Field(description="0 for a folder")
    description: str | None = Field(description="From pack.mcmeta, plain text")
    pack_format: int | None
    worldgen: bool = Field(description="Changes how the world is generated")
    problem: DatapackProblem | None = Field(description="Minecraft will not load it")
    origin: DatapackOriginResponse | None = Field(description="None: added by hand")

    @classmethod
    def build(cls, pack: DatapackInfo) -> "DatapackResponse":
        origin = pack.origin
        return cls(
            file_name=pack.file_name,
            enabled=pack.enabled,
            is_folder=pack.is_folder,
            size_bytes=pack.size_bytes,
            description=pack.description,
            pack_format=pack.pack_format,
            worldgen=pack.worldgen,
            problem=pack.problem,
            origin=None
            if origin is None
            else DatapackOriginResponse(
                project_id=origin.project_id,
                project_name=origin.project_name,
                version_id=origin.version_id,
                version_name=origin.version_name,
            ),
        )


class PendingResponse(BaseModel):
    worldgen: bool = Field(description="True: a restart is needed, reload is not enough")


class ServerDatapacksResponse(BaseModel):
    server_id: str
    supported: bool = Field(description="False before Minecraft 1.13")
    world_exists: bool = Field(description="False: the world is created at the next start")
    status: ServerStatus
    items: list[DatapackResponse] = Field(description="By name")
    pending: PendingResponse | None = Field(
        description="Changes made while the server runs, not applied yet"
    )

    @classmethod
    def build(
        cls, server_id: str, status: ServerStatus, view: DatapacksView, pending: Pending | None
    ) -> "ServerDatapacksResponse":
        return cls(
            server_id=server_id,
            supported=view.supported,
            world_exists=view.world_exists,
            status=status,
            items=[DatapackResponse.build(pack) for pack in view.datapacks],
            pending=None if pending is None else PendingResponse(worldgen=pending.worldgen),
        )


class DatapackStateRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    enabled: bool


class DatapackInstallRequest(BaseModel):
    source: PluginSource = Field(description="Modrinth only")
    project_id: str = Field(min_length=1, max_length=64)
    version_id: str = Field(min_length=1, max_length=100, description="From the versions list")


class DatapackInstallResponse(ServerDatapacksResponse):
    installed: str = Field(description="The new archive's name in datapacks/")
    missing_dependencies: list[CatalogDependencyResponse] = Field(
        description="Required by this version and not installed: install them too"
    )

    @classmethod
    def from_result(
        cls, listing: ServerDatapacksResponse, result: DatapackInstallResult
    ) -> "DatapackInstallResponse":
        return cls(
            **listing.model_dump(),
            installed=result.file_name,
            missing_dependencies=[
                CatalogDependencyResponse(name=item.name, project_id=item.project_id)
                for item in result.missing_dependencies
            ],
        )


class DatapackUpdatesResponse(BaseModel):
    server_id: str
    minecraft_version: str
    items: list[PluginUpdateResponse] = Field(description="Datapacks installed by MineControl")

    @classmethod
    def build(
        cls, server_id: str, minecraft_version: str, checks: list[DatapackUpdateCheck]
    ) -> "DatapackUpdatesResponse":
        return cls(
            server_id=server_id,
            minecraft_version=minecraft_version,
            items=[
                PluginUpdateResponse(
                    file_name=check.file_name,
                    source=PluginSource.MODRINTH,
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


class DatapackUpdateRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255, description="The archive in datapacks/")
    version_id: str = Field(min_length=1, max_length=100, description="The version to install")
