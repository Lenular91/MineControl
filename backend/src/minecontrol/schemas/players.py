from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.schemas.metrics import PlayersResponse
from minecontrol.services.player_lists import Ban, ListedPlayer, Operator


class ListedPlayerResponse(BaseModel):
    name: str
    uuid: str | None = Field(description="null in the text files of versions before 1.7.6")

    @classmethod
    def build(cls, player: ListedPlayer) -> "ListedPlayerResponse":
        return cls(name=player.name, uuid=player.uuid)


class OperatorResponse(BaseModel):
    name: str
    uuid: str | None
    level: int | None = Field(description="Permission level, 1 to 4; null if unknown")

    @classmethod
    def build(cls, operator: Operator) -> "OperatorResponse":
        return cls(name=operator.name, uuid=operator.uuid, level=operator.level)


class BanResponse(BaseModel):
    target: str = Field(description="Player name, or IP address")
    uuid: str | None
    reason: str | None
    source: str | None = Field(description="Who banned: a player, or Server/Console")
    created: datetime | None
    expires: datetime | None = Field(description="null: forever")

    @classmethod
    def build(cls, ban: Ban) -> "BanResponse":
        return cls(
            target=ban.target,
            uuid=ban.uuid,
            reason=ban.reason,
            source=ban.source,
            created=ban.created,
            expires=ban.expires,
        )


class ServerPlayersResponse(BaseModel):
    """A server's players: who is online, and the lists kept by Minecraft (ADR 0017)."""

    server_id: str
    running: bool = Field(description="Changes are only possible while the server runs")
    online: PlayersResponse | None = Field(description="null: stopped, or unknown")
    whitelist_enabled: bool
    whitelist: list[ListedPlayerResponse]
    operators: list[OperatorResponse]
    banned_players: list[BanResponse]
    banned_ips: list[BanResponse]
    unreadable: list[str] = Field(description="List files that exist but could not be read")
