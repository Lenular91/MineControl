from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.db.models import (
    Difficulty,
    EventLevel,
    GameMode,
    InstallState,
    Server,
    ServerSoftware,
)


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
