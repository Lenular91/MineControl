"""What MineControl writes on Discord (ADR 0075), in French like the interface."""

import re
from collections import Counter
from datetime import datetime
from typing import Any

from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.minigames import minigames_bundle
from minecontrol.services.minigames_evening import PlayedRound, standings

SHOWN = 10
_MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}
_CHERRY, _LANTERN, _NIGHT = 0xFF9ECF, 0xF5B971, 0x5B5478


def escape(name: str) -> str:
    """Discord would read « _Bob_ » as Bob in italics."""
    return re.sub(r"([^\w\s]|_)", r"\\\1", name)


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'s' if count > 1 else ''}"


def _message(embed: dict[str, Any], at: datetime) -> dict[str, Any]:
    """Nobody is ever mentioned, whatever a name holds."""
    return {
        "embeds": [{**embed, "timestamp": at.isoformat()}],
        "allowed_mentions": {"parse": []},
    }


def state_message(
    name: str,
    status: ServerStatus,
    since: datetime | None,
    online: list[str] | None,
    max_players: int,
    playing: list[str],
    at: datetime,
) -> dict[str, Any]:
    when = f" <t:{int(since.timestamp())}:R>" if since is not None else ""
    lines, color = [f"🌙 **Fermé**{when}"], _NIGHT
    if status is ServerStatus.STARTING:
        lines, color = ["🕯️ **Démarrage en cours**"], _LANTERN
    elif status is ServerStatus.STOPPING:
        lines, color = ["🕯️ **Fermeture en cours**"], _LANTERN
    elif status is not ServerStatus.STOPPED:
        lines, color = [f"🏮 **Ouvert**{when}"], _CHERRY
        if online is not None:
            lines.append(
                f"**{_plural(len(online), 'joueur')}** sur {max_players}"
                if online
                else "Personne en jeu pour l'instant"
            )
        if playing:
            lines.append("En cours : " + ", ".join(playing))
    embed = {
        "title": escape(name),
        "description": "\n".join(lines),
        "color": color,
        "footer": {"text": "Mis à jour"},
    }
    return _message(embed, at)


def results_message(name: str, rounds: list[PlayedRound]) -> dict[str, Any] | None:
    """The evening's ranking; None when nobody has a point."""
    ranking = [row for row in standings(rounds) if row.points]
    if not ranking:
        return None
    lines = [
        f"{_MEDALS.get(row.place, f'`{row.place}.`')} **{escape(row.name)}** "
        f"{_plural(row.points, 'point')}"
        for row in ranking[:SHOWN]
    ]
    if len(ranking) > SHOWN:
        lines.append(f"et {_plural(len(ranking) - SHOWN, 'autre')}")
    names = {game.id: game.name for game in minigames_bundle().games}
    games = Counter(names.get(done.game, done.game) for done in rounds)
    embed = {
        "title": "🌸 Résultats de la soirée",
        "description": "\n".join(lines),
        "color": _CHERRY,
        "fields": [
            {
                "name": f"{_plural(len(rounds), 'manche')} jouée{'s' if len(rounds) > 1 else ''}",
                "value": ", ".join(
                    f"{game} ({count})" if count > 1 else game
                    for game, count in games.most_common()
                )[:1024],
            }
        ],
        "footer": {"text": name},
    }
    return _message(embed, max(done.ended_at for done in rounds))
