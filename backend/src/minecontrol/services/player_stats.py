"""Players' statistics, as Minecraft writes them (ADR 0033).

One file per player, ``<level-name>/stats/<uuid>.json``, written by Minecraft
about every 5 minutes and when the player leaves. Two formats:

- 1.13 and later: ``{"stats": {"minecraft:mined": {"minecraft:stone": 12}}}``;
- 1.7.2 to 1.12: flat keys (``"stat.mineBlock.minecraft.stone": 12``).

Both are brought to one shape: category -> statistic id -> value. Only files
named by a UUID are read, inside the server's folder; a broken or huge file is
skipped and counted, never fatal.
"""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from minecontrol.core.paths import UnsafePathError, resolve_within
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties

MAX_FILE_BYTES = 5 * 1024 * 1024
USERCACHE_FILE = "usercache.json"
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

MINED = "minecraft:mined"
CRAFTED = "minecraft:crafted"
USED = "minecraft:used"
BROKEN = "minecraft:broken"
PICKED_UP = "minecraft:picked_up"
DROPPED = "minecraft:dropped"
KILLED = "minecraft:killed"
KILLED_BY = "minecraft:killed_by"
CUSTOM = "minecraft:custom"

# Before 1.13: "stat.<kind>.<id>" -> category.
_OLD_PREFIXES = {
    "stat.mineBlock.": MINED,
    "stat.craftItem.": CRAFTED,
    "stat.useItem.": USED,
    "stat.breakItem.": BROKEN,
    "stat.pickup.": PICKED_UP,
    "stat.drop.": DROPPED,
    "stat.killEntity.": KILLED,
    "stat.entityKilledBy.": KILLED_BY,
}
_DIAMONDS = ("minecraft:diamond_ore", "minecraft:deepslate_diamond_ore")

Stats = dict[str, dict[str, int]]


@dataclass(frozen=True)
class PlayerFile:
    uuid: str
    name: str
    last_seen: datetime
    stats: Stats


@dataclass(frozen=True)
class StatsRead:
    players: list[PlayerFile]
    skipped: int  # broken or too large


@dataclass(frozen=True)
class Summary:
    play_ticks: int
    deaths: int
    mobs_killed: int
    blocks_mined: int
    distance_cm: int
    diamonds: int


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _old_id(raw: str) -> str:
    """``minecraft.stone`` -> ``minecraft:stone``; ``Zombie`` -> ``minecraft:zombie``."""
    if "." in raw:
        namespace, _, path = raw.partition(".")
        return f"{namespace}:{path}"
    return f"minecraft:{_snake(raw)}"


def normalize(document: dict[str, Any]) -> Stats:
    """Both formats as category -> id -> value (integers only)."""
    stats: Stats = {}
    modern = document.get("stats")
    if isinstance(modern, dict):
        for category, values in modern.items():
            if isinstance(category, str) and isinstance(values, dict):
                kept = {
                    key: value
                    for key, value in values.items()
                    if isinstance(key, str)
                    and isinstance(value, int)
                    and not isinstance(value, bool)
                }
                if kept:
                    stats[category] = kept
        return stats
    for key, value in document.items():
        if not isinstance(value, int) or isinstance(value, bool) or not key.startswith("stat."):
            continue  # achievements and anything else
        prefix = next((prefix for prefix in _OLD_PREFIXES if key.startswith(prefix)), None)
        if prefix is not None:
            category, stat_id = _OLD_PREFIXES[prefix], _old_id(key[len(prefix) :])
        else:
            category, stat_id = CUSTOM, f"minecraft:{_snake(key.removeprefix('stat.'))}"
        stats.setdefault(category, {})[stat_id] = value
    return stats


def _stats_dir(server_dir: Path) -> Path | None:
    level = read_properties(server_dir / PROPERTIES_FILE).get("level-name", "") or "world"
    try:
        folder = resolve_within(server_dir, f"{level}/stats")
    except UnsafePathError:
        return None
    return folder if folder.is_dir() else None


def _stat_files(server_dir: Path) -> list[Path]:
    folder = _stats_dir(server_dir)
    if folder is None:
        return []
    return sorted(
        path
        for path in folder.iterdir()
        if path.suffix == ".json" and _UUID.match(path.stem) and path.is_file()
    )


def _names(server_dir: Path) -> dict[str, str]:
    try:
        entries = json.loads((server_dir / USERCACHE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(entries, list):
        return {}
    return {
        entry["uuid"]: entry["name"]
        for entry in entries
        if isinstance(entry, dict)
        and isinstance(entry.get("uuid"), str)
        and isinstance(entry.get("name"), str)
    }


def stats_mtime(server_dir: Path) -> dict[str, float]:
    """uuid -> last modification of its file: what changed since a snapshot."""
    times: dict[str, float] = {}
    for path in _stat_files(server_dir):
        try:
            times[path.stem] = path.stat().st_mtime
        except OSError:
            continue
    return times


def read_stats(server_dir: Path) -> StatsRead:
    names = _names(server_dir)
    players: list[PlayerFile] = []
    skipped = 0
    for path in _stat_files(server_dir):
        try:
            info = path.stat()
            if info.st_size > MAX_FILE_BYTES:
                raise ValueError("too large")
            document = json.loads(path.read_bytes())
            if not isinstance(document, dict):
                raise ValueError("not an object")
        except (OSError, ValueError):
            skipped += 1
            continue
        uuid = path.stem
        players.append(
            PlayerFile(
                uuid=uuid,
                name=names.get(uuid, uuid[:8]),
                last_seen=datetime.fromtimestamp(info.st_mtime, UTC),
                stats=normalize(document),
            )
        )
    return StatsRead(players, skipped)


def summarize(stats: Stats) -> Summary:
    custom = stats.get(CUSTOM, {})
    play = custom.get("minecraft:play_time", custom.get("minecraft:play_one_minute", 0))
    mined = stats.get(MINED, {})
    return Summary(
        play_ticks=play,
        deaths=custom.get("minecraft:deaths", 0),
        mobs_killed=sum(stats.get(KILLED, {}).values()),
        blocks_mined=sum(mined.values()),
        distance_cm=sum(value for key, value in custom.items() if key.endswith("_one_cm")),
        diamonds=sum(mined.get(key, 0) for key in _DIAMONDS),
    )


def file_count(server_dir: Path) -> int:
    """Statistics files present (readable or not)."""
    return len(_stat_files(server_dir))
