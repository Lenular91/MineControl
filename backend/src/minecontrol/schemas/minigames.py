"""The minigames a server can be made with (ADR 0053), and an evening (ADR 0054)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.services.minigames_evening import EveningView
from minecontrol.services.minigames_tracker import GamePhase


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


class EveningResponse(BaseModel):
    games: list[EveningGameResponse]
    online: list[str] | None = Field(description="null: not known for now")
    standings: list[StandingResponse]
    rounds: list[RoundResponse] = Field(description="The last ones, newest first")
    round_count: int
    started_at: datetime | None = Field(description="null: since the first round")
    update_available: bool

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
            started_at=view.started_at,
            update_available=view.update_available,
        )
