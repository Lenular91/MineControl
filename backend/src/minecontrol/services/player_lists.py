"""The player lists Minecraft keeps in a server's folder (ADR 0017).

Read only: MineControl never writes these files; changes go through the
running server, which validates them and writes its own files.

- Minecraft 1.7.6+ keeps JSON files: ``whitelist.json``, ``ops.json``,
  ``banned-players.json``, ``banned-ips.json``;
- older versions keep text files: ``white-list.txt`` and ``ops.txt`` (one
  name per line), ``banned-players.txt`` and ``banned-ips.txt``
  (``name|created|source|expires|reason``, ``#`` comments).

The JSON file wins when both exist. A missing file is an empty list; a file
that cannot be read is reported, never guessed.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from minecontrol.core.paths import DataLayout, resolve_within
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties

MAX_LIST_BYTES = 5 * 1024 * 1024
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S %z"
_FOREVER = "forever"


@dataclass(frozen=True, slots=True)
class ListedPlayer:
    name: str
    uuid: str | None  # None in the old text files


@dataclass(frozen=True, slots=True)
class Operator:
    name: str
    uuid: str | None
    level: int | None  # 1 to 4; None in the old text files


@dataclass(frozen=True, slots=True)
class Ban:
    target: str  # a player name, or an IP address
    uuid: str | None
    reason: str | None
    source: str | None
    created: datetime | None
    expires: datetime | None  # None: forever


@dataclass(frozen=True, slots=True)
class PlayerLists:
    whitelist_enabled: bool
    whitelist: list[ListedPlayer] = field(default_factory=list)
    operators: list[Operator] = field(default_factory=list)
    banned_players: list[Ban] = field(default_factory=list)
    banned_ips: list[Ban] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)  # files that could not be read


class _UnreadableError(Exception):
    pass


def whitelist_empty(layout: DataLayout, server_id: str) -> bool | None:
    """Read only the allowlist for the friends card. Unknown is not empty."""
    try:
        folder = layout.server_dir(server_id)
        entries = _json(resolve_within(folder, "whitelist.json"))
        if entries is not None:
            if not entries:
                return True
            return False if any(_listed(entry) is not None for entry in entries) else None
        return not _text(resolve_within(folder, "white-list.txt"))
    except (_UnreadableError, OSError, ValueError):
        return None


def read_player_lists(directory: Path) -> PlayerLists:
    unreadable: list[str] = []

    def load(json_name: str, text_name: str, parse_json: Any, parse_text: Any) -> list[Any]:
        try:
            entries = _json(directory / json_name)
            if entries is not None:
                return [item for item in map(parse_json, entries) if item is not None]
            lines = _text(directory / text_name)
            if lines is not None:
                return [item for item in map(parse_text, lines) if item is not None]
        except _UnreadableError:
            unreadable.append(json_name if (directory / json_name).exists() else text_name)
        return []

    properties = read_properties(directory / PROPERTIES_FILE)
    return PlayerLists(
        whitelist_enabled=properties.get("white-list", "false").strip().lower() == "true",
        whitelist=load("whitelist.json", "white-list.txt", _listed, _listed_text),
        operators=load("ops.json", "ops.txt", _operator, _operator_text),
        banned_players=load("banned-players.json", "banned-players.txt", _ban("name"), _ban_text),
        banned_ips=load("banned-ips.json", "banned-ips.txt", _ban("ip"), _ban_text),
        unreadable=unreadable,
    )


# --------------------------------------------------------------------------- files


def _bytes(path: Path) -> bytes | None:
    try:
        if path.stat().st_size > MAX_LIST_BYTES:
            raise _UnreadableError
        return path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise _UnreadableError from exc


def _json(path: Path) -> list[Any] | None:
    data = _bytes(path)
    if data is None:
        return None
    try:
        entries = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _UnreadableError from exc
    if not isinstance(entries, list):
        raise _UnreadableError
    return entries


def _text(path: Path) -> list[str] | None:
    data = _bytes(path)
    if data is None:
        return None
    text = data.decode("utf-8", errors="replace")
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


# --------------------------------------------------------------------------- entries


def _string(entry: dict[str, Any], key: str) -> str | None:
    value = entry.get(key)
    return value if isinstance(value, str) and value else None


def _date(value: str | None) -> datetime | None:
    if not value or value == _FOREVER:
        return None
    try:
        return datetime.strptime(value, _DATE_FORMAT)
    except ValueError:
        return None


def _listed(entry: Any) -> ListedPlayer | None:
    if not isinstance(entry, dict) or (name := _string(entry, "name")) is None:
        return None
    return ListedPlayer(name, _string(entry, "uuid"))


def _listed_text(line: str) -> ListedPlayer:
    return ListedPlayer(line, None)


def _operator(entry: Any) -> Operator | None:
    if not isinstance(entry, dict) or (name := _string(entry, "name")) is None:
        return None
    level = entry.get("level")
    return Operator(name, _string(entry, "uuid"), level if type(level) is int else None)


def _operator_text(line: str) -> Operator:
    return Operator(line, None, None)


def _ban(key: str) -> Any:
    def parse(entry: Any) -> Ban | None:
        if not isinstance(entry, dict) or (target := _string(entry, key)) is None:
            return None
        return Ban(
            target=target,
            uuid=_string(entry, "uuid"),
            reason=_string(entry, "reason"),
            source=_string(entry, "source"),
            created=_date(_string(entry, "created")),
            expires=_date(_string(entry, "expires")),
        )

    return parse


def _ban_text(line: str) -> Ban | None:
    parts = line.split("|")
    if not parts[0]:
        return None
    parts += [""] * (5 - len(parts))
    return Ban(
        target=parts[0],
        uuid=None,
        reason=parts[4] or None,
        source=parts[2] or None,
        created=_date(parts[1]),
        expires=_date(parts[3]),
    )
