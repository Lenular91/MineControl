"""What went wrong with a server's last run, from its own output (ADR 0021).

- Sources: the output of the last run kept in memory, else the end of
  ``logs/latest.log``; plus the newest file of ``crash-reports/`` written
  since that run started. Paths go through ``locate``: no link is followed and
  nothing outside the server folder is read; sizes are bounded.
- Rules are written by hand: a regular expression per known cause (memory,
  port, Java, world, plugins, frozen or overloaded server). A finding keeps the
  first line that matched, so the user sees why; it is a probable cause, never
  a certainty.
- Nothing is sent anywhere: the logs may hold player names and IP addresses.
- Reading never changes anything; the analysis is made on demand.
"""

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import ServerRun, StopReason
from minecontrol.services.console import LOG_FILE, ConsoleHub, clean, log_tail
from minecontrol.services.errors import ServiceError
from minecontrol.services.file_browser import is_link, locate

logger = logging.getLogger(__name__)

CRASH_REPORTS_DIR = "crash-reports"
MAX_CRASH_REPORT_BYTES = 256 * 1024
MAX_CRASH_REPORTS_SCANNED = 200
MAX_EVIDENCE_CHARS = 500
MAX_SUBJECTS = 10
_CLOCK_SLACK_SECONDS = 5  # a crash report written just before the run was recorded


class Severity(StrEnum):
    CRITICAL = "critical"  # stops the server, or keeps it from starting
    WARNING = "warning"  # the server runs, badly


class FindingCode(StrEnum):
    OUT_OF_MEMORY = "out_of_memory"
    PORT_IN_USE = "port_in_use"
    JAVA_TOO_OLD = "java_too_old"
    EULA_NOT_ACCEPTED = "eula_not_accepted"
    WORLD_LOCKED = "world_locked"
    WORLD_UNREADABLE = "world_unreadable"
    PLUGIN_DEPENDENCY_MISSING = "plugin_dependency_missing"
    PLUGIN_FAILED = "plugin_failed"
    SERVER_FROZEN = "server_frozen"
    SERVER_CRASHED = "server_crashed"
    CHUNK_ERRORS = "chunk_errors"
    OVERLOADED = "overloaded"


class LogSource(StrEnum):
    MEMORY = "memory"  # output of the last run since MineControl started
    LOG_FILE = "log_file"  # logs/latest.log
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Rule:
    code: FindingCode
    severity: Severity
    pattern: re.Pattern[str]  # a named group "subject" names what is concerned


def _rule(code: FindingCode, severity: Severity, pattern: str) -> Rule:
    return Rule(code, severity, re.compile(pattern))


# Most specific first: the list order is the order findings are shown in.
RULES: tuple[Rule, ...] = (
    _rule(
        FindingCode.OUT_OF_MEMORY,
        Severity.CRITICAL,
        r"java\.lang\.OutOfMemoryError(?::\s*(?P<subject>[^\r\n]{1,100}))?",
    ),
    _rule(
        FindingCode.PORT_IN_USE,
        Severity.CRITICAL,
        r"FAILED TO BIND TO PORT|Address already in use|java\.net\.BindException",
    ),
    _rule(
        FindingCode.JAVA_TOO_OLD,
        Severity.CRITICAL,
        r"UnsupportedClassVersionError|compiled by a more recent version of the Java Runtime",
    ),
    _rule(FindingCode.EULA_NOT_ACCEPTED, Severity.CRITICAL, r"You need to agree to the EULA"),
    _rule(
        FindingCode.WORLD_LOCKED,
        Severity.CRITICAL,
        r"session\.lock: already locked|DirectoryLock\$LockException|Failed to check session lock",
    ),
    _rule(
        FindingCode.WORLD_UNREADABLE,
        Severity.CRITICAL,
        r"(?:Failed to|Couldn't|Could not) (?:load|read) (?:level\.dat|level data|the world)"
        r"|Exception reading [^\r\n]*level\.dat",
    ),
    _rule(
        FindingCode.PLUGIN_DEPENDENCY_MISSING,
        Severity.CRITICAL,
        r"Unknown/missing dependency plugins: \[(?P<subject>[^\]]{1,200})\]",
    ),
    _rule(
        FindingCode.PLUGIN_FAILED,
        Severity.CRITICAL,
        r"Could not load (?:plugin )?'(?:plugins[/\\])?(?P<subject>[^'/\\]{1,200})'"
        r"|Error occurred while enabling (?P<enabling>\S{1,100})",
    ),
    _rule(
        FindingCode.SERVER_FROZEN,
        Severity.CRITICAL,
        r"A single server tick took (?P<subject>[\d.,]{1,12}) seconds"
        r"|The server has stopped responding!",
    ),
    _rule(
        FindingCode.SERVER_CRASHED,
        Severity.CRITICAL,
        r"Exception in server tick loop|Encountered an unexpected exception"
        r"|This crash report has been saved to",
    ),
    _rule(
        FindingCode.CHUNK_ERRORS,
        Severity.WARNING,
        r"Couldn't load chunk|Failed to read chunk"
        r"|Chunk file at \[[^\]]*\] is in the wrong location",
    ),
    _rule(
        FindingCode.OVERLOADED,
        Severity.WARNING,
        r"Can't keep up! Is the server overloaded\? Running (?P<subject>\d{1,9})ms",
    ),
)


