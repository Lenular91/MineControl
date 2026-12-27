"""The titles shown before a player's name in game (ADR 0072).

They are the prefix of a team of the game, so the server prints them too: « ♛ FONDATEUR Ana
joined the game ». Everything MineControl reads in a console looks for a bare name: the titles
are taken off in one place, before any reader sees the line.
"""

import re

FOUNDER, ADMIN = "♛ FONDATEUR ", "✿ ADMIN "  # on a minigames server (tools/minigames/titres.py)
MASTER = "♛ MAÎTRE DU JEU "  # of a Fallen Kingdom
MASTER_LEGACY = "§6§l♛ MAÎTRE §d"  # 16 characters at most before Minecraft 1.13

_CODES = r"(?:§[0-9a-fk-or])*"
# « ? » and other letters: what a console that does not know them writes.
_TITLE = re.compile(
    _CODES
    + r"(?:\?|[^\x00-\x7f]{1,3}) (?:FONDATEUR|ADMIN|MA(?:\?|[^\x00-\x7f]{1,2})TRE(?: DU JEU)?) "
    + _CODES
    + r"(?=[A-Za-z0-9_])"
)


def without(line: str) -> str:
    return _TITLE.sub("", line)
