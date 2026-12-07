"""NeoForge availability, from NeoForged's Maven repository (ADR 0026).

- NeoForge publishes one list of builds. A build's number names its
  Minecraft version: ``21.1.200`` is for 1.21.1 and ``21.0.167`` for 1.21
  (from 1.20.2 to 1.21.11); ``26.3.0.119`` is for 26.3 and ``26.1.1.5`` for
  26.1.1 (year versions, from 26.1 on). Snapshot builds (``+snapshot``),
  April Fools builds and any other shape are ignored.
- Builds ending in ``-beta`` are betas. Only a stable build is installed,
  the latest one, as for Paper's experimental builds: a version with betas
  only is shown, not offered.
- The catalogue only reads the list; the installer (step 2) is a separate
  download, verified by the sha512 published next to it.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Any

from pydantic import BaseModel, ValidationError

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.remote import RemoteJson

API_URL = "https://maven.neoforged.net/api/maven/versions/releases/net/neoforged/neoforge"
MAX_AGE = timedelta(hours=1)
FIRST_YEAR_VERSION = 26  # 26.1: Minecraft's year versions, four-part builds
_BUILD = re.compile(r"([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,6})(?:\.([0-9]{1,6}))?(-beta)?")


class _Versions(BaseModel):
    versions: list[str]


@dataclass(frozen=True, slots=True)
class NeoForgeBuild:
    version: str  # NeoForge's own number, e.g. 21.1.200
    minecraft_version: str
    beta: bool
    order: tuple[int, ...]  # compares builds of one Minecraft version


@dataclass(frozen=True, slots=True)
class NeoForgeLine:
    """NeoForge for one Minecraft version."""

    minecraft_version: str
    stable: str | None  # latest stable build: the one installed
    latest_beta: str | None  # latest beta, if newer than the stable build
    builds: int


@dataclass(frozen=True, slots=True)
class NeoForgeVersions:
    lines: Mapping[str, NeoForgeLine]  # by Minecraft version
    fetched_at: datetime
    stale: bool

    @property
    def ids(self) -> frozenset[str]:
        """Minecraft versions NeoForge covers, stable or beta."""
        return frozenset(self.lines)


def parse_build(version: str) -> NeoForgeBuild | None:
    """A NeoForge build number and its Minecraft version; None for any other shape."""
    match = _BUILD.fullmatch(version)
    if match is None:
        return None
    major, minor, patch = (int(match.group(index)) for index in (1, 2, 3))
    build = match.group(4)
    beta = match.group(5) is not None
    if build is not None and major >= FIRST_YEAR_VERSION:
        minecraft = f"{major}.{minor}" if patch == 0 else f"{major}.{minor}.{patch}"
        return NeoForgeBuild(version, minecraft, beta, (major, minor, patch, int(build)))
    if build is None and 20 <= major < FIRST_YEAR_VERSION:
        minecraft = f"1.{major}" if minor == 0 else f"1.{major}.{minor}"
        return NeoForgeBuild(version, minecraft, beta, (major, minor, patch))
    return None


def _lines(versions: list[str]) -> dict[str, NeoForgeLine]:
    builds: dict[str, list[NeoForgeBuild]] = {}
    for version in versions:
        build = parse_build(version)
        if build is not None:
            builds.setdefault(build.minecraft_version, []).append(build)
    lines: dict[str, NeoForgeLine] = {}
    for minecraft, items in builds.items():
        items.sort(key=lambda item: (item.order, not item.beta))
        stables = [item for item in items if not item.beta]
        stable = stables[-1] if stables else None
        newest = items[-1]
        lines[minecraft] = NeoForgeLine(
            minecraft_version=minecraft,
            stable=stable.version if stable else None,
            latest_beta=newest.version if newest.beta else None,
            builds=len(items),
        )
    return lines


def _parse(data: Any) -> _Versions:
    try:
        return _Versions.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError("source_invalid", "NeoForge sent an unexpected response.") from exc


class NeoForgeCatalog:
    def __init__(self, remote: RemoteJson) -> None:
        self.remote = remote

    def versions(self, *, refresh: bool = False) -> NeoForgeVersions:
        cached = self.remote.get("neoforge-versions", API_URL, max_age=MAX_AGE, force=refresh)
        lines = _lines(_parse(cached.data).versions)
        return NeoForgeVersions(
            lines=MappingProxyType(lines), fetched_at=cached.fetched_at, stale=cached.stale
        )

    def line(self, minecraft_version: str) -> NeoForgeLine:
        """NeoForge for this Minecraft version; raise if NeoForge does not cover it."""
        line = self.versions().lines.get(minecraft_version)
        if line is None:
            raise NotFoundError(
                "neoforge_version_not_found",
                "NeoForge is not available for this Minecraft version.",
            )
        return line
