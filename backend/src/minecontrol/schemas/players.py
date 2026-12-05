from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.schemas.metrics import PlayersResponse
from minecontrol.services.player_actions import MAX_REASON_LENGTH, PlayerAction
from minecontrol.services.player_lists import Ban, ListedPlayer, Operator, PlayerLists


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

    @classmethod
    def build(
        cls, server_id: str, running: bool, online: PlayersResponse | None, lists: PlayerLists
    ) -> "ServerPlayersResponse":
        return cls(
            server_id=server_id,
            running=running,
            online=online,
            whitelist_enabled=lists.whitelist_enabled,
            whitelist=[ListedPlayerResponse.build(player) for player in lists.whitelist],
            operators=[OperatorResponse.build(operator) for operator in lists.operators],
            banned_players=[BanResponse.build(ban) for ban in lists.banned_players],
            banned_ips=[BanResponse.build(ban) for ban in lists.banned_ips],
            unreadable=lists.unreadable,
        )


class PlayerActionRequest(BaseModel):
    action: PlayerAction
    target: str | None = Field(
        default=None,
        max_length=64,
        description="Player name, or IPv4 address for ban_ip and pardon_ip; "
        "none for whitelist_on and whitelist_off",
    )
    reason: str | None = Field(
        default=None,
        max_length=MAX_REASON_LENGTH * 2,
        description=f"ban, ban_ip and kick only; one line, {MAX_REASON_LENGTH} characters",
    )


class PlayerActionResult(BaseModel):
    command: str = Field(description="The console command sent")
    applied: bool = Field(
        description="Seen in Minecraft's files; false: sent, but not seen (yet). "
        "Always false for kick, which leaves no file."
    )
    players: ServerPlayersResponse
