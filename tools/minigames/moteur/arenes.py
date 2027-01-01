"""The arenas of the server, by family, and what the build asks about them.

The games come from ``jeux/liste.py``, in the order of the numbers that the worlds keep.
"""

from jeux.liste import ALL, GAMES
from moteur import numeros, salles
from moteur.commun import SLOTS

LEAST = lambda g: g.get("least", 2)  # players needed to start
SHOWN = lambda g: g.get("players", LEAST(g))  # below, some games only let visit
RACES = [g for g in ALL if g["game"] == "course"]
HIDE = [g for g in ALL if g["game"] == "hide"]
MURDER = [g for g in GAMES if g["game"] == "murder"]
LOUP = [g for g in GAMES if g["game"] == "loup"]
BUILD = [g for g in GAMES if g["game"] == "build"]
DAC = [g for g in GAMES if g["game"] == "dac"]
HANAKO = [g for g in GAMES if g["game"] == "hanako"]
KAMI = [g for g in GAMES if g["game"] == "kamikakushi"]
PARTY = [g for g in GAMES if g["game"] == "party"]
PICTO = [g for g in GAMES if g["game"] == "pictionary"]
PHONE = [g for g in GAMES if g["game"] == "telephone"]
PALACE = [g for g in GAMES if g["game"] == "imposteur"]
PAINT = PICTO + PHONE  # they draw (toile.py)
BASE_OF = lambda g: g.get("of", g["id"])  # the game a room belongs to
BOATS = [g for g in RACES if BASE_OF(g) == "bateaux"]  # races in a boat, gate after gate (bateaux.py)
AIR = [g for g in RACES if BASE_OF(g) == "elytres"]  # races with wings, ring after ring (voltige.py)
WELLS = [g for g in RACES if BASE_OF(g) == "dropper"]  # races downwards: into the water, not onto a summit
DUELS = [g for g in ALL if "modes" in g]  # each of their rooms
GUN = [g for g in GAMES if g["game"] == "gun"]  # everybody for themselves, with the fights of the duels
FIGHTS = DUELS + GUN
HALLS = lambda g: [o for o in ALL if BASE_OF(o) == g["id"]]
VAST = [g for g in ALL if g.get("asleep")]  # too large, or too many, to stay loaded for nobody
MAPPED = [g for g in ALL if "maps" in g]  # played on several maps, chosen at the gate (cartes.py)
DRAWN = [g for g in ALL if "of" not in g or g in MAPPED]  # the rooms of a duel are copies of the first one
NUMBER = {g["id"]: k for k, g in enumerate(ALL, 1)}
assert len(ALL) <= numeros.MOST and len(GAMES) < 100  # the founder's orders count the games by 100
SIDES = lambda g: [salles.sides(size, len(g["bases"])) for size in g["modes"]]  # 1v1, 2v2...
# Rules of our own, which say what a late player does. In the order where they were written, kept for the lines of the
# data pack; the games that came after follow, in the order of the list.
FIRST_WRITTEN = (
    *("hide_seek", "murder", "loup_garou", "build_battle", "de_a_coudre", "hanako", "kamikakushi"),
    *("block_party", "pictionary", "telephone", "imposteur"),
)


def turn(g):
    base = BASE_OF(g)
    return FIRST_WRITTEN.index(base) if base in FIRST_WRITTEN else 100 if g in DUELS else 101


LATE_JOIN = sorted((g for g in ALL if g["game"] not in ("decay", "classic", "course")), key=turn)
AREA = lambda g: max(70, g["half"])  # from the middle of an arena, what belongs to it
OWN = RACES + LATE_JOIN  # our own rules: the arena only knows who is in, and ends when it is empty
GATHER = lambda g: 10 if g in RACES else 20  # seconds before the start: a race needs no team
MOST = lambda g: g.get("most", SLOTS)  # how many can play (places.py)
LOOK_FROM = lambda g: (
    g.get("look")
    or {"course": (180, 0), "hide": (180, 25), "murder": (180, 15)}.get(
        g["game"], (180, 25) if g in OWN else (0, 35)
    )
)  # what the balcony faces
BALCONY = lambda g: "{} {} {} {} {}".format(
    g["wait"][0] + 0.5, g["wait"][1], g["wait"][2] + 0.5, *LOOK_FROM(g)
)
SIZE = lambda g: 120 if g in VAST else 4000
START_OF = lambda g: (
    (g["x"] - 20, 56, g["x"] + 60, 104) if g in BOATS else (g["x"] - 56, -104, g["x"] + 40, -32)
)
ROOMS_AT = lambda g: [o["x"] for o in HALLS(g)] if g in DUELS else []
# What an arena needs to play: the rest of a vast map comes with its players
PLAYED_ON = {
    g["id"]: START_OF(g)
    if g in VAST
    else (g["x"] - max(40, g["half"]), -max(40, g["half"]), g["x"] + max(40, g["half"]), max(40, g["half"]))
    for g in ALL
}
# « mj_hub » marks who is in no arena: one tag to read, whatever the number of the arenas
ZONE = lambda g: f"@s[x={g['x'] - AREA(g)},y=-64,z={-AREA(g)},dx={2 * AREA(g)},dy=380,dz={2 * AREA(g)}]"
CHOICES = [g for g in GAMES if g in MAPPED]
FEW = [g for g in GAMES if "most" in g]
ALONE = [
    g for g in GAMES if g not in DUELS + MAPPED + FEW
]  # nothing to choose nor to count: one simply enters
OPENED = [g for g in GAMES if g in DUELS]
