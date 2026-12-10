"""Pre-generation of a server's world with Chunky (ADR 0039).

Chunky (a server-side mod or plugin, optional for players) generates the
chunks around the spawn ahead of time, so that players never wait for the
server to create the land they walk into. MineControl drives it through the
server's console with commands it builds itself, and reads its progress from
the lines Chunky prints.
"""

import re
from dataclasses import dataclass

from minecontrol.db.models import ServerSoftware
from minecontrol.services.performance_mods import CHUNKY

RADII = (1000, 2000, 3000, 5000)  # blocks around the spawn
DEFAULT_RADIUS = 2000
BYTES_PER_CHUNK = 8 * 1024  # a generated chunk on disk, roughly

# "[...]: [Chunky] Task running for minecraft:overworld. Processed: 1,234 chunks (12.34%), ..."
# Only the server's own line: a chat message ("<Bob> [Chunky] ...") does not match.
_PROGRESS = re.compile(
    r"^(?:\[[^\]]*\] ?)*(?:: )?\[Chunky\] Task (?P<kind>running|finished) for \S+\. "
    r"Processed: (?P<chunks>[\d,]+) chunks \((?P<percent>[\d.]+)%\)"
)


@dataclass(frozen=True, slots=True)
class ChunkyProgress:
    chunks: int
    percent: float
    finished: bool


def parse_chunky(line: str) -> ChunkyProgress | None:
    match = _PROGRESS.match(line.strip())
    if match is None:
        return None
    return ChunkyProgress(
        chunks=int(match["chunks"].replace(",", "")),
        percent=float(match["percent"]),
        finished=match["kind"] == "finished",
    )


def estimated_bytes(radius_blocks: int) -> int:
    """Disk space of a square of chunks ``radius_blocks`` around the spawn."""
    side = 2 * radius_blocks // 16 + 1
    return side * side * BYTES_PER_CHUNK


def pregen_available(software: ServerSoftware) -> bool:
    """Chunky needs a loader or Paper: never on plain Vanilla."""
    return software in CHUNKY.loaders
