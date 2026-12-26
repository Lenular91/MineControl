"""The scores of a Fallen Kingdom game, running or finished (ADR 0068)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.services import fk_scores
from minecontrol.services.fk_reports import KeptReport
from minecontrol.services.fk_scores import Scores


class _FromService(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class FkPlayerScoreView(_FromService):
    name: str
    kills: int
    deaths: int


class FkTeamScoreView(_FromService):
    name: str
    color: str | None = Field(description="« #rrggbb », as in game")
    captured: bool | None = Field(
        description="Its chest room was captured, at the plugin's last save; null without any"
    )
    players: list[FkPlayerScoreView]


class FkScoresView(BaseModel):
    saved_at: datetime | None = Field(
        description="The plugin's save, completed with the later deaths; null when it has "
        "not saved this game: every death heard since the launch"
    )
    day: int | None
    standing: str | None = Field(description="The only team not captured, once the others are")
    teams: list[FkTeamScoreView]

    @classmethod
    def build(cls, scores: Scores) -> "FkScoresView":
        return cls(
            saved_at=scores.saved_at if scores.saved else None,
            day=scores.day,
            standing=fk_scores.standing(scores.teams),
            teams=[FkTeamScoreView.model_validate(team) for team in scores.teams],
        )


class FkReportView(_FromService):
    id: int
    ended_at: datetime
    day: int | None
    winner: str | None = Field(description="Named by the game master")
    standing: str | None = Field(description="The winner the captures prove, if they do")
    teams: list[FkTeamScoreView]


class FkReportsView(BaseModel):
    current: FkScoresView | None = Field(
        description="The running game; null before its first death and the plugin's first save"
    )
    reports: list[FkReportView] = Field(description="The last finished games, newest first")

    @classmethod
    def build(cls, current: Scores | None, reports: list[KeptReport]) -> "FkReportsView":
        return cls(
            current=FkScoresView.build(current) if current else None,
            reports=[FkReportView.model_validate(report) for report in reports],
        )


class FkWinnerUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    winner: str | None = Field(max_length=32, description="One of the report's teams, or none")
