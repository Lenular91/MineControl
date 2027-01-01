"""The sides of the square of the lobby: the name of each family over its games, and the way there from the
compass (ADR 0085).

Their places are drawn by ``hub.py``. The names of the families in the compass ask for one with the trigger
``mj_quartier``, whose value is the number of the family. Only from the lobby: elsewhere it would be a way out
of a game that the game knows nothing of.
"""

from jeux.liste import FAMILIES, GAMES
from lobby.hub import ARRIVALS, HOUSES, QUARTERS, TOWER
from outils.dessin.bruit import G

NUMBER = {family: k for k, family in enumerate(FAMILIES, 1)}
ORDER = lambda family: f"trigger mj_quartier set {NUMBER[family]}"


def signs(text, small):
    """text, small: the texts of the lobby and their small capitals (accueil.py)."""
    name = lambda family, size, x, y, z: text(
        x + 0.5,
        G + y,
        z + 0.5,
        size,
        [{"text": small(FAMILIES[family][0]), "bold": True, "color": FAMILIES[family][2]}],
    )
    out = []
    for family, sites in QUARTERS.items():
        if not any(g["family"] == family for g in GAMES):
            continue  # its side is a garden
        x, z = (
            (min(at) + max(at)) / 2 for at in list(zip(*sites, strict=True))[:2]
        )  # the middle of its places
        out.append(name(family, 7, x, 15.5, z))
    return out


def height(game, x, z):
    """How high the name of a game stands, over the roof of its place."""
    if (x, z) == TOWER:
        return 16.4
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
