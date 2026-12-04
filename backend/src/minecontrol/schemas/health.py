from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str = Field(description="MineControl backend version")
    uptime_seconds: float = Field(ge=0, description="Time since the backend started")