@dataclass(frozen=True, slots=True)
class Finding:
    code: FindingCode
    severity: Severity
    count: int  # matching lines
    evidence: str  # the first one, as written
    subjects: list[str] = field(default_factory=list)  # plugins, memory kind, worst delay…


@dataclass(frozen=True, slots=True)
class LastRun:
    started_at: datetime
    stopped_at: datetime | None
    exit_code: int | None
    stop_reason: StopReason | None


@dataclass(frozen=True, slots=True)
class Diagnosis:
    run: LastRun | None
    source: LogSource
    findings: list[Finding]
    crash_report: str | None  # path in the server folder, e.g. crash-reports/crash-….txt
    crash_description: str | None


def _subject(match: re.Match[str]) -> str | None:
    groups = match.groupdict()
    value = groups.get("subject") or groups.get("enabling")
    return value.strip() if value else None


def analyse(lines: Iterable[str]) -> list[Finding]:
    """Findings for these lines, in the order of ``RULES``."""
    seen: dict[FindingCode, tuple[int, str, list[str]]] = {}
    worst_delay = 0
    for line in lines:
        for rule in RULES:
            match = rule.pattern.search(line)
            if match is None:
                continue
            count, evidence, subjects = seen.get(rule.code, (0, line, []))
            subject = _subject(match)
            if rule.code is FindingCode.OVERLOADED and subject is not None:
                worst_delay = max(worst_delay, int(subject))
            elif rule.code is FindingCode.PLUGIN_DEPENDENCY_MISSING and subject is not None:
                for name in subject.split(","):
                    if name.strip() and name.strip() not in subjects:
                        subjects.append(name.strip())
            elif subject is not None and subject not in subjects:
                subjects.append(subject)
            seen[rule.code] = (count + 1, evidence, subjects[:MAX_SUBJECTS])
    findings: list[Finding] = []
    for rule in RULES:
        if rule.code not in seen:
            continue
        count, evidence, subjects = seen[rule.code]
        if rule.code is FindingCode.OVERLOADED:
            subjects = [str(worst_delay)]
        findings.append(
            Finding(rule.code, rule.severity, count, evidence[:MAX_EVIDENCE_CHARS], subjects)
        )
    return findings


def _read_tail(path: Path) -> list[str]:
    return log_tail(path, max_bytes=MAX_CRASH_REPORT_BYTES)


def newest_crash_report(server_dir: Path, since: datetime | None) -> Path | None:
    """The newest ``crash-reports/*.txt`` written since ``since``; links are ignored."""
    try:
        directory = locate(server_dir, CRASH_REPORTS_DIR)
    except ServiceError:
        return None
    if not directory.is_dir():
        return None
    newest: tuple[float, Path] | None = None
    try:
        candidates = sorted(directory.iterdir())[-MAX_CRASH_REPORTS_SCANNED:]
    except OSError:
        return None
    floor = since.timestamp() - _CLOCK_SLACK_SECONDS if since is not None else None
    for path in candidates:
        if path.suffix.casefold() != ".txt" or is_link(path) or not path.is_file():
            continue
        try:
            modified = path.stat().st_mtime
        except OSError:
            continue
        if floor is not None and modified < floor:
            continue
        if newest is None or modified > newest[0]:
            newest = (modified, path)
    return newest[1] if newest else None


def _description(lines: list[str]) -> str | None:
    for line in lines[:50]:
        if line.startswith("Description:"):
            text = line.removeprefix("Description:").strip()
            return clean(text)[:MAX_EVIDENCE_CHARS] or None
    return None


class Diagnostics:
    def __init__(self, session: Session, layout: DataLayout, console: ConsoleHub) -> None:
        self.session = session
        self.layout = layout
        self.console = console

    def last_run(self, server_id: str) -> LastRun | None:
        statement = (
            select(ServerRun)
            .where(ServerRun.server_id == server_id)
            .order_by(ServerRun.started_at.desc(), ServerRun.id.desc())
            .limit(1)
        )
        run = self.session.scalars(statement).first()
        if run is None:
            return None
        return LastRun(run.started_at, run.stopped_at, run.exit_code, run.stop_reason)

    def diagnose(self, server_id: str) -> Diagnosis:
        """The caller checked that the server exists."""
        server_dir = self.layout.server_dir(server_id)
        run = self.last_run(server_id)
        lines = self.console.lines(server_id)
        source = LogSource.MEMORY
        if not lines:
            lines = self._log_lines(server_dir)
            source = LogSource.LOG_FILE if lines else LogSource.NONE

        # Only a report written since the last run started belongs to it.
        report = newest_crash_report(server_dir, run.started_at) if run is not None else None
        report_lines = _read_tail(report) if report is not None else []
        findings = analyse([*lines, *report_lines])
        return Diagnosis(
            run=run,
            source=source,
            findings=findings,
            crash_report=f"{CRASH_REPORTS_DIR}/{report.name}" if report is not None else None,
            crash_description=_description(_head(report)) if report is not None else None,
        )

    @staticmethod
    def _log_lines(server_dir: Path) -> list[str]:
        try:
            path = locate(server_dir, "/".join(LOG_FILE))
        except ServiceError:
            return []
        return log_tail(path) if path.is_file() else []


def _head(path: Path) -> list[str]:
    """The first lines of a crash report: its description is at the top."""
    try:
        with path.open("rb") as file:
            data = file.read(8192)
    except OSError:
        return []
    return [clean(line) for line in data.decode("utf-8", errors="replace").splitlines()]
