"""The minigames a server can be made with (ADR 0053), and an evening (ADR 0054)."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.db.models import UpdateOutcome
from minecontrol.services.minigames_evening import EveningView
from minecontrol.services.minigames_tracker import GamePhase
from minecontrol.services.minigames_update import UpdateStep


class MinigameResponse(BaseModel):
    id: str = Field(examples=["tnt_run"])
    name: str = Field(examples=["TNT Run"])
    category: str = Field(description="The games follow each other by category", examples=["PvP"])
    description: str
    min_players: int
    max_players: int


class MinigamesResponse(BaseModel):
    minecraft_version: str = Field(description="The only version the games are made for")
    plugins: list[str] = Field(description="Installed with the server, from Modrinth")
    games: list[MinigameResponse]


class SendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    game: str = Field(max_length=32, examples=["spleef"])


PlayerName = Annotated[str, Field(pattern=r"^[A-Za-z0-9_]{3,16}$", examples=["Alex"])]


class TitlesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    founder: PlayerName | None
    admins: list[PlayerName] = Field(max_length=10)


class _FromService(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EveningGameResponse(BaseModel):
    id: str
    name: str
    category: str = Field(description="The games follow each other by category")
    min_players: int
    ready: bool = Field(description="False: the server's files must be updated first")
    phase: GamePhase
    players: list[str]
    watching: list[str]


class StandingResponse(_FromService):
    place: int
    name: str
    points: int
    wins: int
    played: int


class RoundResultResponse(_FromService):
    name: str
    place: int
    points: int


class RoundResponse(_FromService):
    id: int
    game: str
    ended_at: datetime
    results: list[RoundResultResponse]


class RaceRecordResponse(BaseModel):
    game: str
    map: str = Field(examples=["Ascension"])
    name: str | None = Field(description="Who holds it; null: nobody yet")
    seconds: float | None = Field(examples=[92.65])


class EveningResponse(BaseModel):
    games: list[EveningGameResponse]
    online: list[str] | None = Field(description="null: not known for now")
    standings: list[StandingResponse] = Field(description="Those of the evening")
    rounds: list[RoundResponse] = Field(description="The last ones, newest first")
    round_count: int
    all_time_standings: list[StandingResponse] = Field(
        description="Since the first round: a new evening never resets them"
    )
    all_time_round_count: int
    records: list[RaceRecordResponse] | None = Field(
        description="The best time of each race; null: the server's files must be updated first"
    )
    started_at: datetime | None = Field(description="null: since the first round")
    update_available: bool
    points_paused: bool
    founder: str | None = Field(description="The player shown as « Fondateur » in game")
    admins: list[str] = Field(description="The players shown as « Admin »")
    titles_ready: bool = Field(description="False: update the server's files to see them")
    known_players: list[str] = Field(description="Online, on a list, or in a round")

    @classmethod
    def build(cls, view: EveningView) -> "EveningResponse":
        return cls(
            games=[
                EveningGameResponse(
                    id=item.game.id,
                    name=item.game.name,
                    category=item.game.category,
                    min_players=item.game.min_players,
                    ready=item.ready,
                    phase=item.state.phase,
                    players=item.state.players,
                    watching=item.state.watching,
                )
                for item in view.games
            ],
            online=view.online,
            standings=[StandingResponse.model_validate(row) for row in view.standings],
            rounds=[RoundResponse.model_validate(row) for row in view.rounds],
            round_count=view.round_count,
            all_time_standings=[
                StandingResponse.model_validate(row) for row in view.all_time_standings
            ],
            all_time_round_count=view.all_time_round_count,
            records=None
            if view.records is None
            else [
                RaceRecordResponse(
                    game=race.game,
                    map=race.map,
                    name=held.name if held else None,
                    seconds=held.ticks / 20 if held else None,
                )
                for race, held in view.records
            ],
            started_at=view.started_at,
            update_available=view.update_available,
            points_paused=view.points_paused,
            founder=view.founder,
            admins=view.admins,
            titles_ready=view.titles_ready,
            known_players=view.known_players,
        )


class UpdateRequest(BaseModel):
    backup: bool = Field(default=False, description="Back up the server first; restorable")


class GoBackRequest(BaseModel):
    revision: int = Field(
        description="The previous_revision that was shown: it confirms the choice"
    )


class UpdateResponse(_FromService):
    id: str
    started_at: datetime
    ended_at: datetime
    from_revision: int
    to_revision: int
    outcome: UpdateOutcome
    files: int = Field(description="Read back one by one; 0: it did not come to that")
    error_code: str | None


class UpdatesResponse(BaseModel):
    installed_revision: int
    available_revision: int = Field(description="That of this MineControl")
    previous_revision: int | None = Field(description="null: there is no way back")
    step: UpdateStep | None = Field(description="Of the update in progress")
    history: list[UpdateResponse] = Field(description="Newest first")


class FilesCheckResponse(_FromService):
    checked: int
    damaged: list[str]
    missing: list[str]
    added: list[str] = Field(description="Files that this version does not have")
