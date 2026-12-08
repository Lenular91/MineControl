"""Minecraft versions from Mojang's official manifest (ADR 0009).

Only versions that have a server are listed: from 1.2.5 on (earlier releases,
alphas and betas have none). Each version is a release or a snapshot
(pre-releases, release candidates and April Fools versions included), and may
be flagged:

- historical: released before 1.8 (2014). These versions only get legacy or
  unsupported server builds and outdated network protocols;
- Log4Shell: released from the 1.7 development cycle up to 1.18.1 (exclusive),
  which ship a vulnerable Log4j and need the documented mitigations.

The required Java version and the server download are in each version's own
document, fetched on demand and cached forever (it never changes; its SHA-1
is published in the manifest and verified).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.remote import RemoteJson

MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
MANIFEST_KEY = "mojang-manifest"
MANIFEST_MAX_AGE = timedelta(hours=1)

FIRST_SERVER_VERSION = "1.2.5"
FIRST_MODERN_VERSION = "1.8"  # older versions are "historical"
LAST_UNAFFECTED_BY_LOG4SHELL = "1.6.4"  # Log4j arrived during the 1.7 cycle
LOG4SHELL_FIX_VERSION = "1.18.1"
DEFAULT_JAVA_MAJOR = 8  # old version documents do not state it


class Channel(StrEnum):
    RELEASE = "release"
    SNAPSHOT = "snapshot"


# ------------------------------------------------------------------ raw documents


class _ManifestEntry(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    type: str
    url: str
    releaseTime: datetime  # noqa: N815 - Mojang's field name
    sha1: str = Field(pattern=r"^[0-9a-f]{40}$")


class _Latest(BaseModel):
    release: str
    snapshot: str


class _Manifest(BaseModel):
    latest: _Latest
    versions: list[_ManifestEntry]


class _ServerFile(BaseModel):
    url: str
    sha1: str = Field(pattern=r"^[0-9a-f]{40}$")
    size: int = Field(gt=0)


class _Downloads(BaseModel):
    server: _ServerFile | None = None


class _JavaVersion(BaseModel):
    majorVersion: int = Field(ge=8)  # noqa: N815 - Mojang's field name


class _AssetIndex(BaseModel):
    url: str
    sha1: str = Field(pattern=r"^[0-9a-f]{40}$")


class _VersionDocument(BaseModel):
    id: str
    downloads: _Downloads = Field(default_factory=_Downloads)
    assetIndex: _AssetIndex | None = None  # noqa: N815 - Mojang's field name
    javaVersion: _JavaVersion | None = None  # noqa: N815 - Mojang's field name


# ------------------------------------------------------------------ results


@dataclass(frozen=True, slots=True)
class VersionSummary:
    id: str
    channel: Channel
    released_at: datetime
    historical: bool
    log4shell: bool


@dataclass(frozen=True, slots=True)
class ServerDownload:
    url: str
    sha1: str
    size: int


@dataclass(frozen=True, slots=True)
class AssetIndex:
    url: str
    sha1: str


@dataclass(frozen=True, slots=True)
class VersionDetail:
    version: VersionSummary
    java_major: int
    server: ServerDownload | None  # None: Mojang publishes no server for it
    asset_index: "AssetIndex | None" = None  # game assets, translations included (ADR 0033)


@dataclass(frozen=True, slots=True)
class Catalog:
    versions: list[VersionSummary]  # newest first
    latest_release: str | None
    latest_snapshot: str | None
    fetched_at: datetime
    stale: bool  # the source was unreachable: this is the last cached copy


def _parse[M: BaseModel](model: type[M], data: Any) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError("source_invalid", "Mojang sent an unexpected version list.") from exc


class MojangCatalog:
    def __init__(self, remote: RemoteJson) -> None:
        self.remote = remote

    def catalog(self, *, refresh: bool = False) -> Catalog:
        cached = self.remote.get(
            MANIFEST_KEY, MANIFEST_URL, max_age=MANIFEST_MAX_AGE, force=refresh
        )
        manifest = _parse(_Manifest, cached.data)
        versions = _summaries(manifest.versions)
        listed = {version.id for version in versions}
        return Catalog(
            versions=versions,
            latest_release=manifest.latest.release if manifest.latest.release in listed else None,
            latest_snapshot=manifest.latest.snapshot
            if manifest.latest.snapshot in listed
            else None,
            fetched_at=cached.fetched_at,
            stale=cached.stale,
        )

    def version(self, version_id: str) -> VersionDetail:
        cached = self.remote.get(MANIFEST_KEY, MANIFEST_URL, max_age=MANIFEST_MAX_AGE)
        manifest = _parse(_Manifest, cached.data)
        summaries = {summary.id: summary for summary in _summaries(manifest.versions)}
        summary = summaries.get(version_id)
        entry = next((entry for entry in manifest.versions if entry.id == version_id), None)
        if summary is None or entry is None:
            raise NotFoundError("version_not_found", "This Minecraft version has no server.")

        document = _parse(
            _VersionDocument,
            self.remote.get(
                f"mojang-version-{entry.sha1}", entry.url, max_age=None, sha1=entry.sha1
            ).data,
        )
        server = document.downloads.server
        return VersionDetail(
            version=summary,
            java_major=(
                document.javaVersion.majorVersion if document.javaVersion else DEFAULT_JAVA_MAJOR
            ),
            server=ServerDownload(server.url, server.sha1, server.size) if server else None,
            asset_index=(
                AssetIndex(document.assetIndex.url, document.assetIndex.sha1)
                if document.assetIndex
                else None
            ),
        )


def _summaries(entries: list[_ManifestEntry]) -> list[VersionSummary]:
    released = {entry.id: entry.releaseTime for entry in entries}
    first_server = released.get(FIRST_SERVER_VERSION)
    first_modern = released.get(FIRST_MODERN_VERSION)
    log4shell_start = released.get(LAST_UNAFFECTED_BY_LOG4SHELL)
    log4shell_fix = released.get(LOG4SHELL_FIX_VERSION)

    summaries: list[VersionSummary] = []
    for entry in sorted(entries, key=lambda item: item.releaseTime, reverse=True):
        if entry.type not in (Channel.RELEASE, Channel.SNAPSHOT):
            continue  # old_alpha / old_beta: no server
        if first_server is not None and entry.releaseTime < first_server:
            continue
        summaries.append(
            VersionSummary(
                id=entry.id,
                channel=Channel(entry.type),
                released_at=entry.releaseTime,
                historical=first_modern is not None and entry.releaseTime < first_modern,
                log4shell=(
                    log4shell_start is not None
                    and log4shell_fix is not None
                    and log4shell_start < entry.releaseTime < log4shell_fix
                ),
            )
        )
    return summaries
