from pydantic import BaseModel, Field

from minecontrol.db.models import PregenState


class PregenRequest(BaseModel):
    radius_blocks: int = Field(description="Blocks around the spawn: 1000, 2000, 3000 or 5000")


class PregenResponse(BaseModel):
    """Pre-generation of a server's world by Chunky (ADR 0039)."""

    available: bool = Field(description="false on plain Vanilla: Chunky needs a loader or Paper")
    installed: bool = Field(description="Chunky is on the server")
    radius_blocks: int | None = Field(description="null: not enabled")
    chunks: int = Field(description="Chunks Chunky reported as processed")
    percent: float
    state: PregenState | None
    estimated_bytes: int | None = Field(description="Disk space of the target area, roughly")
    radii: list[int]
