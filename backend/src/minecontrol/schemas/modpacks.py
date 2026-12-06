"""Modrinth modpacks (ADR 0025)."""

from pydantic import BaseModel, Field

from minecontrol.db.models import (
    MAX_SERVER_PORT,
    MIN_MEMORY_MB,
    MIN_SERVER_PORT,
    Difficulty,
    GameMode,
    JvmProfile,
)
from minecontrol.services.modpacks import Modpack


class ModpackPreviewResponse(BaseModel):
    """What a received pack holds, shown before a server is made of it."""

    upload_id: str = Field(description="Names the received pack when creating the server")
    name: str
    version: str
    summary: str | None
    minecraft_version: str
    loader: str = Field(description="Always fabric")
    loader_version: str
    files: int = Field(description="Files downloaded for the server")
    download_bytes: int
    overrides: int = Field(description="The pack's own files (settings...)")
    client_only: int = Field(description="Files left out: only for the players' game")
    protected: list[str] = Field(description="Files left out: MineControl owns them")

    @classmethod
    def build(cls, upload_id: str, pack: Modpack) -> "ModpackPreviewResponse":
        return cls(
            upload_id=upload_id,
            name=pack.name,
            version=pack.version,
            summary=pack.summary,
            minecraft_version=pack.minecraft,
            loader="fabric",
            loader_version=pack.loader_version,
            files=len(pack.files),
            download_bytes=pack.download_bytes,
            overrides=pack.override_count,
            client_only=pack.client_only,
            protected=list(pack.protected),
        )


class ModpackServerCreateRequest(BaseModel):
    """A new server made of a received pack: its software, Minecraft version and
    Fabric loader are the pack's."""

    upload_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    file_name: str = Field(
        default="", max_length=255, description="The pack's file name, offered to the players"
    )
    name: str = Field(min_length=1, max_length=64, examples=["Survie moddée"])
    memory_min_mb: int = Field(default=2048, ge=MIN_MEMORY_MB)
    memory_max_mb: int = Field(default=4096, ge=MIN_MEMORY_MB)
    port: int = Field(default=25565, ge=MIN_SERVER_PORT, le=MAX_SERVER_PORT)
    max_players: int = Field(default=20, ge=1, le=1000)
    gamemode: GameMode = GameMode.SURVIVAL
    difficulty: Difficulty = Difficulty.NORMAL
    motd: str = Field(default="A Minecraft Server", max_length=150)
    jvm_profile: JvmProfile = JvmProfile.OPTIMIZED
    accept_eula: bool = Field(
        default=False,
        description="true only if the user explicitly accepted the Minecraft EULA "
        "(https://aka.ms/MinecraftEULA); never set by default",
    )
