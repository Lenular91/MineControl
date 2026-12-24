"""Eclipse Temurin runtimes from the Adoptium API (ADR 0008).

MineControl installs JREs (smaller than JDKs, enough to run a server) for
the machine's system and architecture. Each package comes with a SHA-256
checksum, verified at installation.
"""

import platform
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from minecontrol.core.system import WINDOWS
from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.remote import RemoteJson

API_URL = "https://api.adoptium.net/v3"
RELEASES_KEY = "adoptium-releases"
MAX_AGE = timedelta(hours=1)
SYSTEM = "windows" if WINDOWS else "linux"  # Adoptium's name
_ARCHITECTURES = {"amd64": "x64", "x86_64": "x64", "arm64": "aarch64", "aarch64": "aarch64"}


def machine_architecture() -> str:
    """Adoptium's name for this machine's architecture (x64 by default)."""
    return _ARCHITECTURES.get(platform.machine().lower(), "x64")


# ------------------------------------------------------------------ raw documents


class _AvailableReleases(BaseModel):
    available_lts_releases: list[int]
    most_recent_lts: int


class _Package(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9._+-]+\.(zip|tar\.gz)$")
    link: str
    checksum: str = Field(pattern=r"^[0-9a-f]{64}$")
    size: int = Field(gt=0)


class _Binary(BaseModel):
    image_type: str
    os: str
    architecture: str
    package: _Package
    updated_at: datetime


class _Version(BaseModel):
    major: int
    openjdk_version: str


class _Asset(BaseModel):
    binary: _Binary
    release_name: str
    version: _Version


# ------------------------------------------------------------------ results


@dataclass(frozen=True, slots=True)
class JavaReleases:
    lts: tuple[int, ...]  # ascending, e.g. (8, 11, 17, 21, 25)
    fetched_at: datetime
    stale: bool


@dataclass(frozen=True, slots=True)
class JavaPackage:
    major: int
    version: str  # e.g. "25.0.5.1+2-LTS"
    release_name: str  # e.g. "jdk-25.0.5.1+2"
    architecture: str
    file_name: str
    url: str
    sha256: str
    size: int
    published_at: datetime


def _parse[M: BaseModel](model: type[M], data: Any) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError("source_invalid", "Adoptium sent an unexpected response.") from exc


class AdoptiumCatalog:
    def __init__(
        self, remote: RemoteJson, architecture: str | None = None, system: str = SYSTEM
    ) -> None:
        self.remote = remote
        self.system = system
        self.architecture = architecture or machine_architecture()

    def releases(self, *, refresh: bool = False) -> JavaReleases:
        cached = self.remote.get(
            RELEASES_KEY, f"{API_URL}/info/available_releases", max_age=MAX_AGE, force=refresh
        )
        releases = _parse(_AvailableReleases, cached.data)
        return JavaReleases(
            lts=tuple(sorted(set(releases.available_lts_releases))),
            fetched_at=cached.fetched_at,
            stale=cached.stale,
        )

    def latest_jre(self, major: int) -> JavaPackage:
        """Latest Temurin JRE for this system; NotFoundError if none is published."""
        if not 8 <= major <= 99:
            raise NotFoundError("java_not_available", "No Temurin runtime for this Java version.")
        url = (
            f"{API_URL}/assets/latest/{major}/hotspot"
            f"?architecture={self.architecture}&image_type=jre&os={self.system}&vendor=eclipse"
        )
        cached = self.remote.get(f"adoptium-jre-{major}-{self.architecture}", url, max_age=MAX_AGE)
        if not isinstance(cached.data, list):
            raise UnavailableError("source_invalid", "Adoptium sent an unexpected response.")
        assets = [_parse(_Asset, asset) for asset in cached.data]
        matching = [
            asset
            for asset in assets
            if asset.binary.image_type == "jre"
            and asset.binary.os == self.system
            and asset.binary.architecture == self.architecture
            and asset.version.major == major
        ]
        if not matching:
            raise NotFoundError("java_not_available", "No Temurin runtime for this Java version.")
        asset = max(matching, key=lambda item: item.binary.updated_at)
        package = asset.binary.package
        return JavaPackage(
            major=major,
            version=asset.version.openjdk_version,
            release_name=asset.release_name,
            architecture=self.architecture,
            file_name=package.name,
            url=package.link,
            sha256=package.checksum,
            size=package.size,
            published_at=asset.binary.updated_at,
        )
