"""The games of the server, in the order of the numbers that the worlds keep, and the rooms and maps they have.

A new game: its folder, with a sheet (``fiche.py``), and its name at the end of GAMES_IN_ORDER. What a sheet may say is
in ``cles.py``. This module holds data only: nothing is drawn here.
"""

from importlib import import_module

from jeux import cles

# The rows of the compass, by what one comes for: (name, picture of hud.py, colour)
FAMILIES = {
    "duel": ("PvP", "epees", "#ff6b7e"),
    "last": ("Élimination", "tnt", "#ffa45c"),
    "course": ("Parcours", "torii", "#7fd8ff"),
    "secret": ("Mystère", "loup", "#c58bff"),
    "craft": ("Création", "pinceau", "#ffd65c"),
}
# The numbers of the arenas, the places of the scores and the order of the files come from here: never move a name
GAMES_IN_ORDER = (
    "tnt_run",
    "spleef",
    "jump",
    "hide_seek",
    "murder",
    "loup_garou",
    "build_battle",
    "dropper",
    "de_a_coudre",
    "bedwars",
    "rush",
    "tours",
    "hikabrain",
    "towers",
    "hanako",
    "kamikakushi",
    "bateaux",
    "elytres",
    "block_party",
    "gun_game",
    "peinture",
    "banniere",
    "pictionary",
    "telephone",
    "imposteur",
)
GAMES = [import_module(f"jeux.{name}.fiche").JEU for name in GAMES_IN_ORDER]
for name, game in zip(GAMES_IN_ORDER, GAMES, strict=True):
    cles.check(name, game)

# The duels are played in several rooms at once: the first one is the game itself, the others its copies
ROOMS = [
    dict(g, id=f"{g['id']}_s{k}", of=g["id"], arena=f"{g['arena']}{k}", x=0)
    for g in GAMES
    for k in range(2, g.get("rooms", 1) + 1)
]
# Other maps of a game: each one is an arena too, with its own times. « level » says which drawing.
ROOMS += [
    {**g, **more, "id": f"{g['id']}_m{k}", "of": g["id"], "arena": f"{g['arena']}{k}", "level": k}
    for g in GAMES
    for k, more in enumerate(g.get("maps", ()), 2)
]
# Where those that do not say it (« at ») are drawn, in a row. An arena never moves: its map would have to be drawn again
# on every server, and the old one would stay there. New ones go at the end, whatever their game.
ROW = [
    *("bedwars_s2", "rush_s2", "rush_s3", "tours_s2", "tours_s3"),
    *("hikabrain_s2", "hikabrain_s3", "hikabrain_s4", "hikabrain_s5", "towers_s2", "towers_s3"),
    *("peinture_s2", "peinture_s3", "banniere_s2", "banniere_s3", "jump_m2", "jump_m3"),
    *("hide_seek_m2", "hide_seek_m3", "dropper_m2", "dropper_m3", "dropper_m4", "dropper_m5", "dropper_m6"),
]
for room in ROOMS:
    assert "at" in room or room["id"] in ROW, f"add {room['id']} at the end of ROW"
    room["x"] = room["at"] if "at" in room else 3100 + 400 * ROW.index(room["id"])
ALL = GAMES + ROOMS  # in the order of the numbers the console prints
GAP = 100  # blocks between two arenas: nobody sees the next one, nor hears it
_line = sorted(ALL, key=lambda g: g["x"])
for one, two in zip(_line, _line[1:]):
    assert one["x"] + max(70, one["half"]) + GAP <= two["x"] - max(70, two["half"]), (one["id"], two["id"])
