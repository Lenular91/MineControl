"""Remote access contracts (ADR 0031)."""

from pydantic import BaseModel, Field

from minecontrol.services.remote_auth import MAX_PASSWORD_LENGTH
from minecontrol.services.tailscale import TailscaleState


class RemoteSessionResponse(BaseModel):
    remote: bool = Field(description="The request came through remote access")
    authenticated: bool = Field(description="Always true on this PC itself")


class LoginRequest(BaseModel):
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
    remember: bool = Field(default=False, description="Stay signed in for 30 days")


class PasswordRequest(BaseModel):
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class TailscaleStatusModel(BaseModel):
    state: TailscaleState
    dns_name: str | None = Field(examples=["pc.tail1234.ts.net"])
    serving: bool = Field(description="Tailscale forwards HTTPS to this MineControl")


class RemoteStatusResponse(BaseModel):
    password_set: bool
    enabled: bool
    url: str | None = Field(
        description="Address to open on the other device", examples=["https://pc.tail1234.ts.net/"]
    )
    tailscale: TailscaleStatusModel


class RemoteEnableResponse(BaseModel):
    status: RemoteStatusResponse
    consent_url: str | None = Field(
        description="HTTPS is not yet allowed on the tailnet: open this link, then retry"
    )
