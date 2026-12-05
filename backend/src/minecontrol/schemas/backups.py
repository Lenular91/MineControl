from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from minecontrol.db.models import (
    MAX_BACKUP_LABEL_LENGTH,
    MAX_BACKUPS_KEPT,
    Backup,
    BackupKind,
    BackupSchedule,
)
from minecontrol.services.backup_schedule import DEFAULT_KEEP
from minecontrol.services.backups import BackupJob, BackupOperation, BackupPhase


class BackupResponse(BaseModel):
    id: str
    server_id: str
    created_at: datetime
    kind: BackupKind
    label: str | None
    minecraft_version: str
    size_bytes: int
    file_count: int
    sha256: str = Field(description="Of the .zip file, to check a copy")
    running: bool = Field(description="Taken while the server ran")

    @classmethod
    def build(cls, backup: Backup) -> "BackupResponse":
        return cls(
            id=backup.id,
            server_id=backup.server_id,
            created_at=backup.created_at,
            kind=backup.kind,
            label=backup.label,
            minecraft_version=backup.minecraft_version,
            size_bytes=backup.size_bytes,
            file_count=backup.file_count,
            sha256=backup.sha256,
            running=backup.running,
        )


class BackupJobResponse(BaseModel):
    server_id: str
    operation: BackupOperation
    kind: BackupKind = Field(description="Of the backup made (pre_restore for a restore)")
    phase: BackupPhase
    done_bytes: int
    total_bytes: int
    backup_id: str | None = Field(
        description="The backup made, once done; for a restore, the backup restored"
    )
    safety_backup_id: str | None = Field(
        description="Restore: the backup of the folder as it was before"
    )
    error_code: str | None
    error_message: str | None
    started_at: datetime

    @classmethod
    def build(cls, job: BackupJob) -> "BackupJobResponse":
        return cls(
            server_id=job.server_id,
            operation=job.operation,
            kind=job.kind,
            phase=job.phase,
            done_bytes=job.done_bytes,
            total_bytes=job.total_bytes,
            backup_id=job.backup_id,
            safety_backup_id=job.safety_backup_id,
            error_code=job.error_code,
            error_message=job.error_message,
            started_at=job.started_at,
        )


class BackupScheduleResponse(BaseModel):
    interval_hours: int | None = Field(description="1, 6, 12 or 24; null: no automatic backups")
    keep: int = Field(description="Automatic backups kept, the newest")

    @classmethod
    def build(cls, schedule: BackupSchedule | None) -> "BackupScheduleResponse":
        if schedule is None:
            return cls(interval_hours=None, keep=DEFAULT_KEEP)
        return cls(interval_hours=schedule.interval_hours, keep=schedule.keep)


class BackupScheduleRequest(BaseModel):
    interval_hours: int | None
    keep: int = Field(default=DEFAULT_KEEP, ge=1, le=MAX_BACKUPS_KEPT)


class BackupListResponse(BaseModel):
    items: list[BackupResponse] = Field(description="Newest first")
    total_bytes: int
    job: BackupJobResponse | None = Field(description="The last backup started since launch")
    schedule: BackupScheduleResponse


class BackupCreateRequest(BaseModel):
    label: str | None = Field(default=None, max_length=MAX_BACKUP_LABEL_LENGTH)

    @field_validator("label")
    @classmethod
    def _one_line(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if any(ord(char) < 32 or ord(char) == 127 for char in text):
            raise ValueError("A label fits on one line.")
        return text or None
