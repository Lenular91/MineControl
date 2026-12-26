"""The scores of finished Fallen Kingdom games, kept by MineControl (ADR 0068).

The plugin erases a game's counters when it stops, so they are read just before.
It names no winner either: the game master does, here.
"""

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.db.models import FkReport
from minecontrol.services import fk_scores
from minecontrol.services.errors import NotFoundError, RuleViolationError
from minecontrol.services.fk_scores import PlayerScore, Scores, TeamScore

SHOWN = 30


@dataclass(frozen=True)
class KeptReport:
    id: int
    ended_at: datetime
    saved_at: datetime
    day: int | None
    winner: str | None
    teams: tuple[TeamScore, ...]

    @property
    def standing(self) -> str | None:
        return fk_scores.standing(self.teams)


def _team(data: dict[str, Any]) -> TeamScore:
    return TeamScore(
        data["name"],
        data["color"],
        data["captured"],
        tuple(PlayerScore(**player) for player in data["players"]),
    )


def read(report: FkReport) -> KeptReport:
    return KeptReport(
        report.id,
        report.ended_at,
        report.saved_at,
        report.day,
        report.winner,
        tuple(_team(team) for team in report.teams),
    )


def keep(
    session: Session, server_id: str, scores: Scores, ended_at: datetime, day: int | None
) -> None:
    """Once per save of the plugin, or per launch it has not saved: a new game only
    has scores with a newer one."""
    same = select(FkReport.id).where(
        FkReport.server_id == server_id, FkReport.saved_at == scores.saved_at
    )
    if session.scalar(same) is not None:
        return
    session.add(
        FkReport(
            server_id=server_id,
            ended_at=ended_at,
            saved_at=scores.saved_at,
            day=day,
            teams=[asdict(team) for team in scores.teams],
        )
    )
    session.commit()


def listed(session: Session, server_id: str) -> list[KeptReport]:
    """The last ones, newest first."""
    rows = session.scalars(
        select(FkReport)
        .where(FkReport.server_id == server_id)
        .order_by(FkReport.ended_at.desc(), FkReport.id.desc())
        .limit(SHOWN)
    )
    return [read(row) for row in rows]


def find(session: Session, server_id: str, report_id: int) -> FkReport:
    report = session.get(FkReport, report_id)
    if report is None or report.server_id != server_id:
        raise NotFoundError("fk_report_missing", "This report does not exist.")
    return report


def choose_winner(session: Session, server_id: str, report_id: int, winner: str | None) -> None:
    report = find(session, server_id, report_id)
    if winner is not None and winner not in {team.name for team in read(report).teams}:
        raise RuleViolationError("fk_report_team", "This team did not play that game.")
    report.winner = winner
    session.commit()
