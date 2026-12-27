"""A server's Discord channel (ADR 0075). The link is only ever received."""

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from minecontrol.services.discord_posts import DiscordView


class DiscordConnectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: SecretStr = Field(max_length=300, description="The webhook's link; never sent back")


class DiscordOptionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: bool = Field(strict=True)
    results: bool = Field(strict=True)


class DiscordResponse(BaseModel):
    connected: bool
    name: str | None = Field(description="The webhook's name on Discord")
    state: bool = Field(description="One message shows whether the server is open")
    results: bool = Field(description="The evening's ranking, once everyone has left")
    waiting_rounds: int = Field(description="Rounds played and not published yet")
    problem: str | None = Field(
        description="discord_webhook_gone, discord_refused or discord_unreachable"
    )

    @classmethod
    def build(cls, view: DiscordView) -> "DiscordResponse":
        return cls(
            connected=view.connected,
            name=view.name,
            state=view.state,
            results=view.results,
            waiting_rounds=view.waiting_rounds,
            problem=view.problem,
        )
