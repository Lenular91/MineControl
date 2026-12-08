"""Forge availability, from Forge's own promotions (ADR 0027).

- Forge marks, for each Minecraft version, a ``recommended`` build (the one
  its authors advise) and a ``latest`` one, in ``promotions_slim.json`` on
  ``files.minecraftforge.net``. Only the recommended build is installed: a
  version with a latest build only is shown, not offered, as NeoForge's betas.
- MineControl installs Forge from Minecraft 1.13 on: older Forge describes its
  mods in ``mcmod.info`` and installs differently. Forge still covers those
  versions: they are told apart (``supported``), never hidden.
- Keys of any other shape (pre-releases, ``1.7.10_pre4``…) are ignored, and so
  are build numbers of an unexpected shape.
- The catalogue only reads the promotions; the installer (step 2) is a
  separate download from ``maven.minecraftforge.net``, verified by its sha512.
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

API_URL = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"
MAX_AGE = timedelta(hours=1)
FIRST_SUPPORTED = (1, 13)  # mods.toml, modern installer
_KEY = re.compile(r"((?:1\.[0-9]{1,2}|[2-9][0-9])(?:\.[0-9]{1,2}){0,2})-(recommended|latest)")
_BUILD = re.compile(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,6}(?:\.[0-9]{1,6})?")


class _Promotions(BaseModel):
    promos: dict[str, str]


@dataclass(frozen=True, slots=True)
class ForgeLine:
    """Forge for one Minecraft version."""

    minecraft_version: str
    recommended: str | None  # the build installed
    latest: str | None  # latest build, when it differs from the recommended one
    supported: bool  # MineControl installs Forge for this version (1.13 on)


@dataclass(frozen=True, slots=True)
class ForgeVersions:
    lines: Mapping[str, ForgeLine]  # by Minecraft version
    fetched_at: datetime
    stale: bool

    @property
    def ids(self) -> frozenset[str]:
        """Minecraft versions MineControl can install Forge for (recommended or not)."""
        return frozenset(minecraft for minecraft, line in self.lines.items() if line.supported)


def is_forge_build(build: str) -> bool:
    """Whether ``build`` has the shape of a Forge build number (``47.3.0``)."""
    return _BUILD.fullmatch(build) is not None


def is_supported(minecraft_version: str) -> bool:
    """Forge from 1.13 on, and every year version (26.1…)."""
    parts = tuple(int(part) for part in minecraft_version.split("."))
    return parts[0] > 1 or parts[:2] >= FIRST_SUPPORTED


def _lines(promotions: Mapping[str, str]) -> dict[str, ForgeLine]:
    found: dict[str, dict[str, str]] = {}
    for key, build in promotions.items():
        match = _KEY.fullmatch(key)
        if match is None or _BUILD.fullmatch(build) is None:
            continue
        found.setdefault(match.group(1), {})[match.group(2)] = build
    lines: dict[str, ForgeLine] = {}
    for minecraft, builds in found.items():
        recommended = builds.get("recommended")
        latest = builds.get("latest")
        lines[minecraft] = ForgeLine(
            minecraft_version=minecraft,
            recommended=recommended,
            latest=latest if latest != recommended else None,
            supported=is_supported(minecraft),
        )
    return lines


def _parse(data: Any) -> _Promotions:
    try:
        return _Promotions.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError("source_invalid", "Forge sent an unexpected response.") from exc


class ForgeCatalog:
    def __init__(self, remote: RemoteJson) -> None:
        self.remote = remote

    def versions(self, *, refresh: bool = False) -> ForgeVersions:
        cached = self.remote.get("forge-promotions", API_URL, max_age=MAX_AGE, force=refresh)
        lines = _lines(_parse(cached.data).promos)
        return ForgeVersions(
            lines=MappingProxyType(lines), fetched_at=cached.fetched_at, stale=cached.stale
        )

    def line(self, minecraft_version: str) -> ForgeLine:
        """Forge for this Minecraft version; raise if MineControl cannot install it."""
        line = self.versions().lines.get(minecraft_version)
        if line is None or not line.supported:
            raise NotFoundError(
                "forge_version_not_found",
                "Forge is not available for this Minecraft version.",
            )
        return line
