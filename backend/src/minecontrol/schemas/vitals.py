from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from minecontrol.db.models import VITALS_INTERVALS, ServerSlowdown, VitalsLevel
from minecontrol.services.gc_log import GcSummary
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.plugins import PluginInfo
from minecontrol.services.vitals import Missing, VitalsConfig, VitalsSample
from minecontrol.services.vitals_answers import TickState
from minecontrol.services.vitals_checks import Anomaly, AnomalyCode, AnomalySeverity
from minecontrol.services.vitals_details import Details, arena_name


def _allowed(value: int) -> int:
    if value not in VITALS_INTERVALS:
        raise ValueError(f"one of {', '.join(map(str, VITALS_INTERVALS))}")
    return value


class VitalsSettingsModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: VitalsLevel
    interval_seconds: Annotated[int, AfterValidator(_allowed)] = Field(
        description="Seconds between two measures: 5, 10, 30 or 60"
    )
    slow_tps: float = Field(ge=1, le=19.5, description="Below: a slowdown")
    slow_tick_ms: int = Field(ge=100, le=10_000, description="A tick this long: a slowdown")

    def config(self) -> VitalsConfig:
        return VitalsConfig(self.level, self.interval_seconds, self.slow_tps, self.slow_tick_ms)

    @classmethod
    def build(cls, config: VitalsConfig) -> "VitalsSettingsModel":
        return cls(
            level=config.level,
            interval_seconds=config.interval_seconds,
            slow_tps=config.slow_tps,
            slow_tick_ms=config.slow_tick_ms,
        )


class VitalsSampleResponse(BaseModel):
    """null: not known. Never a zero in its place."""

    at: datetime
    tps: float | None
    average_ms: float | None
    p95_ms: float | None
    p99_ms: float | None
    longest_ms: float | None
    heap_used_bytes: int | None

    @classmethod
    def build(cls, sample: VitalsSample) -> "VitalsSampleResponse":
        return cls(
            at=sample.at,
            tps=sample.tps,
            average_ms=sample.average_ms,
            p95_ms=sample.p95_ms,
            p99_ms=sample.p99_ms,
            longest_ms=sample.longest_ms,
            heap_used_bytes=None if sample.heap is None else sample.heap.used,
        )


class HeapResponse(BaseModel):
    used_bytes: int
    committed_bytes: int
    maximum_bytes: int
    measured_at: datetime
    after_cleaning: bool = Field(
        description="Only known from Java's last cleaning, not from the server now"
    )


class GcResponse(BaseModel):
    pauses: int = Field(description="Since the start of the server")
    total_ms: float
    longest_ms: float | None
    full: int = Field(description="Of the whole memory at once")
    share_percent: float | None = Field(description="Of the time since the start")
    minutes: int = Field(description="How far « recent » goes")
    recent_pauses: int
    recent_average_ms: float | None
    recent_longest_ms: float | None
    last_at: datetime | None

    @classmethod
    def build(cls, gc: GcSummary, uptime_seconds: float) -> "GcResponse":
        share = gc.total_ms / (uptime_seconds * 10) if uptime_seconds > 0 else None
        return cls(
            pauses=gc.pauses,
            total_ms=gc.total_ms,
            longest_ms=gc.longest_ms,
            full=gc.full,
            share_percent=None if share is None else round(share, 2),
            minutes=gc.minutes,
            recent_pauses=gc.recent_pauses,
            recent_average_ms=gc.recent_average_ms,
            recent_longest_ms=gc.recent_longest_ms,
            last_at=None if gc.last is None else gc.last.at,
        )


