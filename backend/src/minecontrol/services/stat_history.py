"""History of players' statistics: "this week" and "this month" (ADR 0033).

Minecraft only keeps totals. MineControl takes a snapshot of a player's
statistics when they changed: once a day while the server runs, when it stops,
and when MineControl starts. A period's value is the current total minus the
player's last snapshot taken before the period began.

- A player without a snapshot before the period, on a server whose history
  began earlier, is new: counted from zero.
- If the server's history began after the period, the player's first
  snapshot is the base, and the period says since when it counts.
- A value smaller than its base (world created again) is taken as it is.
"""

import json
import logging
import threading
import zlib
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, tzinfo
from enum import StrEnum

from sqlalchemy import func, select

from minecontrol.core.paths import DataLayout, UnsafePathError
from minecontrol.db.database import Database
from minecontrol.db.models import PlayerStatSnapshot, Server, StopReason
from minecontrol.db.types import utc_now
from minecontrol.services.player_stats import CUSTOM, Stats, read_stats, stats_mtime

logger = logging.getLogger(__name__)

CHECK_SECONDS = 3600.0
DAILY = timedelta(days=1)


class Period(StrEnum):
    TOTAL = "total"
    MONTH = "month"
    WEEK = "week"


def period_start(period: Period, now: datetime, zone: tzinfo | None = None) -> datetime | None:
    """Monday 00:00 or the 1st at 00:00, on the PC's clock; None for the total."""
    if period is Period.TOTAL:
        return None
    local = now.astimezone(zone)
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    start = (
        midnight - timedelta(days=local.weekday())
        if period is Period.WEEK
        else (midnight.replace(day=1))
    )
    return start.astimezone(UTC)


def subtract(current: Stats, base: Stats) -> Stats:
    result: Stats = {}
    for category, values in current.items():
        before = base.get(category, {})
        kept = {}
        for key, value in values.items():
            old = before.get(key, 0)
            change = value - old if value >= old else value  # smaller: a new world
            if change:
                kept[key] = change
        if kept:
            result[category] = kept
    return result


def _encode(stats: Stats) -> bytes:
    return zlib.compress(json.dumps(stats, separators=(",", ":")).encode("utf-8"))


def _decode(data: bytes) -> Stats:
    decoded: Stats = json.loads(zlib.decompress(data))
    return decoded


