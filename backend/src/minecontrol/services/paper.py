"""Paper availability from PaperMC's download service (Fill v3).

Paper does not cover every Minecraft version (ADR 0009): a version is
available only if Paper lists it. Only stable builds are offered for
installation; alpha and beta builds are reported, never chosen. Builds carry
a SHA-256 checksum, verified at installation (phase 7).
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.remote import RemoteJson

API_URL = "https://fill.papermc.io/v3/projects/paper"
PROJECT_KEY = "paper-project"
SERVER_DOWNLOAD = "server:default"
MAX_AGE = timedelta(hours=1)  # new builds are published several times a day
_VERSION_ID = re.compile(r"[0-9][0-9a-z.-]{0,63}")  # also a safe cache key and URL segment


class PaperSupport(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"


# ------------------------------------------------------------------ raw documents


class _Project(BaseModel):
    versions: dict[str, list[str]]


class _Support(BaseModel):
    status: str


class _JavaRange(BaseModel):
    minimum: int = Field(ge=1)


class _Java(BaseModel):
    version: _JavaRange


class _VersionInfo(BaseModel):
    id: str
    support: _Support
    java: _Java


class _VersionDocument(BaseModel):
    version: _VersionInfo


class _Checksums(BaseModel):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class _Download(BaseModel):
    name: str
    checksums: _Checksums
    size: int = Field(gt=0)
    url: str


class _Build(BaseModel):
    id: int = Field(gt=0)
    time: datetime
    channel: str
    downloads: dict[str, _Download]


# ------------------------------------------------------------------ results


@dataclass(frozen=True, slots=True)
class PaperBuild:
    number: int
    published_at: datetime
    file_name: str
    url: str
    sha256: str
    size: int


@dataclass(frozen=True, slots=True)
class PaperVersion:
    version_id: str
    support: PaperSupport
    java_minimum: int
    stable_build: PaperBuild | None  # latest stable build; None: only experimental ones
    experimental_builds: int  # alpha and beta builds, never installed


@dataclass(frozen=True, slots=True)
class PaperVersions:
    ids: frozenset[str]
    fetched_at: datetime
    stale: bool


def _parse[M: BaseModel](model: type[M], data: Any) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError("source_invalid", "Paper sent an unexpected response.") from exc


class PaperCatalog:
    def __init__(self, remote: RemoteJson) -> None:
        self.remote = remote

    def versions(self, *, refresh: bool = False) -> PaperVersions:
        cached = self.remote.get(PROJECT_KEY, API_URL, max_age=MAX_AGE, force=refresh)
        project = _parse(_Project, cached.data)
        ids = frozenset(
            version_id
            for group in project.versions.values()
            for version_id in group
            if _VERSION_ID.fullmatch(version_id)
        )
        return PaperVersions(ids=ids, fetched_at=cached.fetched_at, stale=cached.stale)

    def version(self, version_id: str) -> PaperVersion:
        if version_id not in self.versions().ids:
            raise NotFoundError(
                "paper_version_not_found", "Paper is not available for this Minecraft version."
            )
        url = f"{API_URL}/versions/{version_id}"
        info = _parse(
            _VersionDocument,
            self.remote.get(f"paper-version-{version_id}", url, max_age=MAX_AGE).data,
        ).version
        raw_builds = self.remote.get(f"paper-builds-{version_id}", f"{url}/builds", max_age=MAX_AGE)
        if not isinstance(raw_builds.data, list):
            raise UnavailableError("source_invalid", "Paper sent an unexpected response.")
        builds = [_parse(_Build, build) for build in raw_builds.data]

        stable = [
            build
            for build in builds
            if build.channel == "STABLE" and SERVER_DOWNLOAD in build.downloads
        ]
        latest = max(stable, key=lambda build: build.id, default=None)
        return PaperVersion(
            version_id=version_id,
            support=(
                PaperSupport.SUPPORTED
                if info.support.status == "SUPPORTED"
                else PaperSupport.UNSUPPORTED
            ),
            java_minimum=info.java.version.minimum,
            stable_build=_build(latest) if latest else None,
            experimental_builds=sum(build.channel != "STABLE" for build in builds),
        )


def _build(build: _Build) -> PaperBuild:
    download = build.downloads[SERVER_DOWNLOAD]
    return PaperBuild(
        number=build.id,
        published_at=build.time,
        file_name=download.name,
        url=download.url,
        sha256=download.checksums.sha256,
        size=download.size,
    )