class SlowdownResponse(BaseModel):
    id: int
    started_at: datetime
    ended_at: datetime
    lowest_tps: float | None
    longest_tick_ms: float | None
    gc_ms: float | None
    players: int | None
    games: list[str]
    backup: bool
    pregeneration: bool

    @classmethod
    def build(cls, row: ServerSlowdown) -> "SlowdownResponse":
        return cls(
            id=row.id,
            started_at=row.started_at,
            ended_at=row.ended_at,
            lowest_tps=row.lowest_tps,
            longest_tick_ms=row.longest_tick_ms,
            gc_ms=row.gc_ms,
            players=row.players,
            games=[item.removeprefix("game:") for item in row.during if item.startswith("game:")],
            backup="backup" in row.during,
            pregeneration="pregen" in row.during,
        )


class VitalsResponse(BaseModel):
    server_id: str
    status: ServerStatus
    settings: VitalsSettingsModel
    ticks_missing: Missing | None = Field(description="Why the last measure has no ticks")
    tick_state: TickState | None
    target_tps: float | None
    samples: list[VitalsSampleResponse] = Field(description="Oldest first")
    heap: HeapResponse | None
    heap_missing: Missing | None
    gc: GcResponse | None
    gc_missing: Missing | None
    slowdowns: list[SlowdownResponse] = Field(description="Newest first")


class WorldVitalsResponse(BaseModel):
    world: str
    loaded_chunks: int
    ticking_chunks: int | None
    entities: int | None


class ArenasResponse(BaseModel):
    total: int | None
    asleep: int | None
    awake: list[str]
    waking: list[str]


class WakeResponse(BaseModel):
    arena: str
    ms: int


class VitalsDetailsResponse(BaseModel):
    worlds: list[WorldVitalsResponse]
    worlds_missing: Missing | None
    arenas: ArenasResponse | None
    arenas_missing: Missing | None
    wakes: list[WakeResponse] | None = Field(
        description="Newest first, since the server started; null: not known"
    )

    @classmethod
    def build(cls, details: Details) -> "VitalsDetailsResponse":
        arenas = details.arenas
        up = 0 if arenas is None else len(arenas.awake) + len(arenas.waking)
        return cls(
            worlds=[
                WorldVitalsResponse(
                    world=world.world,
                    loaded_chunks=world.loaded,
                    ticking_chunks=world.ticking,
                    entities=world.entities,
                )
                for world in details.worlds
            ],
            worlds_missing=details.worlds_missing,
            arenas=None
            if arenas is None
            else ArenasResponse(
                total=arenas.total,
                asleep=None if arenas.total is None else max(0, arenas.total - up),
                awake=[arena_name(arena) for arena in arenas.awake],
                waking=[arena_name(arena) for arena in arenas.waking],
            ),
            arenas_missing=details.arenas_missing,
            wakes=None
            if details.wakes is None
            else [
                WakeResponse(arena=arena_name(wake.arena), ms=wake.ms)
                for wake in reversed(details.wakes)
            ],
        )


class AnomalyResponse(BaseModel):
    code: AnomalyCode
    severity: AnomalySeverity
    number: float | None
    names: list[str]

    @classmethod
    def build(cls, anomaly: Anomaly) -> "AnomalyResponse":
        return cls(
            code=anomaly.code,
            severity=anomaly.severity,
            number=anomaly.number,
            names=anomaly.names,
        )


class InstalledVersionResponse(BaseModel):
    file_name: str
    name: str | None
    version: str | None
    enabled: bool

    @classmethod
    def build(cls, plugin: PluginInfo) -> "InstalledVersionResponse":
        return cls(
            file_name=plugin.file_name,
            name=plugin.name,
            version=plugin.version,
            enabled=plugin.enabled,
        )


class VitalsChecksResponse(BaseModel):
    anomalies: list[AnomalyResponse] = Field(description="The worst first")
    minecontrol_version: str
    minecraft_version: str
    software: str
    software_build: int | None
    loader_version: str | None
    java_major: int
    java_version: str | None = Field(description="null: that Java is not installed")
    minigames_revision: int | None = Field(description="null: not a server of minigames")
    minigames_available: int | None
    plugins: list[InstalledVersionResponse]
