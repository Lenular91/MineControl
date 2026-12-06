"""Mods of a Fabric server: what a jar of ``mods/`` says about itself (ADR 0024).

Listing, enabling, disabling and deleting are the plugins' own code
(``PluginManager`` with ``FABRIC_MODS``): a mod is a ``.jar`` directly in
``mods/``, disabled as ``<name>.jar.disabled``.

- A mod describes itself in ``fabric.mod.json``: id, name, version, authors,
  dependencies, environment. The jar is never run nor extracted: only that
  entry is read, at most 256 KiB, as JSON.
- Mods often carry other mods inside them (``jars``, "jar-in-jar"): Fabric API
  is one jar holding dozens of modules. Their ids count as provided, so a mod
  needing one module of Fabric API is not reported as missing it. Each nested
  jar is read in memory (at most 32 MiB), one level deep.
- ``environment: client``: a mod for the players' game, which a server does
  not load; ``environment: server``: nothing for the players.
- What players need of each installed mod (``players_of``): ``server`` in its
  own descriptor, otherwise Modrinth's sides for the mods installed from it,
  read in one request; nothing when unknown.
- A jar made for Forge, NeoForge or Quilt is told apart: Fabric ignores it.
"""

import io
import json
import zipfile
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import IO

from minecontrol.db.models import PluginSource, ServerSoftware
from minecontrol.services.errors import ServiceError
from minecontrol.services.plugin_catalog import PlayersSide, PluginCatalog
from minecontrol.services.plugins import (
    JAR_SUFFIX,
    MAX_DESCRIPTOR_BYTES,
    AddonKind,
    PluginInfo,
    PluginProblem,
    PluginsView,
)

MODS_DIR = "mods"
DESCRIPTOR = "fabric.mod.json"
OTHER_LOADERS = ("META-INF/mods.toml", "META-INF/neoforge.mods.toml", "quilt.mod.json")
MAX_NESTED_BYTES = 32 * 1024 * 1024
MAX_NESTED = 200
# Dependencies the server itself provides: the game, the loader, Java, and
# MixinExtras, shipped with the loader since 0.15.
BUILT_IN = frozenset({"minecraft", "fabricloader", "fabric-loader", "java", "mixinextras"})
_MAX_TEXT = 500
_MAX_LIST = 50


def _text(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()[:_MAX_TEXT]
    return None


def _ids(value: object) -> list[str]:
    """``depends``-style maps (id -> version range), or lists of ids."""
    if isinstance(value, dict):
        value = list(value)
    if not isinstance(value, list):
        return []
    return [text for item in value[:_MAX_LIST] if (text := _text(item)) is not None]


def _authors(value: object) -> list[str]:
    """Strings, or ``{"name": …}`` objects."""
    if not isinstance(value, list):
        return []
    authors: list[str] = []
    for item in value[:_MAX_LIST]:
        name = _text(item.get("name")) if isinstance(item, dict) else _text(item)
        if name is not None:
            authors.append(name)
    return authors


def _descriptor(archive: zipfile.ZipFile) -> tuple[dict[str, object] | None, PluginProblem | None]:
    entry = archive.NameToInfo.get(DESCRIPTOR)
    if entry is None:
        if any(name in archive.NameToInfo for name in OTHER_LOADERS):
            return None, PluginProblem.OTHER_LOADER
        return None, PluginProblem.NO_DESCRIPTOR
    if entry.file_size > MAX_DESCRIPTOR_BYTES:
        return None, PluginProblem.INVALID_DESCRIPTOR
    with archive.open(entry) as file:
        raw = file.read(MAX_DESCRIPTOR_BYTES + 1)
    if len(raw) > MAX_DESCRIPTOR_BYTES:
        return None, PluginProblem.INVALID_DESCRIPTOR
    try:
        # strict=False: control characters in strings, which Fabric tolerates.
        data = json.loads(raw.decode("utf-8-sig", errors="replace"), strict=False)
    except ValueError:
        return None, PluginProblem.INVALID_DESCRIPTOR
    if not isinstance(data, dict) or _text(data.get("id")) is None:
        return None, PluginProblem.INVALID_DESCRIPTOR
    return data, None


def _nested_ids(archive: zipfile.ZipFile, descriptor: dict[str, object]) -> list[str]:
    """Ids of the mods carried inside the jar, and what they provide."""
    jars = descriptor.get("jars")
    if not isinstance(jars, list):
        return []
    ids: list[str] = []
    for item in jars[:MAX_NESTED]:
        name = _text(item.get("file")) if isinstance(item, dict) else None
        entry = archive.NameToInfo.get(name) if name else None
        if entry is None or entry.file_size > MAX_NESTED_BYTES:
            continue
        try:
            with archive.open(entry) as file:
                nested = _open(file)
            with nested:
                data, _ = _descriptor(nested)
        except (zipfile.BadZipFile, EOFError, NotImplementedError, RuntimeError, ValueError):
            continue
        if data is not None:
            ids.append(str(data["id"]))
            ids.extend(_ids(data.get("provides")))
    return ids


def _open(file: IO[bytes]) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(file.read(MAX_NESTED_BYTES + 1)))


