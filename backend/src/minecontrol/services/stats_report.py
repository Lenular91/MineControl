"""Players' statistics for a period: ranking, records and one player's sheet (ADR 0033)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, tzinfo
from enum import StrEnum
from itertools import pairwise
from pathlib import Path

from minecontrol.services.errors import NotFoundError
from minecontrol.services.player_stats import (
    BROKEN,
    CRAFTED,
    CUSTOM,
    DROPPED,
    KILLED,
    KILLED_BY,
    MINED,
    PICKED_UP,
    USED,
    PlayerFile,
    Stats,
    Summary,
    file_count,
    read_stats,
    summarize,
)
from minecontrol.services.stat_history import Period, StatHistory, period_start, subtract
from minecontrol.services.stat_names import Translations, readable

# Statistics first written by 1.7.2 (released 2013-10-25).
STATS_SINCE = datetime(2013, 10, 25, tzinfo=UTC)
CATEGORY_ORDER = (MINED, CRAFTED, USED, BROKEN, PICKED_UP, DROPPED, KILLED, KILLED_BY, CUSTOM)
# "custom" statistics counted in ticks (the others are counts, or cm for *_one_cm).
_TICKS = {
    "play_time",
    "play_one_minute",
    "total_world_time",
    "time_since_death",
    "time_since_rest",
    "sneak_time",
}
DAILY_DAYS = 30


class NoStatsReason(StrEnum):
    NO_PLAYERS = "no_players"
    VERSION_TOO_OLD = "version_too_old"


class Unit(StrEnum):
    COUNT = "count"
    TICKS = "ticks"
    CM = "cm"


class RecordKind(StrEnum):
    PLAY_TIME = "play_time"
    DEATHS = "deaths"
    BLOCKS_MINED = "blocks_mined"
    MOBS_KILLED = "mobs_killed"
    DISTANCE = "distance"
    DIAMONDS = "diamonds"


_RECORD_FIELDS = {
    RecordKind.PLAY_TIME: "play_ticks",
    RecordKind.DEATHS: "deaths",
    RecordKind.BLOCKS_MINED: "blocks_mined",
    RecordKind.MOBS_KILLED: "mobs_killed",
    RecordKind.DISTANCE: "distance_cm",
    RecordKind.DIAMONDS: "diamonds",
}


@dataclass(frozen=True)
class PlayerLine:
    uuid: str
    name: str
    last_seen: datetime
    summary: Summary


@dataclass(frozen=True)
class Record:
    kind: RecordKind
    uuid: str
    name: str
    value: int


@dataclass(frozen=True)
class ServerStats:
    period: Period
    history_since: datetime | None  # the period counts only from then
    skipped: int
    reason: NoStatsReason | None
    totals: Summary
    records: list[Record]
    players: list[PlayerLine]


@dataclass(frozen=True)
class StatItem:
    id: str
    label: str
    translated: bool
    value: int
    unit: Unit


@dataclass(frozen=True)
class StatCategory:
    category: str
    items: list[StatItem]


@dataclass(frozen=True)
class PlayerStats:
    line: PlayerLine
    period: Period
    history_since: datetime | None
    categories: list[StatCategory]
    daily_play: list[tuple[date, int]]  # ticks played each day


def unit_of(category: str, stat_id: str) -> Unit:
    if category != CUSTOM:
        return Unit.COUNT
    path = stat_id.rpartition(":")[2]
    if path.endswith("_one_cm"):
        return Unit.CM
    return Unit.TICKS if path in _TICKS else Unit.COUNT


class StatsReport:
    def __init__(
        self,
        history: StatHistory,
        *,
        now: datetime,
        zone: tzinfo | None = None,
    ) -> None:
        self.history = history
        self.now = now
        self.zone = zone

    def _for_period(
        self, server_id: str, player: PlayerFile, period: Period
    ) -> tuple[Stats, datetime | None]:
        start = period_start(period, self.now, self.zone)
        if start is None:
            return player.stats, None
        base, since = self.history.baseline(server_id, player.uuid, start, player.stats)
        return subtract(player.stats, base), since

    def server(
        self, server_id: str, server_dir: Path, period: Period, released: datetime | None
    ) -> ServerStats:
        read = read_stats(server_dir)
        lines: list[PlayerLine] = []
        since: datetime | None = None
        for player in read.players:
            stats, player_since = self._for_period(server_id, player, period)
            if player_since is not None and (since is None or player_since > since):
                since = player_since
            lines.append(PlayerLine(player.uuid, player.name, player.last_seen, summarize(stats)))
        reason = None
        if not read.players and not file_count(server_dir):
            too_old = released is not None and released < STATS_SINCE
            reason = NoStatsReason.VERSION_TOO_OLD if too_old else NoStatsReason.NO_PLAYERS
        lines.sort(key=lambda line: (-line.summary.play_ticks, line.name.lower()))
        return ServerStats(
            period=period,
            history_since=since,
            skipped=read.skipped,
            reason=reason,
            totals=_total(line.summary for line in lines),
            records=_records(lines),
            players=lines,
        )

    def player(
        self,
        server_id: str,
        server_dir: Path,
        uuid: str,
        period: Period,
        names: Translations | None,
    ) -> PlayerStats:
        player = next((p for p in read_stats(server_dir).players if p.uuid == uuid), None)
        if player is None:
            raise NotFoundError("player_not_found", "Ce joueur n'a pas de statistiques ici.")
        stats, since = self._for_period(server_id, player, period)
        categories = []
        ordered = [*CATEGORY_ORDER, *sorted(set(stats) - set(CATEGORY_ORDER))]
        for category in ordered:
            values = stats.get(category)
            if not values:
                continue
            items = []
            for stat_id, value in values.items():
                label, translated = (
                    names.label(category, stat_id) if names else (readable(stat_id), False)
                )
                items.append(
                    StatItem(stat_id, label, translated, value, unit_of(category, stat_id))
                )
            items.sort(key=lambda item: (-item.value, item.label.lower()))
            categories.append(StatCategory(category, items))
        line = PlayerLine(player.uuid, player.name, player.last_seen, summarize(stats))
        return PlayerStats(line, period, since, categories, self._daily(server_id, player))

    def _daily(self, server_id: str, player: PlayerFile) -> list[tuple[date, int]]:
        points = dict(self.history.daily_play(server_id, player.uuid, DAILY_DAYS, self.zone))
        points[self.now.astimezone(self.zone).date()] = summarize(player.stats).play_ticks
        ordered = sorted(points.items())
        daily = []
        for (_, before), (day, after) in pairwise(ordered):
            daily.append((day, after - before if after >= before else after))
        return daily


def _total(summaries: Iterable[Summary]) -> Summary:
    total = Summary(0, 0, 0, 0, 0, 0)
    for summary in summaries:
        total = Summary(
            total.play_ticks + summary.play_ticks,
            total.deaths + summary.deaths,
            total.mobs_killed + summary.mobs_killed,
            total.blocks_mined + summary.blocks_mined,
            total.distance_cm + summary.distance_cm,
            total.diamonds + summary.diamonds,
        )
    return total


def _records(lines: list[PlayerLine]) -> list[Record]:
    records = []
    for kind, field in _RECORD_FIELDS.items():
        best = max(lines, key=lambda line: getattr(line.summary, field), default=None)
        if best is None or getattr(best.summary, field) <= 0:
            continue  # never awarded at zero
        records.append(Record(kind, best.uuid, best.name, getattr(best.summary, field)))
    return records
