from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import (
    MAX_SERVER_PORT,
    MIN_MEMORY_MB,
    MIN_SERVER_PORT,
    Difficulty,
    EventLevel,
    FkCombat,
    FkGame,
    GameMode,
    InstallState,
    JvmProfile,
    Server,
    ServerSoftware,
)
from minecontrol.services.fk_commands import is_player
from minecontrol.services.fk_layout import MAX_TEAMS
from minecontrol.services.fk_maps import MAP_CAPACITY
from minecontrol.services.java_runtimes import InstallPhase
from minecontrol.services.lifecycle import LiveMetrics, ServerStatus, StatusView
from minecontrol.services.players import PlayerSource
from minecontrol.services.server_icon import icon_version


class ProcessMetricsResponse(BaseModel):
    """The last measure of this process (every 5 s; ADR 0016)."""

    sampled_at: datetime
    cpu_percent: float | None = Field(
        description="Share of the whole machine (100 = every core); null on the first measure"
    )
    memory_bytes: int = Field(description="Resident memory of the Java process")
    players_online: int | None = Field(description="null: unknown (orphan without MSMP)")
    players_source: PlayerSource | None = Field(
        description="msmp: exact; console: estimated from the console"
    )

    @classmethod
    def build(cls, live: LiveMetrics) -> "ProcessMetricsResponse":
        return cls(
            sampled_at=live.sample.at,
            cpu_percent=live.sample.cpu_percent,
            memory_bytes=live.sample.memory_bytes,
            players_online=len(live.players.names) if live.players else None,
            players_source=live.players.source if live.players else None,
        )


class ProcessResponse(BaseModel):
    """The server's Java process, while it has one."""

    pid: int
    started_at: datetime
    ready_at: datetime | None = Field(description="When it printed Done; null while starting")
    stop_requested_at: datetime | None
    can_force_stop: bool = Field(
        description="A forced stop is allowed now (no graceful way, or it timed out)"
    )
    graceful_stop_available: bool = Field(
        description="false for an orphan without the management protocol (before 1.21.9)"
    )
    metrics: ProcessMetricsResponse | None = Field(
        description="null until the process has been measured once"
    )


TIME_PATTERN = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


def minute_to_time(minute: int | None) -> str | None:
    """540 -> "09:00": minutes after midnight as the PC's clock shows them."""
    return None if minute is None else f"{minute // 60:02d}:{minute % 60:02d}"


def time_to_minute(value: str | None) -> int | None:
    if value is None:
        return None
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


class ReliabilityResponse(BaseModel):
    """What MineControl does on its own for this server (ADR 0023)."""

    restart_on_crash: bool = Field(description="Started again after a crash, 3 times in 10 min")
    daily_restart_time: str | None = Field(
        pattern=TIME_PATTERN,
        examples=["04:00"],
        description="Restarted every day at this time of the PC's clock; null: never",
    )
    start_with_app: bool = Field(description="Started when MineControl starts")

    @classmethod
    def build(cls, server: Server) -> "ReliabilityResponse":
        return cls(
            restart_on_crash=server.restart_on_crash,
            daily_restart_time=minute_to_time(server.daily_restart_minute),
            start_with_app=server.start_with_app,
        )


class CrashRestartResponse(BaseModel):
    """A crashed server MineControl will start again."""

    at: datetime = Field(description="When it will be started")
    attempt: int = Field(ge=1, description="This restart's number since the first crash")
    max_attempts: int = Field(description="Restarts allowed in 10 min before giving up")


class DifficultyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    difficulty: Difficulty


class ReliabilityRequest(BaseModel):
    """The three settings, all given: a server's reliability is set as a whole."""

    model_config = ConfigDict(extra="forbid")

    restart_on_crash: bool
    daily_restart_time: str | None = Field(pattern=TIME_PATTERN, examples=["04:00"])
    start_with_app: bool


class FkCreate(BaseModel):
    """A Fallen Kingdom server (ADR 0042): its combat and the players expected."""

    combat: FkCombat = Field(
        description="modern; modern_old_combat (OldCombatMechanics); legacy (Minecraft 1.8.8)"
    )
    expected_players: int = Field(ge=2, le=40, description="Sets the map's size; changeable")

    groups: list[list[str]] = Field(default_factory=list, max_length=MAX_TEAMS)
    map_id: str = Field(default="", max_length=16)
    host: str | None = Field(default=None, max_length=16)

    @model_validator(mode="after")
    def check_lineup(self) -> "FkCreate":
        if self.groups and not 2 <= len(self.groups) <= self.expected_players:
            raise ValueError("Invalid team count.")
        if self.map_id and (not self.groups or len(self.groups) > MAP_CAPACITY.get(self.map_id, 0)):
            raise ValueError("Invalid map for this team count.")
        players = [name for group in self.groups for name in group]
        if len(players) > self.expected_players:
            raise ValueError("Too many players.")
        if self.host is not None:
            players.append(self.host)
        if any(not is_player(name) for name in players):
            raise ValueError("Invalid player.")
        if len({name.casefold() for name in players}) != len(players):
            raise ValueError("Duplicate player or game master.")
        return self


class FkSummary(BaseModel):
    combat: FkCombat
    expected_players: int
    border_side: int = Field(description="The world border's side, in blocks")

    @classmethod
    def build(cls, game: FkGame | None) -> "FkSummary | None":
        if game is None:
            return None
        return cls(
            combat=game.combat,
            expected_players=game.expected_players,
            border_side=game.border_side,
        )


