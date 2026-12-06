"""Fabric availability and server files, from Fabric's metadata service (ADR 0024).

- Fabric covers only some Minecraft versions (not before 1.14): a version is
  available only if Fabric's game list has it. Releases and snapshots are
  told apart like Mojang's.
- The loader installed is always the latest stable one.
- A Fabric server is the Vanilla server plus libraries (loader, mappings,
  Mixin, ASM). Their list comes from the loader's server profile; each comes
  with its checksum when Fabric publishes one there, otherwise the Maven
  repository's ``.sha512`` file is read at installation. Nothing from Fabric
  is executed by MineControl: no installer, no launcher. The profile's JVM
  arguments are not used, as with Fabric's own server launcher.
"""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.remote import RemoteJson

API_URL = "https://meta.fabricmc.net/v2/versions"
MAVEN_URL = "https://maven.fabricmc.net/"
MAX_AGE = timedelta(hours=1)
# Game versions are also cache keys and URL segments: a strict shape.
_VERSION_ID = re.compile(r"[0-9][0-9A-Za-z._-]{0,63}")
_LOADER_ID = re.compile(r"[0-9][0-9A-Za-z.+-]{0,63}")
_MAVEN_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,127}")
_HEX = {"sha512": 128, "sha256": 64, "sha1": 40}
_MAIN_CLASS = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+")


# ------------------------------------------------------------------ raw documents


class _GameVersion(BaseModel):
    version: str
    stable: bool


class _LoaderVersion(BaseModel):
    version: str
    stable: bool


class _Library(BaseModel):
    name: str
    url: str = MAVEN_URL
    sha1: str | None = None
    sha256: str | None = None
    sha512: str | None = None
    size: int | None = Field(default=None, gt=0)


class _Profile(BaseModel):
    mainClass: str  # noqa: N815 - the document's own name
    libraries: list[_Library]


# ------------------------------------------------------------------ results


@dataclass(frozen=True, slots=True)
class FabricVersions:
    ids: frozenset[str]  # game versions Fabric supports
    fetched_at: datetime
    stale: bool


@dataclass(frozen=True, slots=True)
class FabricLibrary:
    name: str  # Maven coordinates, group:artifact:version
    path: str  # relative path in a Maven layout, also under libraries/
    url: str
    algorithm: str | None  # sha512, sha256 or sha1; None: read from the repository
    digest: str | None
    size: int | None


@dataclass(frozen=True, slots=True)
class FabricServer:
    minecraft_version: str
    loader_version: str
    main_class: str
    libraries: tuple[FabricLibrary, ...]


def _parse[M: BaseModel](model: type[M], data: Any) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise UnavailableError("source_invalid", "Fabric sent an unexpected response.") from exc


def _parse_list[M: BaseModel](model: type[M], data: Any) -> list[M]:
    if not isinstance(data, list):
        raise UnavailableError("source_invalid", "Fabric sent an unexpected response.")
    return [_parse(model, item) for item in data]


def maven_path(name: str) -> str:
    """``group:artifact:version[:classifier]`` -> its path in a Maven repository."""
    parts = name.split(":")
    if len(parts) not in (3, 4) or not all(_MAVEN_PART.fullmatch(part) for part in parts):
        raise UnavailableError("source_invalid", f"Fabric listed an invalid library: {name!r}.")
    group, artifact, version = parts[:3]
    if ".." in name:
        raise UnavailableError("source_invalid", f"Fabric listed an invalid library: {name!r}.")
    classifier = f"-{parts[3]}" if len(parts) == 4 else ""
    return f"{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}{classifier}.jar"


def _library(raw: _Library) -> FabricLibrary:
    path = maven_path(raw.name)
    base = raw.url if raw.url.endswith("/") else f"{raw.url}/"
    for algorithm, length in _HEX.items():
        digest = getattr(raw, algorithm)
        if digest is not None and re.fullmatch(f"[0-9a-f]{{{length}}}", digest):
            return FabricLibrary(raw.name, path, base + path, algorithm, digest, raw.size)
    return FabricLibrary(raw.name, path, base + path, None, None, raw.size)


class FabricCatalog:
    def __init__(self, remote: RemoteJson) -> None:
        self.remote = remote

    def versions(self, *, refresh: bool = False) -> FabricVersions:
        cached = self.remote.get("fabric-game", f"{API_URL}/game", max_age=MAX_AGE, force=refresh)
        games = _parse_list(_GameVersion, cached.data)
        ids = frozenset(game.version for game in games if _VERSION_ID.fullmatch(game.version))
        return FabricVersions(ids=ids, fetched_at=cached.fetched_at, stale=cached.stale)

    def _loaders(self) -> list[_LoaderVersion]:
        cached = self.remote.get("fabric-loader", f"{API_URL}/loader", max_age=MAX_AGE)
        return _parse_list(_LoaderVersion, cached.data)

    def loader_versions(self) -> frozenset[str]:
        """Every loader Fabric publishes, stable or not (a modpack names its own)."""
        return frozenset(
            loader.version for loader in self._loaders() if _LOADER_ID.fullmatch(loader.version)
        )

    def loader_version(self) -> str:
        """The latest stable loader."""
        for loader in self._loaders():  # newest first
            if loader.stable and _LOADER_ID.fullmatch(loader.version):
                return loader.version
        raise UnavailableError("fabric_loader_not_available", "Fabric lists no stable loader.")

    def server(self, minecraft_version: str, loader_version: str | None = None) -> FabricServer:
        """What a Fabric server of this version needs, with ``loader_version`` or
        else the latest stable loader."""
        if minecraft_version not in self.versions().ids:
            raise NotFoundError(
                "fabric_version_not_found", "Fabric is not available for this Minecraft version."
            )
        if loader_version is None:
            loader = self.loader_version()
        elif loader_version in self.loader_versions():
            loader = loader_version
        else:
            raise NotFoundError(
                "fabric_loader_not_found", f"Fabric does not publish loader {loader_version}."
            )
        url = f"{API_URL}/loader/{minecraft_version}/{loader}/server/json"
        cached = self.remote.get(
            f"fabric-server-{minecraft_version}-{loader}".lower().replace("+", "_"),
            url,
            max_age=MAX_AGE,
        )
        profile = _parse(_Profile, cached.data)
        if not profile.libraries or not _MAIN_CLASS.fullmatch(profile.mainClass):
            raise UnavailableError("source_invalid", "Fabric sent an unexpected server profile.")
        return FabricServer(
            minecraft_version=minecraft_version,
            loader_version=loader,
            main_class=profile.mainClass,
            libraries=tuple(_library(library) for library in profile.libraries),
        )
