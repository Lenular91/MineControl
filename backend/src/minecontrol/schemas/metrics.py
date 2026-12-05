from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.metrics import MetricSample
from minecontrol.services.players import Players, PlayerSource
from minecontrol.services.tps import TickState, TpsReading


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


class TpsResponse(BaseModel):
    """A measure asked by the user (ADR 0021): the server's answer to a command."""

    tps: float = Field(description="Ticks per second, at most the target")
    target: float = Field(description="Ticks per second the server aims at (20 by default)")
    mspt: float | None = Field(description="Average milliseconds per tick (Vanilla only)")
    state: TickState | None = Field(description="Tick state (Vanilla only)")
    command: str = Field(description="What was sent: tps (Paper) or tick query (Vanilla)")
    measured_at: datetime

    @classmethod
    def build(cls, reading: TpsReading) -> "TpsResponse":
        return cls(
            tps=reading.tps,
            target=reading.target,
            mspt=reading.mspt,
            state=reading.state,
            command=reading.command,
            measured_at=reading.measured_at,
        )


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
    tps: TpsResponse | None = Field(
        default=None, description="The last measure asked during this run; null: none"
    )
    samples: list[MetricSampleResponse] = Field(description="Oldest first, at most one hour")
