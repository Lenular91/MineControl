"""Mods described in TOML: NeoForge's (ADR 0026) and Forge's (ADR 0027).

What a jar of ``mods/`` says about itself; listing, enabling, disabling and
deleting are the plugins' own code (``PluginManager``), as for Fabric's mods.

- NeoForge reads ``META-INF/neoforge.mods.toml`` and, for Minecraft 1.20.2 to
  1.20.4, ``META-INF/mods.toml``. Forge reads ``META-INF/mods.toml`` only.
  The same ``mods.toml`` may be either's: it belongs to the other loader when
  it depends on that one and not on this one. TOML is read with the standard
  library, at most 256 KiB; the jar is never run nor extracted.
- The first ``[[mods]]`` entry is the mod; any other one, and the mods its
  jar carries (``META-INF/jarjar/metadata.json``, read in memory, one level,
  32 MiB each), count as provided by it.
- ``[[dependencies.<id>]]``: ``type = "required"`` (the default; older files
  say ``mandatory = true``) is a dependency, ``optional`` a soft one; a
  dependency for the players' side only (``side = "CLIENT"``) is not checked.
- ``version = "${file.jarVersion}"`` is the jar's ``Implementation-Version``.
- The descriptor does not say reliably whether a mod is for the players'
  game only: that comes from Modrinth (``players_of``), never guessed here.
- A jar for another loader (Fabric, Quilt, or the other of the two) is told
  apart: the server ignores it.
"""

import io
import json
import tomllib
import zipfile
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from minecontrol.services.mods import MAX_NESTED, MAX_NESTED_BYTES
from minecontrol.services.plugins import (
    JAR_SUFFIX,
    MAX_DESCRIPTOR_BYTES,
    PluginInfo,
    PluginProblem,
)

NEOFORGE_DESCRIPTOR = "META-INF/neoforge.mods.toml"
MODS_TOML = "META-INF/mods.toml"  # Forge's, and NeoForge's for 20.2 to 20.4
JARJAR_METADATA = "META-INF/jarjar/metadata.json"
MANIFEST = "META-INF/MANIFEST.MF"
OTHER_LOADERS = ("fabric.mod.json", "quilt.mod.json")


@dataclass(frozen=True, slots=True)
class TomlLoader:
    """A loader whose mods describe themselves in TOML: NeoForge or Forge."""

    own: str  # the dependency id of the loader itself: neoforge, forge
    other: str  # the other one's
    descriptors: tuple[str, ...]  # read in this order
    foreign: tuple[str, ...]  # descriptors only another loader reads

    @property
    def built_in(self) -> frozenset[str]:
        """Dependencies the server itself provides: the game, the loader, Java."""
        return frozenset({"minecraft", self.own, "fml", "javafml", "java"})


NEOFORGE = TomlLoader("neoforge", "forge", (NEOFORGE_DESCRIPTOR, MODS_TOML), OTHER_LOADERS)
FORGE = TomlLoader("forge", "neoforge", (MODS_TOML,), (NEOFORGE_DESCRIPTOR, *OTHER_LOADERS))
_JAR_VERSION = "${file.jarVersion}"
_MAX_TEXT = 500
_MAX_LIST = 50
_MAX_MANIFEST_BYTES = 64 * 1024


