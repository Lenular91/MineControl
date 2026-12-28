"""The quarters of the lobby: their names over their gates, and the way there from the compass (ADR 0082).

Their places are drawn by ``hub.py``. The names of the families in the compass ask for one with the trigger
``mj_quartier``, whose value is the number of the quarter. Only from the lobby: elsewhere it would be a way out
of a game that the game knows nothing of.
"""

from arenas import FAMILIES, G
from hub import ARRIVALS, COURT, ENTRANCES, GATES, HOUSES, PLAZA, TOWER

NUMBER = {family: k for k, family in enumerate(FAMILIES, 1)}
ORDER = lambda family: f"trigger mj_quartier set {NUMBER[family]}"


def signs(text, small):
    """text, small: the texts of the lobby and their small capitals (build.py)."""
    name = lambda family, size, x, y, z: text(
        x + 0.5,
        G + y,
        z + 0.5,
        size,
        [{"text": small(FAMILIES[family][0]), "bold": True, "color": FAMILIES[family][2]}],
    )
    return [
        *(name(family, 3.4, x, h + 3.2, z) for family, (x, z, _, _, h, _) in ENTRANCES.items()),
        *(name("last", 3, (a + b) / 2, 14.2, (p + q) / 2) for a, p, b, q in (_pair(0, 3), _pair(1, 2))),
    ]


def _pair(a, b):  # two gates of the plaza, side by side
    return (*PLAZA[a][:2], *PLAZA[b][:2])


def height(game, x, z):
    """How high the name of a game stands, over the roof of its place."""
    if (x, z) == TOWER:
        return 16.4
    if any((x, z) == (COURT[0] + a, COURT[1] + b) for a, b, _ in GATES):
        return 9.9
    return 10.4 if game["id"] in HOUSES else 10.6


def functions(NS):
    return {
        "quartier/demande": [
            "scoreboard players operation #q mj_n = @s mj_quartier",
            "scoreboard players set @s mj_quartier 0",
            "scoreboard players enable @s mj_quartier",
            'execute unless dimension minecraft:overworld run return run tellraw @s {text:"Reviens d\'abord au hub.",color:"gray"}',
            *(
                f"execute if score #q mj_n matches {NUMBER[family]} run tp @s {x + 0.5} {G + 1} {z + 0.5} {yaw} 0"
                for family, (x, z, yaw) in ARRIVALS.items()
            ),
            "playsound entity.enderman.teleport master @s ~ ~ ~ 0.5 1.4",
        ]
    }


LOAD = ["scoreboard objectives add mj_quartier trigger"]
SECOND = ["scoreboard players enable @a mj_quartier"]
TICK = lambda NS: [f"execute as @a[scores={{mj_quartier=1..}}] at @s run function {NS}:quartier/demande"]
