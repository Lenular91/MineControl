"""Playing with friends: a server's port opened on the box (ADR 0032)."""

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.services.friends import FriendsState, FriendsStatus


class FriendsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    open: bool = Field(strict=True)
    allow_public: bool = Field(default=False, strict=True)


class FriendsResponse(BaseModel):
    open_to_friends: bool = Field(description="The option: opened while the server runs")
    whitelist_enabled: bool
    whitelist_empty: bool | None = Field(description="Null when disabled or unreadable")
    allow_public: bool
    state: FriendsState
    address: str | None = Field(
        description="What friends type in Minecraft (port added when not 25565)",
        examples=["86.1.2.3", "86.1.2.3:25566"],
    )
    external_port: int | None
    error_code: str | None = Field(
        description=(
            "upnp_not_found, upnp_no_public_address, upnp_port_unavailable, "
            "upnp_port_refused, upnp_failed"
        )
    )
    error_message: str | None

    @classmethod
    def build(
        cls,
        open_to_friends: bool,
        status: FriendsStatus,
        whitelist_enabled: bool,
        whitelist_empty: bool | None,
        allow_public: bool,
    ) -> "FriendsResponse":
        return cls(
            open_to_friends=open_to_friends,
            whitelist_enabled=whitelist_enabled,
            whitelist_empty=whitelist_empty,
            allow_public=allow_public,
            state=status.state,
            address=status.address,
            external_port=status.external_port,
            error_code=status.error_code,
            error_message=status.error_message,
        )
