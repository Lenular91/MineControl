from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.db.models import (
    MAX_SERVER_PORT,
    MIN_MEMORY_MB,
    MIN_SERVER_PORT,
    Difficulty,
    EventLevel,
    GameMode,
    InstallState,
    Server,
    ServerSoftware,
)
from minecontrol.services.java_runtimes import InstallPhase


class ServerResponse(BaseModel):
    """A configured server. Secrets (MSMP) are never exposed."""

    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    name: str
    software: ServerSoftware
    minecraft_version: str = Field(examples=["26.3"])
    software_build: int | None = Field(description="Paper build number")
    java_major: int = Field(examples=[25])
    memory_min_mb: int
    memory_max_mb: int
    port: int
    max_players: int
    gamemode: GameMode
    difficulty: Difficulty
    motd: str
    install_state: InstallState
    eula_accepted_at: datetime | None = Field(
        description="null until the user explicitly accepts the Minecraft EULA"
    )
    running: bool = Field(description="A run of this server is open")
    created_at: datetime
    updated_at: datetime

    @classmethod
    def build(cls, server: Server, *, running: bool) -> "ServerResponse":
        return cls(
            id=server.id,
            name=server.name,
            software=server.software,
            minecraft_version=server.minecraft_version,
            software_build=server.software_build,
            java_major=server.java_major,
            memory_min_mb=server.memory_min_mb,
            memory_max_mb=server.memory_max_mb,
            port=server.port,
            max_players=server.max_players,
            gamemode=server.gamemode,
            difficulty=server.difficulty,
            motd=server.motd,
            install_state=server.install_state,
            eula_accepted_at=server.eula_accepted_at,
            running=running,
            created_at=server.created_at,
            updated_at=server.updated_at,
        )


class ServerListResponse(BaseModel):
    items: list[ServerResponse]
    total: int = Field(ge=0)
    running: int = Field(ge=0, description="Servers with an open run")


class EventResponse(BaseModel):
    id: int
    created_at: datetime
    level: EventLevel
    kind: str = Field(examples=["server.created"])
    message: str
    server_id: str | None = Field(description="null for app events or deleted servers")


class EventListResponse(BaseModel):
    items: list[EventResponse] = Field(description="Newest first")


class ServerCreateRequest(BaseModel):
    """A new server. Its Java version and Paper build come from the catalogue."""

    name: str = Field(min_length=1, max_length=64, examples=["Survie entre amis"])
    software: ServerSoftware
    minecraft_version: str = Field(min_length=1, max_length=64, examples=["26.3"])
    memory_min_mb: int = Field(default=1024, ge=MIN_MEMORY_MB)
    memory_max_mb: int = Field(default=2048, ge=MIN_MEMORY_MB)
    port: int = Field(default=25565, ge=MIN_SERVER_PORT, le=MAX_SERVER_PORT)
    max_players: int = Field(default=20, ge=1, le=1000)
    gamemode: GameMode = GameMode.SURVIVAL
    difficulty: Difficulty = Difficulty.NORMAL
    motd: str = Field(default="A Minecraft Server", max_length=150)
    accept_eula: bool = Field(
        default=False,
        description="true only if the user explicitly accepted the Minecraft EULA "
        "(https://aka.ms/MinecraftEULA); never set by default",
    )


class ServerInstallResponse(BaseModel):
    """Progress of the installation of a server's files."""

    server_id: str
    phase: InstallPhase
    downloaded_bytes: int
    total_bytes: int
    error_code: str | None
    error_message: str | None
    started_at: datetime


class ServerUpdateRequest(BaseModel):
    """Fields left out are unchanged. Version and software cannot be changed here."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=64)
    memory_min_mb: int | None = Field(default=None, ge=MIN_MEMORY_MB)
    memory_max_mb: int | None = Field(default=None, ge=MIN_MEMORY_MB)
    port: int | None = Field(default=None, ge=MIN_SERVER_PORT, le=MAX_SERVER_PORT)
    max_players: int | None = Field(default=None, ge=1, le=1000)
    gamemode: GameMode | None = None
    difficulty: Difficulty | None = None
    motd: str | None = Field(default=None, max_length=150)


class EulaRequest(BaseModel):
    accept: Literal[True] = Field(
        description="The user read and explicitly accepted https://aka.ms/MinecraftEULA"
    )
