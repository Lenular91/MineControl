"""French names of statistics, from the game's own translation (ADR 0033).

- Minecraft: ``minecraft/lang/fr_fr.json`` of the server's version, found in
  its asset index (sha1 published in the version document) and downloaded
  from ``resources.download.minecraft.net`` by its sha1, then cached.
- Mods: ``assets/<namespace>/lang/fr_fr.json`` (else ``en_us.json``) inside
  the jars of the server's ``mods`` folder, read without extracting them.

Versions before 1.13 ship ``.lang`` files instead: no translation, and the
names come from the ids, as when the download fails. The page never waits:
the files load in the background and ``names`` answers None meanwhile.
"""

import json
import logging
import threading
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from minecontrol.services.catalog import AssetIndex
from minecontrol.services.player_stats import CUSTOM, KILLED, KILLED_BY, MINED
from minecontrol.services.remote import RemoteJson

logger = logging.getLogger(__name__)

LANG_OBJECT = "minecraft/lang/fr_fr.json"
RESOURCES_URL = "https://resources.download.minecraft.net"
MAX_ENTRY_BYTES = 2 * 1024 * 1024
MODS_DIR = "mods"


def _in_thread(action: Callable[[], None]) -> None:
    threading.Thread(target=action, name="minecontrol-stat-names", daemon=True).start()


def readable(stat_id: str) -> str:
    """``minecraft:deepslate_diamond_ore`` -> ``Deepslate diamond ore``."""
    text = stat_id.rpartition(":")[2].replace("_", " ").replace(".", " ").strip()
    return text[:1].upper() + text[1:] if text else stat_id


def _keys(category: str, stat_id: str) -> list[str]:
    namespace, _, path = stat_id.rpartition(":")
    namespace = namespace or "minecraft"
    if category == CUSTOM:
        return [f"stat.{namespace}.{path}"]
    if category in (KILLED, KILLED_BY):
        return [f"entity.{namespace}.{path}"]
    block, item = f"block.{namespace}.{path}", f"item.{namespace}.{path}"
    return [block, item] if category == MINED else [item, block]


class Translations:
    def __init__(self, texts: dict[str, str]) -> None:
        self.texts = texts

    def label(self, category: str, stat_id: str) -> tuple[str, bool]:
        """(name, translated); a readable form of the id without translation."""
        for key in _keys(category, stat_id):
            text = self.texts.get(key)
            if text:
                return text, True
        return readable(stat_id), False


def _strings(data: Any) -> dict[str, str]:
    if not isinstance(data, dict):
        return {}
    return {key: value for key, value in data.items() if isinstance(value, str)}


def mod_translations(server_dir: Path) -> dict[str, str]:
    """Translations inside the jars of ``mods``: French first, else English."""
    texts: dict[str, str] = {}
    folder = server_dir / MODS_DIR
    if not folder.is_dir():
        return texts
    for jar in sorted(folder.glob("*.jar")):
        try:
            with zipfile.ZipFile(jar) as archive:
                entries = {info.filename: info for info in archive.infolist()}
                for name, info in entries.items():
                    if not name.startswith("assets/") or not name.endswith("/lang/en_us.json"):
                        continue
                    french = entries.get(name.removesuffix("en_us.json") + "fr_fr.json")
                    chosen = french or info
                    if chosen.file_size > MAX_ENTRY_BYTES:
                        continue
                    try:
                        data = json.loads(archive.read(chosen).decode("utf-8-sig"))
                    except (ValueError, UnicodeDecodeError):
                        continue  # some mods write comments: skipped
                    for key, value in _strings(data).items():
                        texts.setdefault(key, value)
        except (OSError, zipfile.BadZipFile):
            continue
    return texts


class StatNames:
    def __init__(
        self,
        remote: RemoteJson,
        asset_index: Callable[[str], AssetIndex | None],
        *,
        run: Callable[[Callable[[], None]], None] = _in_thread,
    ) -> None:
        self.remote = remote
        self.asset_index = asset_index
        self.run = run
        self._lock = threading.Lock()
        self._vanilla: dict[str, dict[str, str]] = {}  # version -> texts
        self._loading: set[str] = set()
        self._mods: dict[Path, tuple[tuple[tuple[str, float], ...], dict[str, str]]] = {}

    def names(self, server_dir: Path, version_id: str) -> Translations | None:
        """The names for a server, or None while the game's translation loads."""
        with self._lock:
            vanilla = self._vanilla.get(version_id)
            start = vanilla is None and version_id not in self._loading
            if start:
                self._loading.add(version_id)
        if vanilla is None:
            if start:  # outside the lock: the loader takes it when done
                self.run(lambda: self._load(version_id))
            return None
        texts = dict(vanilla)
        for key, value in self._mod_texts(server_dir).items():
            texts.setdefault(key, value)
        return Translations(texts)

    def _load(self, version_id: str) -> None:
        texts: dict[str, str] = {}
        try:
            texts = self._download(version_id)
        except Exception as exc:  # offline, unexpected index: readable ids instead
            logger.warning("No French names for Minecraft %s: %s", version_id, exc)
        with self._lock:
            self._vanilla[version_id] = texts
            self._loading.discard(version_id)

    def _download(self, version_id: str) -> dict[str, str]:
        index = self.asset_index(version_id)
        if index is None:
            return {}
        objects = self.remote.get(
            f"mojang-assets-{index.sha1}", index.url, max_age=None, sha1=index.sha1
        ).data.get("objects", {})
        entry = objects.get(LANG_OBJECT) if isinstance(objects, dict) else None
        if not isinstance(entry, dict) or not isinstance(entry.get("hash"), str):
            return {}  # before 1.13: .lang files only
        digest: str = entry["hash"]
        url = f"{RESOURCES_URL}/{digest[:2]}/{digest}"
        return _strings(
            self.remote.get(f"mojang-lang-{digest}", url, max_age=None, sha1=digest).data
        )

    def _mod_texts(self, server_dir: Path) -> dict[str, str]:
        folder = server_dir / MODS_DIR
        try:
            signature = tuple(
                sorted((jar.name, jar.stat().st_mtime) for jar in folder.glob("*.jar"))
            )
        except OSError:
            signature = ()
        with self._lock:
            cached = self._mods.get(server_dir)
            if cached is not None and cached[0] == signature:
                return cached[1]
        texts = mod_translations(server_dir) if signature else {}
        with self._lock:
            self._mods[server_dir] = (signature, texts)
        return texts
