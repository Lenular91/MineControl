"""The minigames a server can be made with (ADR 0053)."""

from pydantic import BaseModel, Field


class MinigameResponse(BaseModel):
    id: str = Field(examples=["tnt_run"])
    name: str = Field(examples=["TNT Run"])
    description: str
    min_players: int
    max_players: int


class MinigamesResponse(BaseModel):
    minecraft_version: str = Field(description="The only version the games are made for")
    plugins: list[str] = Field(description="Installed with the server, from Modrinth")
    games: list[MinigameResponse]