def _text(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()[:_MAX_TEXT]
    return None


def _read_limited(archive: zipfile.ZipFile, name: str, limit: int) -> bytes | None:
    entry = archive.NameToInfo.get(name)
    if entry is None or entry.file_size > limit:
        return None
    with archive.open(entry) as file:
        raw = file.read(limit + 1)
    return raw if len(raw) <= limit else None


def _mods(data: dict[str, Any]) -> list[dict[str, Any]]:
    mods = data.get("mods")
    if not isinstance(mods, list):
        return []
    return [mod for mod in mods[:_MAX_LIST] if isinstance(mod, dict) and _text(mod.get("modId"))]


def _dependency_ids(data: dict[str, Any], mod_ids: list[str]) -> list[str]:
    dependencies = data.get("dependencies")
    if not isinstance(dependencies, dict):
        return []
    found: list[str] = []
    for mod_id in mod_ids:
        entries = dependencies.get(mod_id)
        if isinstance(entries, list):
            found += [
                text
                for entry in entries[:_MAX_LIST]
                if isinstance(entry, dict) and (text := _text(entry.get("modId")))
            ]
    return found


def _for_the_other(loader: TomlLoader, data: dict[str, Any], mod_ids: list[str]) -> bool:
    """A ``mods.toml`` made for the other loader: it needs it, not this one."""
    ids = {dependency.casefold() for dependency in _dependency_ids(data, mod_ids)}
    return loader.other in ids and loader.own not in ids


def _descriptor(
    archive: zipfile.ZipFile, loader: TomlLoader
) -> tuple[dict[str, Any] | None, PluginProblem | None]:
    names = archive.NameToInfo
    name = next((name for name in loader.descriptors if name in names), None)
    if name is None:
        if any(other in names for other in loader.foreign):
            return None, PluginProblem.OTHER_LOADER
        return None, PluginProblem.NO_DESCRIPTOR
    raw = _read_limited(archive, name, MAX_DESCRIPTOR_BYTES)
    if raw is None:
        return None, PluginProblem.INVALID_DESCRIPTOR
    try:
        data = tomllib.loads(raw.decode("utf-8-sig", errors="replace"))
    except tomllib.TOMLDecodeError:
        return None, PluginProblem.INVALID_DESCRIPTOR
    mods = _mods(data)
    if not mods:
        return None, PluginProblem.INVALID_DESCRIPTOR
    if name == MODS_TOML and _for_the_other(loader, data, [str(mod["modId"]) for mod in mods]):
        return None, PluginProblem.OTHER_LOADER
    return data, None


def _dependencies(data: dict[str, Any], mod_ids: list[str]) -> tuple[list[str], list[str]]:
    """Required and optional dependencies the server checks (not the players' side)."""
    dependencies = data.get("dependencies")
    required: list[str] = []
    optional: list[str] = []
    if not isinstance(dependencies, dict):
        return required, optional
    for mod_id in mod_ids:
        entries = dependencies.get(mod_id)
        if not isinstance(entries, list):
            continue
        for entry in entries[:_MAX_LIST]:
            if not isinstance(entry, dict) or (dependency := _text(entry.get("modId"))) is None:
                continue
            if str(entry.get("side", "BOTH")).upper() == "CLIENT":
                continue
            kind = str(entry.get("type", "")).lower()
            mandatory = entry.get("mandatory")
            if kind == "required" or (not kind and mandatory is not False):
                required.append(dependency)
            elif kind == "optional" or (not kind and mandatory is False):
                optional.append(dependency)
    return required, optional


def _jar_version(archive: zipfile.ZipFile) -> str | None:
    raw = _read_limited(archive, MANIFEST, _MAX_MANIFEST_BYTES)
    if raw is None:
        return None
    for line in raw.decode("utf-8", errors="replace").splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "Implementation-Version":
            return _text(value)
    return None


def _nested_ids(archive: zipfile.ZipFile, loader: TomlLoader) -> list[str]:
    """Ids of the mods carried inside the jar (jar-in-jar)."""
    raw = _read_limited(archive, JARJAR_METADATA, MAX_DESCRIPTOR_BYTES)
    if raw is None:
        return []
    try:
        metadata = json.loads(raw.decode("utf-8-sig", errors="replace"))
    except ValueError:
        return []
    jars = metadata.get("jars") if isinstance(metadata, dict) else None
    if not isinstance(jars, list):
        return []
    ids: list[str] = []
    for item in jars[:MAX_NESTED]:
        path = _text(item.get("path")) if isinstance(item, dict) else None
        entry = archive.NameToInfo.get(path) if path else None
        if entry is None or entry.file_size > MAX_NESTED_BYTES:
            continue
        try:
            with archive.open(entry) as file:
                nested = zipfile.ZipFile(io.BytesIO(file.read(MAX_NESTED_BYTES + 1)))
            with nested:
                data, _ = _descriptor(nested, loader)
        except (zipfile.BadZipFile, EOFError, NotImplementedError, RuntimeError, ValueError):
            continue
        if data is not None:
            ids += [str(mod["modId"]) for mod in _mods(data)]
    return ids


def read_toml_mod(path: Path, loader: TomlLoader) -> PluginInfo:
    stat = path.stat()
    info = PluginInfo(
        file_name=path.name,
        enabled=path.name.casefold().endswith(JAR_SUFFIX),
        size=stat.st_size,
        modified=datetime.fromtimestamp(stat.st_mtime, UTC),
    )
    try:
        with zipfile.ZipFile(path) as archive:
            data, problem = _descriptor(archive, loader)
            if data is None:
                return replace(info, problem=problem)
            mods = _mods(data)
            main = mods[0]
            version = _text(main.get("version"))
            if version == _JAR_VERSION:
                version = _jar_version(archive)
            nested = _nested_ids(archive, loader)
    except (zipfile.BadZipFile, EOFError, NotImplementedError):
        return replace(info, problem=PluginProblem.INVALID_JAR)
    except (zipfile.LargeZipFile, RuntimeError, ValueError):
        return replace(info, problem=PluginProblem.INVALID_DESCRIPTOR)
    mod_ids = [str(mod["modId"])[:_MAX_TEXT] for mod in mods]
    required, optional = _dependencies(data, mod_ids)
    authors = _text(main.get("authors"))
    return replace(
        info,
        mod_id=mod_ids[0],
        name=_text(main.get("displayName")) or mod_ids[0],
        version=version,
        description=_text(main.get("description")),
        authors=[authors] if authors else [],
        website=_text(main.get("displayURL")) or _text(data.get("issueTrackerURL")),
        depend=required,
        soft_depend=optional,
        provides=mod_ids[1:] + nested,
    )
