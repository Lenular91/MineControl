from typing import Literal

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    status: Literal["ok", "error"]
    revision: str | None = Field(description="Schema revision (Alembic)")


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"] = Field(description="degraded: a component is failing")
    version: str = Field(description="MineControl backend version")
    uptime_seconds: float = Field(ge=0, description="Time since the backend started")
    database: DatabaseHealth
    source_profile: bool = Field(description="Launched with the source profile safeguards")
    recovery_folders: int | None = Field(
        ge=0, description="Folders awaiting review, null if unreadable"
    )
