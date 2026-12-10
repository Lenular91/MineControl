"""``server.properties`` and ``eula.txt`` of a server folder.

MineControl owns a few keys (port, players, game mode, difficulty, MOTD) and
leaves every other line as it is, so settings changed by hand survive.

The format works for every Minecraft version (checked on 1.12.2, 1.16.5 and
26.3): the file is pure ASCII with ``\\uXXXX`` escapes (older versions read it
as ISO-8859-1, newer ones as UTF-8), and the game mode and difficulty are
written as numbers (versions before 1.14 only read numbers; later versions
accept them and rewrite them as names).
"""

import os
import uuid
from collections.abc import Collection, Mapping
from pathlib import Path

from minecontrol.db.models import Difficulty, GameMode, Server
from minecontrol.db.types import utc_now
from minecontrol.services.downloads import rename_with_retry

PROPERTIES_FILE = "server.properties"
EULA_FILE = "eula.txt"
EULA_URL = "https://aka.ms/MinecraftEULA"

GAMEMODE_IDS: Mapping[GameMode, int] = {
    GameMode.SURVIVAL: 0,
    GameMode.CREATIVE: 1,
    GameMode.ADVENTURE: 2,
    GameMode.SPECTATOR: 3,
}
DIFFICULTY_IDS: Mapping[Difficulty, int] = {
    Difficulty.PEACEFUL: 0,
    Difficulty.EASY: 1,
    Difficulty.NORMAL: 2,
    Difficulty.HARD: 3,
}
_SPECIAL = {"\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t", "\f": "\\f"}
_UNESCAPED = {"n": "\n", "r": "\r", "t": "\t", "f": "\f"}


# An optimized server (ADR 0038): chunks saved without blocking the tick, and
# players see further. Written only where the file has no such key yet.
OPTIMIZED_PROPERTIES = {"sync-chunk-writes": "false", "view-distance": "12"}
MANAGED_KEYS = ("server-port", "max-players", "gamemode", "difficulty", "motd")
# Set at each start so that MineControl can reach the server (see processes.py).
MANAGEMENT_PREFIX = "management-server-"


def is_managed(key: str) -> bool:
    """Keys MineControl writes itself: never changed through the settings editor."""
    return key in MANAGED_KEYS or key.startswith(MANAGEMENT_PREFIX)


def managed_properties(server: Server) -> dict[str, str]:
    """The keys MineControl sets from the server's configuration."""
    return {
        "server-port": str(server.port),
        "max-players": str(server.max_players),
        "gamemode": str(GAMEMODE_IDS[server.gamemode]),
        "difficulty": str(DIFFICULTY_IDS[server.difficulty]),
        "motd": server.motd,
    }


def escape_value(value: str) -> str:
    """Java properties escaping, ASCII only."""
    escaped: list[str] = []
    for index, character in enumerate(value):
        if character in _SPECIAL:
            escaped.append(_SPECIAL[character])
        elif character in "=:#!" or (character == " " and index == 0):
            escaped.append("\\" + character)
        elif " " <= character <= "~":
            escaped.append(character)
        else:
            encoded = character.encode("utf-16-be")
            escaped.extend(
                f"\\u{int.from_bytes(encoded[i : i + 2]):04X}" for i in range(0, len(encoded), 2)
            )
    return "".join(escaped)


def _key(line: str) -> str | None:
    stripped = line.lstrip()
    if not stripped or stripped[0] in "#!":
        return None
    for index, character in enumerate(stripped):
        if character in "=: \t":
            return stripped[:index]
    return stripped


def _read_lines(path: Path) -> list[str]:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return []
    return _lines(raw)


def _lines(raw: bytes) -> list[str]:
    try:
        text = raw.decode("utf-8")  # written by recent versions
    except UnicodeDecodeError:
        text = raw.decode("latin-1")  # written by older versions
    return text.splitlines()


def _unescape(value: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(value):
        character = value[index]
        if character == "\\" and index + 1 < len(value):
            following = value[index + 1]
            if following == "u" and index + 6 <= len(value):
                try:
                    result.append(chr(int(value[index + 2 : index + 6], 16)))
                    index += 6
                    continue
                except ValueError:
                    pass
            result.append(_UNESCAPED.get(following, following))
            index += 2
            continue
        result.append(character)
        index += 1
    return "".join(result)


def read_entries(path: Path) -> list[tuple[str, str]]:
    """Key/value pairs in file order; a repeated key keeps its first place and
    its last value. Empty if the file is missing."""
    return _entries(_read_lines(path))


def parse_entries(raw: bytes) -> list[tuple[str, str]]:
    """:func:`read_entries` of a file's content (a modpack's server.properties)."""
    return _entries(_lines(raw))


def _entries(lines: list[str]) -> list[tuple[str, str]]:
    values: dict[str, str] = {}
    for line in lines:
        key = _key(line)
        if key is None:
            continue
        rest = line.lstrip()[len(key) :].lstrip(" \t")
        if rest[:1] in ("=", ":"):
            rest = rest[1:].lstrip(" \t")
        values[key] = _unescape(rest)
    return list(values.items())


def read_properties(path: Path) -> dict[str, str]:
    """Key/value pairs of a properties file (last one wins); empty if missing."""
    return dict(read_entries(path))


def add_missing_properties(directory: Path, values: Mapping[str, str]) -> None:
    """Set the ``values`` whose key is not in ``server.properties`` yet: a value
    the user chose stays."""
    present = read_properties(directory / PROPERTIES_FILE)
    missing = {key: value for key, value in values.items() if key not in present}
    if missing:
        update_properties(directory, missing)


def _write_atomically(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("w", encoding="ascii", newline="\n") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        rename_with_retry(temporary, path, replace=True)
    finally:
        temporary.unlink(missing_ok=True)


def update_properties(
    directory: Path, values: Mapping[str, str], *, remove: Collection[str] = ()
) -> None:
    """Set ``values`` and delete the ``remove`` keys in ``server.properties``,
    keeping every other line."""
    path = directory / PROPERTIES_FILE
    pending = dict(values)
    lines: list[str] = []
    for line in _read_lines(path):
        key = _key(line)
        if key is not None and key in remove:
            continue
        if key in pending:
            lines.append(f"{key}={escape_value(pending.pop(key))}")
        elif key in values:
            continue  # duplicate of a key already written
        else:
            # Lines kept as read: re-escape anything non-ASCII so the file stays ASCII.
            lines.append("".join(c if c < "\x80" else escape_value(c) for c in line))
    if not lines:
        lines.append("#Minecraft server properties (managed by MineControl)")
    lines.extend(f"{key}={escape_value(value)}" for key, value in pending.items())
    _write_atomically(path, "\n".join(lines) + "\n")


def write_eula(directory: Path) -> None:
    """Record the user's explicit acceptance; never called without it."""
    _write_atomically(
        directory / EULA_FILE,
        f"#By changing the setting below to TRUE you are indicating your agreement to our EULA "
        f"({EULA_URL}).\n"
        f"#Accepted by the user in MineControl on {utc_now().isoformat()}\n"
        "eula=true\n",
    )
