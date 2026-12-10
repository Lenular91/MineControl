"""Sharing a modded server's mods with its players (ADR 0037)."""

from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.db.models import ServerSoftware
from minecontrol.services.mod_share import (
    ShareFormat,
    ShareItem,
    ShareJob,
    SharePhase,
    ShareSource,
    ShareView,
)
from minecontrol.services.plugin_catalog import PlayersSide


class ShareItemResponse(BaseModel):
    file_name: str
    name: str
    size: int
    source: ShareSource = Field(description="modrinth: a link; by_hand: joined; pack: a link")
    side: PlayersSide
    included: bool = Field(description="Checked by default")
    locked: bool = Field(description="Every player needs it: cannot be unchecked")

    @classmethod
    def build(cls, item: ShareItem) -> "ShareItemResponse":
        return cls(
            file_name=item.file_name,
            name=item.name,
            size=item.size,
            source=item.source,
            side=item.side,
            included=item.included,
            locked=item.locked,
        )


class ShareViewResponse(BaseModel):
    minecraft: str
    software: ServerSoftware
    loader_version: str
    modrinth_reachable: bool = Field(description="false: nothing was left out automatically")
    items: list[ShareItemResponse]
    overrides_bytes: int = Field(description="The modpack's own files, joined to both files")

    @classmethod
    def build(cls, view: ShareView) -> "ShareViewResponse":
        return cls(
            minecraft=view.minecraft,
            software=view.software,
            loader_version=view.loader_version,
            modrinth_reachable=view.modrinth_reachable,
            items=[ShareItemResponse.build(item) for item in view.items],
            overrides_bytes=view.overrides_bytes,
        )


class ShareRequest(BaseModel):
    format: ShareFormat
    excluded: list[str] = Field(
        default_factory=list,
        max_length=500,
        description="File names of included mods to leave out (never a locked one)",
    )


class ShareJobResponse(BaseModel):
    server_id: str
    format: ShareFormat
    phase: SharePhase
    done_bytes: int
    total_bytes: int
    file_name: str | None = Field(description="The file offered to download, once done")
    error_code: str | None
    error_message: str | None
    started_at: datetime

    @classmethod
    def build(cls, job: ShareJob) -> "ShareJobResponse":
        return cls(
            server_id=job.server_id,
            format=job.format,
            phase=job.phase,
            done_bytes=job.done_bytes,
            total_bytes=job.total_bytes,
            file_name=job.file_name,
            error_code=job.error_code,
            error_message=job.error_message,
            started_at=job.started_at,
        )
