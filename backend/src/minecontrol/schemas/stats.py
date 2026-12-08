"""Players' statistics (ADR 0033)."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from minecontrol.services.stat_history import Period
from minecontrol.services.stats_report import (
    NoStatsReason,
    PlayerLine,
    PlayerStats,
    RecordKind,
    ServerStats,
    Unit,
)


class SummaryModel(BaseModel):
    play_ticks: int = Field(description="Time played, in ticks (20 a second)")
    deaths: int
    mobs_killed: int
    blocks_mined: int
    distance_cm: int = Field(description="All the ways of moving, in centimetres")
    diamonds: int = Field(description="Diamond ore mined (deepslate included)")


class PlayerLineModel(BaseModel):
    uuid: str
    name: str
    last_seen: datetime = Field(description="Last time Minecraft wrote the player's figures")
    summary: SummaryModel

    @classmethod
    def build(cls, line: PlayerLine) -> "PlayerLineModel":
        return cls(
            uuid=line.uuid,
            name=line.name,
            last_seen=line.last_seen,
            summary=SummaryModel.model_validate(line.summary, from_attributes=True),
        )


class RecordModel(BaseModel):
    kind: RecordKind
    player_uuid: str
    player_name: str
    value: int


class ServerStatsResponse(BaseModel):
    period: Period
    history_since: datetime | None = Field(
        description="The period counts only from then: MineControl's history is shorter"
    )
    names_ready: bool = Field(description="French names loaded (else readable ids)")
    skipped: int = Field(description="Statistics files that could not be read")
    reason: NoStatsReason | None = Field(description="Why there is nothing to show")
    totals: SummaryModel
    records: list[RecordModel] = Field(description="Never awarded at zero")
    players: list[PlayerLineModel]

    @classmethod
    def build(cls, stats: ServerStats, names_ready: bool) -> "ServerStatsResponse":
        return cls(
            period=stats.period,
            history_since=stats.history_since,
            names_ready=names_ready,
            skipped=stats.skipped,
            reason=stats.reason,
            totals=SummaryModel.model_validate(stats.totals, from_attributes=True),
            records=[
                RecordModel(
                    kind=record.kind,
                    player_uuid=record.uuid,
                    player_name=record.name,
                    value=record.value,
                )
                for record in stats.records
            ],
            players=[PlayerLineModel.build(line) for line in stats.players],
        )


class StatItemModel(BaseModel):
    id: str = Field(examples=["minecraft:stone"])
    label: str = Field(examples=["Pierre"])
    translated: bool = Field(description="false: name made from the id")
    value: int
    unit: Unit


class StatCategoryModel(BaseModel):
    category: str = Field(examples=["minecraft:mined"])
    items: list[StatItemModel] = Field(description="Largest first")


class DailyPlayModel(BaseModel):
    day: date
    ticks: int = Field(description="Time played that day, in ticks")


class PlayerStatsResponse(PlayerLineModel):
    period: Period
    history_since: datetime | None
    names_ready: bool
    categories: list[StatCategoryModel]
    daily_play: list[DailyPlayModel] = Field(description="The last 30 days of history")

    @classmethod
    def from_stats(cls, stats: PlayerStats, names_ready: bool) -> "PlayerStatsResponse":
        line = PlayerLineModel.build(stats.line)
        return cls(
            **line.model_dump(),
            period=stats.period,
            history_since=stats.history_since,
            names_ready=names_ready,
            categories=[
                StatCategoryModel(
                    category=category.category,
                    items=[
                        StatItemModel(
                            id=item.id,
                            label=item.label,
                            translated=item.translated,
                            value=item.value,
                            unit=item.unit,
                        )
                        for item in category.items
                    ],
                )
                for category in stats.categories
            ],
            daily_play=[DailyPlayModel(day=day, ticks=ticks) for day, ticks in stats.daily_play],
        )