class StatHistory:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        *,
        clock: Callable[[], datetime] = utc_now,
        running: Callable[[], list[str]] = list,
        check_every: float = CHECK_SECONDS,
    ) -> None:
        self.database = database
        self.layout = layout
        self.clock = clock
        self.running = running
        self.check_every = check_every
        self._lock = threading.Lock()  # one snapshot at a time
        self._rounds: dict[str, datetime] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ snapshots

    def snapshot(self, server_id: str) -> int:
        """Snapshot the players whose file changed since their last one; how many."""
        try:
            server_dir = self.layout.server_dir(server_id)
        except UnsafePathError:
            return 0
        with self._lock, self.database.session() as session:
            if session.get(Server, server_id) is None:
                return 0  # deleted
            last = dict(
                session.execute(
                    select(PlayerStatSnapshot.uuid, func.max(PlayerStatSnapshot.taken_at))
                    .where(PlayerStatSnapshot.server_id == server_id)
                    .group_by(PlayerStatSnapshot.uuid)
                ).all()
            )
            changed = {
                uuid
                for uuid, modified in stats_mtime(server_dir).items()
                if uuid not in last or modified > last[uuid].timestamp()
            }
            if not changed:
                return 0
            now = self.clock()
            taken = 0
            for player in read_stats(server_dir).players:
                if player.uuid in changed:
                    session.add(
                        PlayerStatSnapshot(
                            server_id=server_id,
                            uuid=player.uuid,
                            taken_at=now,
                            data=_encode(player.stats),
                        )
                    )
                    taken += 1
            session.commit()
            return taken

    def on_exit(self, server_id: str, reason: StopReason) -> None:
        """A ``ProcessManager`` exit listener: the last figures of the run."""
        try:
            self.snapshot(server_id)
        except Exception:
            logger.exception("Statistics snapshot of server %s failed", server_id)

    def snapshot_all(self) -> None:
        with self.database.session() as session:
            server_ids = list(session.scalars(select(Server.id)))
        for server_id in server_ids:
            try:
                self.snapshot(server_id)
            except Exception:
                logger.exception("Statistics snapshot of server %s failed", server_id)

    def daily_round(self, server_ids: list[str]) -> None:
        """Running servers: at most one snapshot a day each."""
        now = self.clock()
        for server_id in server_ids:
            last = self._rounds.get(server_id)
            if last is not None and now - last < DAILY:
                continue
            self._rounds[server_id] = now
            try:
                self.snapshot(server_id)
            except Exception:
                logger.exception("Statistics snapshot of server %s failed", server_id)

    def start(self) -> None:
        def loop() -> None:
            self.snapshot_all()  # stopped servers played since the last launch
            while not self._stop.wait(self.check_every):
                self.daily_round(self.running())

        self._thread = threading.Thread(target=loop, name="minecontrol-stat-history", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(5)

    # ------------------------------------------------------------------ periods

    def baseline(
        self, server_id: str, uuid: str, start: datetime, current: Stats
    ) -> tuple[Stats, datetime | None]:
        """What to subtract from ``current`` for a period starting at ``start``,
        and since when the period really counts (None: since its start)."""
        with self.database.session() as session:
            before = session.scalars(
                select(PlayerStatSnapshot)
                .where(
                    PlayerStatSnapshot.server_id == server_id,
                    PlayerStatSnapshot.uuid == uuid,
                    PlayerStatSnapshot.taken_at <= start,
                )
                .order_by(PlayerStatSnapshot.taken_at.desc())
                .limit(1)
            ).first()
            if before is not None:
                return _decode(before.data), None
            server_first = session.scalar(
                select(func.min(PlayerStatSnapshot.taken_at)).where(
                    PlayerStatSnapshot.server_id == server_id
                )
            )
            if server_first is not None and server_first <= start:
                return {}, None  # a new player
            first = session.scalars(
                select(PlayerStatSnapshot)
                .where(PlayerStatSnapshot.server_id == server_id, PlayerStatSnapshot.uuid == uuid)
                .order_by(PlayerStatSnapshot.taken_at)
                .limit(1)
            ).first()
            if first is not None:
                return _decode(first.data), first.taken_at
        return current, self.clock()  # no history yet: counts from now

    def daily_play(
        self, server_id: str, uuid: str, days: int = 30, zone: tzinfo | None = None
    ) -> list[tuple[date, int]]:
        """Play time (ticks, cumulated) at the last snapshot of each day."""
        since = self.clock() - timedelta(days=days)
        with self.database.session() as session:
            rows = session.execute(
                select(PlayerStatSnapshot.taken_at, PlayerStatSnapshot.data)
                .where(
                    PlayerStatSnapshot.server_id == server_id,
                    PlayerStatSnapshot.uuid == uuid,
                    PlayerStatSnapshot.taken_at >= since,
                )
                .order_by(PlayerStatSnapshot.taken_at)
            ).all()
        series: dict[date, int] = {}
        for taken_at, data in rows:
            custom = _decode(data).get(CUSTOM, {})
            ticks = custom.get("minecraft:play_time", custom.get("minecraft:play_one_minute", 0))
            series[taken_at.astimezone(zone).date()] = ticks
        return sorted(series.items())

    def history_start(self, server_id: str) -> datetime | None:
        with self.database.session() as session:
            return session.scalar(
                select(func.min(PlayerStatSnapshot.taken_at)).where(
                    PlayerStatSnapshot.server_id == server_id
                )
            )


__all__ = ["Period", "StatHistory", "period_start", "subtract"]
