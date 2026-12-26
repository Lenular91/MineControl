"""Fallen Kingdom: the kills and deaths of a game (ADR 0068).

The plugin keeps them in its save file, written every 5 minutes and when the
server stops, then erases them with the game. It also prints every death in the
console, at once. So the scores of a running game are those of its last save,
plus the deaths heard since, counted by the plugin's own rules.

Once a game was stopped, the plugin only saves when the server stops. The next
game then starts from its launch: the teams it was sent, and every death heard.

A captured chest room is only known from the save: the console never tells it.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime

import yaml

from minecontrol.services.fk_commands import COLOR_CODES
from minecontrol.services.fk_console import PLAYING, FkFall, saved_game

_PLAYER = re.compile(r"[A-Za-z0-9_]{1,16}")
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_MAX_NAME = 32
_MAX_COUNT = 1_000_000
_TIED_NAMES = 3


@dataclass(frozen=True)
class PlayerScore:
    name: str
    kills: int = 0
    deaths: int = 0


@dataclass(frozen=True)
class TeamScore:
    name: str
    color: str | None  # « #rrggbb », the team's colour in game
    captured: bool | None  # its chest room was captured; None: the plugin has not saved it
    players: tuple[PlayerScore, ...]

    @property
    def kills(self) -> int:
        return sum(player.kills for player in self.players)


@dataclass(frozen=True)
class Scores:
    saved_at: datetime  # the save they start from, or the launch without any
    day: int | None
    teams: tuple[TeamScore, ...]
    outsiders: frozenset[str] = frozenset()  # known players without a team, casefolded
    saved: bool = True


def _section(data: object, *path: str) -> dict[object, object]:
    for name in path:
        data = data.get(name) if isinstance(data, dict) else None
    return data if isinstance(data, dict) else {}


def _count(value: object) -> int:
    return value if type(value) is int and 0 <= value <= _MAX_COUNT else 0


def _is_player(value: object) -> bool:
    return isinstance(value, str) and _PLAYER.fullmatch(value) is not None


def read_scores(text: str, at: datetime) -> Scores | None:
    """The teams and counters of the running game in save.yml; None when no game
    runs or when its teams cannot be read."""
    try:
        data = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError, ValueError):
        return None
    saved = saved_game(data, at)
    if saved is None or saved.phase not in PLAYING:
        return None
    known = {
        name.casefold(): player if isinstance(player, dict) else {}
        for name, player in _section(data, "PlayerManager", "Players").items()
        if isinstance(name, str) and _is_player(name)
    }
    teams = []
    placed: set[str] = set()
    for name, team in _section(data, "FkPI", "TeamManager").items():
        if not isinstance(name, str) or not 0 < len(name) <= _MAX_NAME or not name.isprintable():
            continue
        members = team.get("Members") if isinstance(team, dict) else None
        if not isinstance(team, dict) or not isinstance(members, list):
            continue  # a setting of the plugin, next to its teams
        players = []
        for member in members:
            if not _is_player(member) or member.casefold() in placed:
                continue
            placed.add(member.casefold())
            counters = known.get(member.casefold(), {})
            players.append(
                PlayerScore(member, _count(counters.get("Kills")), _count(counters.get("Deaths")))
            )
        if not players:
            continue
        color = team.get("Color")
        teams.append(
            TeamScore(
                name,
                color if isinstance(color, str) and _COLOR.fullmatch(color) else None,
                _section(team, "Base", "Nexus").get("state") == "CAPTURED",
                tuple(players),
            )
        )
    if not teams:
        return None
    return Scores(at, saved.day, tuple(teams), frozenset(known) - placed)


def after(scores: Scores, falls: Iterable[FkFall]) -> Scores:
    """The scores with the deaths heard since the save, counted as the plugin does:
    a kill for a killer who has a team, whoever the victim; no death for a player
    killed by someone without a team."""
    counts = {
        player.name.casefold(): [player.kills, player.deaths]
        for team in scores.teams
        for player in team.players
    }
    for fall in falls:
        if fall.at <= scores.saved_at:
            continue
        victim = fall.victim.casefold()
        killer = fall.killer.casefold() if fall.killer else None
        if killer in counts and killer != victim:
            counts[killer][0] += 1
        if victim in counts and killer not in scores.outsiders:
            counts[victim][1] += 1
    return replace(
        scores,
        teams=tuple(
            replace(
                team,
                players=tuple(
                    PlayerScore(p.name, *counts[p.name.casefold()]) for p in team.players
                ),
            )
            for team in scores.teams
        ),
    )


def unsaved(
    launched: datetime,
    teams: Iterable[tuple[str, str, Sequence[str]]],
    others: Iterable[str],
    falls: Iterable[FkFall],
) -> Scores | None:
    """A game the plugin has not saved: the teams it was launched with (name, colour,
    players), then the deaths heard since. None before the first one."""
    playing = tuple(
        TeamScore(name, COLOR_CODES.get(color), None, tuple(PlayerScore(p) for p in players))
        for name, color, players in teams
        if players
    )
    placed = {player.name.casefold() for team in playing for player in team.players}
    outsiders = frozenset(name.casefold() for name in others) - placed
    scores = after(Scores(launched, None, playing, outsiders, saved=False), falls)
    told = any(p.kills or p.deaths for team in scores.teams for p in team.players)
    return scores if told else None


def standing(teams: Sequence[TeamScore]) -> str | None:
    """The only team whose chest room was not captured, once all the others are."""
    if any(team.captured is None for team in teams):
        return None
    left = [team.name for team in teams if not team.captured]
    return left[0] if len(left) == 1 and len(teams) > 1 else None


def _kills(count: int) -> str:
    return f"{count} kill" + ("s" if count > 1 else "")


def announcement(teams: Sequence[TeamScore], winner: str | None) -> list[str]:
    """What the players read in the chat, a line at a time."""
    lines = [
        f"Partie terminée : victoire de l'équipe {winner} !" if winner else "Partie terminée !"
    ]
    players = [player for team in teams for player in team.players]
    best = max((player.kills for player in players), default=0)
    if best == 0:
        return lines
    names = [player.name for player in players if player.kills == best]
    if len(names) == 1:
        lines.append(f"Meilleur tueur : {names[0]} ({_kills(best)}).")
    elif len(names) <= _TIED_NAMES:
        tied = f"{', '.join(names[:-1])} et {names[-1]}"
        lines.append(f"Meilleurs tueurs : {tied} ({_kills(best)}).")
    else:
        lines.append(f"Meilleurs tueurs : {len(names)} joueurs à égalité ({_kills(best)}).")
    lines.append("Kills par équipe : " + ", ".join(f"{t.name} {t.kills}" for t in teams) + ".")
    return lines