class ServerResponse(BaseModel):
    """A configured server. Secrets (MSMP) are never exposed."""

    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    name: str
    software: ServerSoftware
    minecraft_version: str = Field(examples=["26.3"])
    software_build: int | None = Field(description="Paper build number")
    loader_version: str | None = Field(description="Fabric loader installed")
    java_major: int = Field(examples=[25])
    memory_min_mb: int
    memory_max_mb: int
    port: int
    max_players: int
    gamemode: GameMode
    difficulty: Difficulty
    motd: str
    jvm_profile: JvmProfile = Field(description="Java options the server starts with")
    install_state: InstallState
    eula_accepted_at: datetime | None = Field(
        description="null until the user explicitly accepts the Minecraft EULA"
    )
    running: bool = Field(description="The server has a process (any status but stopped)")
    status: ServerStatus
    process: ProcessResponse | None
    reliability: ReliabilityResponse
    open_to_friends: bool = Field(description="Port opened on the box while it runs (ADR 0032)")
    vanilla_optimized: bool = Field(
        description="A Fabric server with performance mods, shown as Vanilla (ADR 0038)"
    )
    fallen_kingdom: FkSummary | None = Field(
        description="A server made for Fallen Kingdom (ADR 0042); None: a classic server"
    )
    minigames: bool = Field(description="A lobby with minigames (ADR 0053)")
    crash_restart: CrashRestartResponse | None = Field(
        description="Set while a crashed server waits to be started again"
    )
    crash_restart_abandoned: bool = Field(
        description="Stopped after too many crashes: no restart until the user starts it"
    )
    scheduled_restart_at: datetime | None = Field(
        description="Set during a daily restart's countdown: players were warned"
    )
    icon_version: int | None = Field(
        description="When server-icon.png last changed (ns), to reload it; null: no icon (ADR 0040)"
    )
    created_at: datetime
    updated_at: datetime

    @classmethod
    def build(cls, server: Server, view: StatusView, layout: DataLayout) -> "ServerResponse":
        return cls(
            id=server.id,
            icon_version=icon_version(layout.server_dir(server.id)),
            name=server.name,
            software=server.software,
            minecraft_version=server.minecraft_version,
            software_build=server.software_build,
            loader_version=server.loader_version,
            java_major=server.java_major,
            memory_min_mb=server.memory_min_mb,
            memory_max_mb=server.memory_max_mb,
            port=server.port,
            max_players=server.max_players,
            gamemode=server.gamemode,
            difficulty=server.difficulty,
            motd=server.motd,
            jvm_profile=server.jvm_profile,
            install_state=server.install_state,
            eula_accepted_at=server.eula_accepted_at,
            running=view.active,
            status=view.status,
            process=(
                ProcessResponse(
                    pid=view.process.pid,
                    started_at=view.process.started_at,
                    ready_at=view.process.ready_at,
                    stop_requested_at=view.process.stop_requested_at,
                    can_force_stop=view.process.can_force_stop,
                    graceful_stop_available=view.process.graceful_stop_available,
                    metrics=(
                        ProcessMetricsResponse.build(view.process.metrics)
                        if view.process.metrics
                        else None
                    ),
                )
                if view.process
                else None
            ),
            reliability=ReliabilityResponse.build(server),
            open_to_friends=server.open_to_friends,
            vanilla_optimized=server.vanilla_optimized,
            fallen_kingdom=FkSummary.build(server.fk_game),
            minigames=server.minigames,
            crash_restart=(
                CrashRestartResponse(
                    at=view.crash_restart.at,
                    attempt=view.crash_restart.attempt,
                    max_attempts=view.crash_restart.max_attempts,
                )
                if view.crash_restart
                else None
            ),
            crash_restart_abandoned=view.crash_restart_abandoned,
            scheduled_restart_at=view.scheduled_restart_at,
            created_at=server.created_at,
            updated_at=server.updated_at,
        )


class ServerListResponse(BaseModel):
    items: list[ServerResponse]
    total: int = Field(ge=0)
    running: int = Field(ge=0, description="Servers with a process")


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
    motd: str = Field(default="A Minecraft Server", max_length=256)
    jvm_profile: JvmProfile = Field(
        default=JvmProfile.OPTIMIZED,
        description="Java options: optimized (G1 tuned for Minecraft) or standard (memory only)",
    )
    accept_eula: bool = Field(
        default=False,
        description="true only if the user explicitly accepted the Minecraft EULA "
        "(https://aka.ms/MinecraftEULA); never set by default",
    )
    fabric_api: bool = Field(
        default=True,
        description="Fabric only: also install Fabric API from Modrinth; ignored otherwise. "
        "A failure does not fail the server's installation",
    )
    optimized: bool = Field(
        default=False,
        description="Performance mods and smoother settings (ADR 0038): Fabric, NeoForge "
        "and Forge get their loader's mods; Vanilla runs on Fabric when Fabric covers the "
        "version, otherwise stays plain Vanilla; ignored for Paper",
    )
    pregen: bool = Field(
        default=False,
        description="Install Chunky and pre-generate the world around the spawn (ADR 0039); "
        "ignored for plain Vanilla",
    )
    fallen_kingdom: FkCreate | None = Field(
        default=None,
        description="Make a Fallen Kingdom server (Paper only); max_players becomes the "
        "expected players",
    )
    minigames: bool = Field(
        default=False,
        description="Make a minigames server (ADR 0053): Paper and the version given by "
        "/minigames only; game mode, difficulty and pre-generation are then ignored",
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
    motd: str | None = Field(default=None, max_length=256)
    jvm_profile: JvmProfile | None = None


class EulaRequest(BaseModel):
    accept: Literal[True] = Field(
        description="The user read and explicitly accepted https://aka.ms/MinecraftEULA"
    )
