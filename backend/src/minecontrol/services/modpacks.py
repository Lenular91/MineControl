"""Reading and checking Modrinth modpacks (``.mrpack``, ADR 0025).

A ``.mrpack`` is a zip holding ``modrinth.index.json`` (the files to download,
each with its size and hashes) and the pack's own files under ``overrides/``
(both sides) and ``server-overrides/`` (server only, applied last). This
module only reads and checks a pack; nothing is downloaded or written here.

What a pack may do is narrow:

- Fabric, NeoForge and Forge (from Minecraft 1.13): the pack names its loader
  and the exact loader version it was made with; a Quilt pack, or one asking
  for two loaders, is refused.
- Downloads come from the hosts the format allows, over HTTPS, and each file
  carries a sha512 checked after download.
- Every target is a safe relative path inside the server folder; the files
  MineControl owns (``eula.txt``, the server jars, the loaders' libraries and
  launch scripts...) are
  never written from a pack: they are skipped and reported.
- Files the pack marks as unsupported on the server (client-only mods) and
  ``client-overrides/`` are skipped.
- Sizes and counts are bounded, so a hostile archive cannot fill the disk.
"""

import json
import re
import stat
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from minecontrol.core.paths import UnsafePathError, validate_component
from minecontrol.db.models import ServerSoftware
from minecontrol.services import forge
from minecontrol.services.errors import RuleViolationError

INDEX_FILE = "modrinth.index.json"
OVERRIDES = "overrides/"
SERVER_OVERRIDES = "server-overrides/"
CLIENT_OVERRIDES = "client-overrides/"

MAX_ARCHIVE_BYTES = 1024**3
MAX_INDEX_BYTES = 8 * 1024 * 1024
MAX_ENTRIES = 20_000  # zip entries
MAX_FILES = 2_000  # downloads listed in the index
MAX_URLS = 8  # mirrors per file
MAX_URL_LENGTH = 2_048
MAX_FILE_BYTES = 256 * 1024 * 1024  # one download or one override
MAX_DOWNLOAD_BYTES = 4 * 1024**3  # all downloads
MAX_OVERRIDE_BYTES = 2 * 1024**3  # all overrides, uncompressed
MAX_NAME_LENGTH = 200
MAX_VERSION_LENGTH = 100
MAX_SUMMARY_LENGTH = 2_000

# The hosts the format allows (Modrinth's documentation of .mrpack).
PACK_HOSTS = frozenset(
    {"cdn.modrinth.com", "github.com", "raw.githubusercontent.com", "gitlab.com"}
)
# GitHub release downloads redirect to its asset storage.
DOWNLOAD_HOSTS = PACK_HOSTS | {
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
}

# Paths a pack never writes, compared case-insensitively (Windows).
PROTECTED_FILES = frozenset(
    {
        "eula.txt",
        "server.jar",
        "minecraft-server.jar",
        "fabric-server-launcher.properties",
        # Written by the NeoForge and Forge installers; MineControl launches
        # the server itself and gives it its own Java options.
        "run.bat",
        "run.sh",
        "user_jvm_args.txt",
    }
)
# The jars the NeoForge and Forge installers put at the server's root
# (Forge 1.13-1.16.5 launches one of them, the others are shims).
_PROTECTED_JAR = re.compile(r"(?:neoforge|forge|minecraft_server)[-.][^/]*\.jar")
PROTECTED_FOLDERS = frozenset({"libraries", ".fabric"})
_TEMPORARY_PREFIX = ".minecontrol-"

# The pack's loader dependency (Modrinth's names) and the server it makes.
LOADERS = MappingProxyType(
    {
        "fabric-loader": ServerSoftware.FABRIC,
        "neoforge": ServerSoftware.NEOFORGE,
        "forge": ServerSoftware.FORGE,
    }
)
_LOADER_NAMES = {
    ServerSoftware.FABRIC: "Fabric",
    ServerSoftware.NEOFORGE: "NeoForge",
    ServerSoftware.FORGE: "Forge",
}
_UNSUPPORTED_LOADERS = {"quilt-loader": "Quilt"}
# Shapes of Minecraft versions and of the loaders' own versions.
_VERSION_ID = re.compile(r"[0-9][0-9A-Za-z._-]{0,63}")
_LOADER_ID = re.compile(r"[0-9][0-9A-Za-z.+-]{0,63}")
_SHA1 = re.compile(r"[0-9a-f]{40}")
_SHA512 = re.compile(r"[0-9a-f]{128}")
_DRIVE = re.compile(r"[A-Za-z]:")