def read_mod(path: Path) -> PluginInfo:
    stat = path.stat()
    info = PluginInfo(
        file_name=path.name,
        enabled=path.name.casefold().endswith(JAR_SUFFIX),
        size=stat.st_size,
        modified=datetime.fromtimestamp(stat.st_mtime, UTC),
    )
    try:
        with zipfile.ZipFile(path) as archive:
            descriptor, problem = _descriptor(archive)
            nested = _nested_ids(archive, descriptor) if descriptor is not None else []
    except (zipfile.BadZipFile, EOFError, NotImplementedError):
        return replace(info, problem=PluginProblem.INVALID_JAR)
    except (zipfile.LargeZipFile, RuntimeError, ValueError):
        return replace(info, problem=PluginProblem.INVALID_DESCRIPTOR)
    if descriptor is None:
        return replace(info, problem=problem)
    contact = descriptor.get("contact")
    mod_id = str(descriptor["id"])[:_MAX_TEXT]
    return replace(
        info,
        mod_id=mod_id,
        name=_text(descriptor.get("name")) or mod_id,
        version=_text(descriptor.get("version")),
        description=_text(descriptor.get("description")),
        authors=_authors(descriptor.get("authors")),
        website=_text(contact.get("homepage")) if isinstance(contact, dict) else None,
        depend=_ids(descriptor.get("depends")),
        soft_depend=_ids(descriptor.get("recommends")) + _ids(descriptor.get("suggests")),
        provides=_ids(descriptor.get("provides")) + nested,
        client_only=descriptor.get("environment") == "client",
        server_only=descriptor.get("environment") == "server",
    )


def players_of(
    view: PluginsView, catalog: PluginCatalog
) -> tuple[dict[str, PlayersSide], str | None]:
    """By file name, what players need of each mod; and why Modrinth could not say."""
    sides = {mod.file_name: PlayersSide.SERVER_ONLY for mod in view.plugins if mod.server_only}
    ids = {
        mod.origin.project_id
        for mod in view.plugins
        if mod.origin is not None and mod.origin.source is PluginSource.MODRINTH
    }
    try:
        found = catalog.players(ids)
    except ServiceError as exc:
        return sides, exc.code
    for mod in view.plugins:
        if mod.origin is not None and mod.origin.project_id in found:
            side = found[mod.origin.project_id]
            if side is not PlayersSide.UNKNOWN:
                sides.setdefault(mod.file_name, side)
    return sides, None


FABRIC_MODS = AddonKind(
    folder=MODS_DIR,
    software=ServerSoftware.FABRIC,
    noun="mod",
    read=read_mod,
    built_in=BUILT_IN,
    not_supported="mods_not_supported",
    not_a_file="not_a_mod",
    not_found="mod_not_found",
)
