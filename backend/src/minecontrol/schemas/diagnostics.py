from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.db.models import StopReason
from minecontrol.services.diagnostics import (
    Diagnosis,
    Finding,
    FindingCode,
    LastRun,
    LogSource,
    Severity,
)


class FindingResponse(BaseModel):
    code: FindingCode
    severity: Severity = Field(description="critical: stops the server; warning: it runs badly")
    count: int = Field(description="Matching lines")
    evidence: str = Field(description="The first matching line, as written by the server")
    subjects: list[str] = Field(
        description="What is concerned: plugins, kind of memory, worst delay in ms…"
    )

    @classmethod
    def build(cls, finding: Finding) -> "FindingResponse":
        return cls(
            code=finding.code,
            severity=finding.severity,
            count=finding.count,
            evidence=finding.evidence,
            subjects=finding.subjects,
        )


class LastRunResponse(BaseModel):
    started_at: datetime
    stopped_at: datetime | None = Field(description="None: still running")
    exit_code: int | None
    stop_reason: StopReason | None

    @classmethod
    def build(cls, run: LastRun) -> "LastRunResponse":
        return cls(
            started_at=run.started_at,
            stopped_at=run.stopped_at,
            exit_code=run.exit_code,
            stop_reason=run.stop_reason,
        )


class DiagnosticsResponse(BaseModel):
    server_id: str
    run: LastRunResponse | None = Field(description="The last run; None: never started")
    source: LogSource = Field(description="Where the output was read")
    findings: list[FindingResponse] = Field(description="Probable causes, most specific first")
    crash_report: str | None = Field(description="Path of the crash report in the server folder")
    crash_description: str | None

    @classmethod
    def build(cls, server_id: str, diagnosis: Diagnosis) -> "DiagnosticsResponse":
        return cls(
            server_id=server_id,
            run=None if diagnosis.run is None else LastRunResponse.build(diagnosis.run),
            source=diagnosis.source,
            findings=[FindingResponse.build(finding) for finding in diagnosis.findings],
            crash_report=diagnosis.crash_report,
            crash_description=diagnosis.crash_description,
        )
