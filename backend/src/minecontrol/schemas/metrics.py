from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.metrics import MetricSample
from minecontrol.services.players import Players, PlayerSource


class MetricSampleResponse(BaseModel):
    at: datetime
    cpu_percent: float | None = Field(
        description="Share of the whole machine (100 = every core); null on the first measure"
    )
    memory_bytes: int
    players: int | None = Field(description="null: unknown")

    @classmethod
    def build(cls, sample: MetricSample) -> "MetricSampleResponse":
        return cls(
            at=sample.at,
            cpu_percent=sample.cpu_percent,
            memory_bytes=sample.memory_bytes,
            players=sample.players,
        )


class PlayersResponse(BaseModel):
    source: PlayerSource = Field(description="msmp: exact; console: estimated from the console")
    online: int
    names: list[str]

    @classmethod
    def build(cls, players: Players) -> "PlayersResponse":
        return cls(source=players.source, online=len(players.names), names=list(players.names))


class ServerMetricsResponse(BaseModel):
    """What a server uses, measured every ``interval_seconds`` (ADR 0016)."""

    server_id: str
    status: ServerStatus
    live: bool = Field(
        description="The samples belong to the running process; false: last run, or none"
    )
    interval_seconds: float
    uptime_seconds: float | None = Field(description="Since the process started; null if stopped")
    memory_max_bytes: int = Field(description="The server's maximum heap (-Xmx)")
    max_players: int
    players: PlayersResponse | None = Field(description="null: stopped, or unknown")
    tps: float | None = Field(
        default=None, description="Ticks per second: not measured yet, always null"
    )
    samples: list[MetricSampleResponse] = Field(description="Oldest first, at most one hour")
