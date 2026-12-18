from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from minecontrol.services.server_export import ExportJob, ExportPhase
from minecontrol.services.server_import import ImportJob, ImportPhase


class ExportJobResponse(BaseModel):
    server_id: str
    phase: ExportPhase
    world_only: bool
    done_bytes: int
    total_bytes: int
    file_name: str | None = Field(description="The file offered to download, once done")
    error_code: str | None
    error_message: str | None
    started_at: datetime

    @classmethod
    def build(cls, job: ExportJob) -> "ExportJobResponse":
        return cls(
            server_id=job.server_id,
            phase=job.phase,
            world_only=job.world_only,
            done_bytes=job.done_bytes,
            total_bytes=job.total_bytes,
            file_name=job.file_name,
            error_code=job.error_code,
            error_message=job.error_message,
            started_at=job.started_at,
        )


class AdjustmentResponse(BaseModel):
    field: Literal["name", "port", "memory"]
    before: str
    after: str


class ImportJobResponse(BaseModel):
    job_id: str
    phase: ImportPhase
    server_id: str | None = Field(description="The new server, once created; null if it failed")
    adjustments: list[AdjustmentResponse] = Field(
        description="What was changed because this PC differs: a name or port taken, less memory"
    )
    done_bytes: int
    total_bytes: int
    error_code: str | None
    error_message: str | None
    started_at: datetime

    @classmethod
    def build(cls, job: ImportJob) -> "ImportJobResponse":
        return cls(
            job_id=job.job_id,
            phase=job.phase,
            server_id=job.server_id,
            adjustments=[
                AdjustmentResponse(field=item.field, before=item.before, after=item.after)
                for item in job.adjustments
            ],
            done_bytes=job.done_bytes,
            total_bytes=job.total_bytes,
            error_code=job.error_code,
            error_message=job.error_message,
            started_at=job.started_at,
        )