Side = Literal["required", "optional", "unsupported"]


class _Env(BaseModel):
    model_config = ConfigDict(extra="ignore")

    client: Side
    server: Side


class _File(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    path: str = Field(min_length=1, max_length=1_024)
    hashes: dict[str, str]
    env: _Env | None = None
    downloads: list[str] = Field(min_length=1, max_length=MAX_URLS)
    file_size: int = Field(alias="fileSize", ge=0)


class _Index(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    format_version: int = Field(alias="formatVersion")
    game: str
    version_id: str = Field(alias="versionId")
    name: str
    summary: str | None = None
    files: list[_File] = Field(max_length=MAX_FILES)
    dependencies: dict[str, str]


@dataclass(frozen=True, slots=True)
class PackFile:
    """A file of the pack to download: ``urls`` are mirrors of the same bytes."""

    path: str
    urls: tuple[str, ...]
    sha1: str
    sha512: str
    size: int


@dataclass(frozen=True, slots=True)
class Modpack:
    """A checked pack, ready to be installed on a server."""

    name: str
    version: str
    summary: str | None
    minecraft: str
    software: ServerSoftware  # FABRIC, NEOFORGE or FORGE
    loader_version: str
    files: tuple[PackFile, ...]
    # Target path -> zip entry, server-overrides already winning over overrides.
    overrides: Mapping[str, str]
    client_only: int  # downloads skipped because the server does not use them
    protected: tuple[str, ...]  # targets skipped because MineControl owns them

    @property
    def download_bytes(self) -> int:
        return sum(file.size for file in self.files)

    @property
    def override_count(self) -> int:
        return len(self.overrides)


def _invalid(message: str) -> RuleViolationError:
    return RuleViolationError("modpack_invalid", message)


def safe_target(raw: str) -> str:
    """Return a pack path normalised to ``a/b/c``, or raise for an unsafe one."""
    path = raw.replace("\\", "/")
    if not path or path.startswith("/") or _DRIVE.match(path):
        raise RuleViolationError("modpack_unsafe_path", f"Unsafe path in the modpack: {raw!r}.")
    try:
        parts = [validate_component(part) for part in path.split("/")]
    except UnsafePathError:
        raise RuleViolationError(
            "modpack_unsafe_path", f"Unsafe path in the modpack: {raw!r}."
        ) from None
    return "/".join(parts)


def is_protected(target: str) -> bool:
    """Whether ``target`` (from :func:`safe_target`) is a file MineControl owns."""
    parts = target.casefold().split("/")
    return (
        target.casefold() in PROTECTED_FILES
        or bool(_PROTECTED_JAR.fullmatch(target.casefold()))
        or parts[0] in PROTECTED_FOLDERS
        or any(part.startswith(_TEMPORARY_PREFIX) for part in parts)
    )


def _check_url(url: str) -> str:
    if len(url) > MAX_URL_LENGTH:
        raise _invalid("A download address of the modpack is too long.")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise _invalid(f"Invalid download address in the modpack: {url!r}.") from None
    if parts.scheme != "https" or parts.username or parts.password or port not in {None, 443}:
        raise RuleViolationError(
            "modpack_untrusted_host", f"The modpack downloads over an unsafe address: {url!r}."
        )
    if (parts.hostname or "").casefold() not in PACK_HOSTS:
        raise RuleViolationError(
            "modpack_untrusted_host",
            f"The modpack downloads from {parts.hostname!r}, a host the format does not allow.",
        )
    return url


def loader_name(software: ServerSoftware) -> str:
    return _LOADER_NAMES[software]


def _forge_supported(minecraft: str) -> bool:
    try:
        return forge.is_supported(minecraft)
    except ValueError:  # a snapshot or pre-release: Forge has none
        return False


def _check_dependencies(dependencies: dict[str, str]) -> tuple[str, ServerSoftware, str]:
    for key, label in _UNSUPPORTED_LOADERS.items():
        if key in dependencies:
            raise RuleViolationError(
                "modpack_loader_unsupported",
                f"This modpack runs on {label}; MineControl installs Fabric, NeoForge "
                "and Forge modpacks.",
            )
    minecraft = dependencies.get("minecraft")
    if minecraft is None or not _VERSION_ID.fullmatch(minecraft):
        raise _invalid("The modpack does not give a valid Minecraft version.")
    found = [(key, software) for key, software in LOADERS.items() if key in dependencies]
    if not found:
        raise RuleViolationError(
            "modpack_loader_unsupported",
            "This modpack names no loader MineControl installs (Fabric, NeoForge or Forge).",
        )
    if len(found) > 1:
        raise _invalid("The modpack asks for more than one loader.")
    key, software = found[0]
    loader = dependencies[key]
    if not _LOADER_ID.fullmatch(loader):
        raise _invalid(f"The modpack does not give a valid {_LOADER_NAMES[software]} version.")
    if software is ServerSoftware.FORGE and not _forge_supported(minecraft):
        raise RuleViolationError(
            "modpack_loader_unsupported",
            f"This modpack runs on Forge for Minecraft {minecraft}; MineControl installs "
            "Forge from Minecraft 1.13 on.",
        )
    return minecraft, software, loader


def _check_file(file: _File) -> PackFile:
    hashes = {name.casefold(): value.casefold() for name, value in file.hashes.items()}
    sha1, sha512 = hashes.get("sha1", ""), hashes.get("sha512", "")
    if not _SHA1.fullmatch(sha1) or not _SHA512.fullmatch(sha512):
        raise _invalid(f"The modpack file {file.path!r} lacks a valid sha1 and sha512.")
    if file.file_size > MAX_FILE_BYTES:
        raise RuleViolationError(
            "modpack_too_large", f"The modpack file {file.path!r} is larger than 256 MiB."
        )
    return PackFile(
        path=safe_target(file.path),
        urls=tuple(_check_url(url) for url in file.downloads),
        sha1=sha1,
        sha512=sha512,
        size=file.file_size,
    )


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    return stat.S_ISLNK(info.external_attr >> 16)


def _read_index(archive: zipfile.ZipFile) -> _Index:
    try:
        info = archive.getinfo(INDEX_FILE)
    except KeyError:
        raise _invalid(f"This file is not a modpack: {INDEX_FILE} is missing.") from None
    if info.file_size > MAX_INDEX_BYTES or _is_symlink(info):
        raise _invalid(f"The modpack's {INDEX_FILE} is not usable.")
    with archive.open(info) as stream:
        raw = stream.read(MAX_INDEX_BYTES + 1)
    if len(raw) > MAX_INDEX_BYTES:
        raise _invalid(f"The modpack's {INDEX_FILE} is not usable.")
    try:
        return _Index.model_validate(json.loads(raw.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError):
        raise _invalid(f"The modpack's {INDEX_FILE} is not valid.") from None


def _overrides(
    archive: zipfile.ZipFile,
    protected: list[str],
    prefixes: tuple[str, ...] = (OVERRIDES, SERVER_OVERRIDES),
) -> dict[str, str]:
    entries = archive.infolist()
    if len(entries) > MAX_ENTRIES:
        raise RuleViolationError("modpack_too_large", "The modpack holds too many files.")
    # Keyed case-insensitively (Windows): the last entry wins, the last prefix last.
    found: dict[str, tuple[str, str]] = {}
    total = 0
    for prefix in prefixes:
        for info in entries:
            name = info.filename.replace("\\", "/")
            if not name.startswith(prefix) or info.is_dir() or name == prefix:
                continue
            if _is_symlink(info):
                raise RuleViolationError(
                    "modpack_unsafe_path", f"The modpack holds a link: {info.filename!r}."
                )
            if info.flag_bits & 0x1:
                raise _invalid(f"The modpack holds an encrypted file: {info.filename!r}.")
            if info.file_size > MAX_FILE_BYTES:
                raise RuleViolationError(
                    "modpack_too_large", f"The modpack file {name!r} is larger than 256 MiB."
                )
            target = safe_target(name[len(prefix) :])
            if is_protected(target):
                protected.append(target)
                continue
            previous = found.get(target.casefold())
            if previous is not None:
                total -= archive.getinfo(previous[1]).file_size
            found[target.casefold()] = (target, info.filename)
            total += info.file_size
            if total > MAX_OVERRIDE_BYTES:
                raise RuleViolationError(
                    "modpack_too_large", "The modpack's own files are larger than 2 GiB."
                )
    return {target: entry for target, entry in found.values()}


def read_modpack(path: Path) -> Modpack:
    """Read and check the ``.mrpack`` at ``path``; raise :class:`RuleViolationError`."""
    try:
        if path.stat().st_size > MAX_ARCHIVE_BYTES:
            raise RuleViolationError("modpack_too_large", "The modpack is larger than 1 GiB.")
        with zipfile.ZipFile(path) as archive:
            index = _read_index(archive)
            protected: list[str] = []
            overrides = _overrides(archive, protected)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError):
        raise _invalid("This file is not a modpack: it is not a valid archive.") from None
    except OSError as error:
        raise _invalid(f"The modpack cannot be read: {error.strerror or error}.") from None

    if index.format_version != 1 or index.game != "minecraft":
        raise _invalid("This modpack format is not supported (format 1, Minecraft only).")
    name = index.name.strip()
    version = index.version_id.strip()
    if not name or len(name) > MAX_NAME_LENGTH:
        raise _invalid("The modpack's name is missing or too long.")
    if not version or len(version) > MAX_VERSION_LENGTH:
        raise _invalid("The modpack's version is missing or too long.")
    summary = (index.summary or "").strip()[:MAX_SUMMARY_LENGTH] or None
    minecraft, software, loader = _check_dependencies(index.dependencies)

    files: list[PackFile] = []
    seen: set[str] = set()
    client_only = 0
    for raw in index.files:
        file = _check_file(raw)
        if raw.env is not None and raw.env.server == "unsupported":
            client_only += 1
            continue
        if is_protected(file.path):
            protected.append(file.path)
            continue
        if file.path.casefold() in seen:
            raise _invalid(f"The modpack lists {file.path!r} twice.")
        seen.add(file.path.casefold())
        files.append(file)
    if sum(file.size for file in files) > MAX_DOWNLOAD_BYTES:
        raise RuleViolationError("modpack_too_large", "The modpack's downloads exceed 4 GiB.")

    return Modpack(
        name=name,
        version=version,
        summary=summary,
        minecraft=minecraft,
        software=software,
        loader_version=loader,
        files=tuple(files),
        overrides=MappingProxyType(overrides),
        client_only=client_only,
        protected=tuple(sorted(set(protected))),
    )


@dataclass(frozen=True, slots=True)
class PlayersPack:
    """What a pack gives the players beyond the server (ADR 0037)."""

    files: tuple[PackFile, ...]  # downloads the server does not use
    # Target path -> zip entry, client-overrides winning; nothing under mods/.
    overrides: Mapping[str, str]
    optional: frozenset[str]  # paths of the files the players may leave out


def players_files(path: Path) -> PlayersPack:
    """The players' side of the ``.mrpack`` at ``path``, checked like :func:`read_modpack`."""
    try:
        if path.stat().st_size > MAX_ARCHIVE_BYTES:
            raise RuleViolationError("modpack_too_large", "The modpack is larger than 1 GiB.")
        with zipfile.ZipFile(path) as archive:
            index = _read_index(archive)
            overrides = _overrides(archive, [], (OVERRIDES, CLIENT_OVERRIDES))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError):
        raise _invalid("This file is not a modpack: it is not a valid archive.") from None
    except OSError as error:
        raise _invalid(f"The modpack cannot be read: {error.strerror or error}.") from None

    files: list[PackFile] = []
    optional: set[str] = set()
    for raw in index.files:
        file = _check_file(raw)
        if raw.env is None or raw.env.server != "unsupported" or raw.env.client == "unsupported":
            continue
        files.append(file)
        if raw.env.client == "optional":
            optional.add(file.path)
    kept = {
        target: entry
        for target, entry in overrides.items()
        if not target.casefold().startswith("mods/")
    }
    return PlayersPack(
        files=tuple(files), overrides=MappingProxyType(kept), optional=frozenset(optional)
    )
