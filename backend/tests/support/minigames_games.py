"""What the minigames server must hold, written by hand: one line for each game.

Never read these values from the archive nor from the generator: they are what the tests compare
them to. A game that loses a room, its number or its place in the list fails here. A new game: one
line at the end of its family, and its name at the end of NUMBERED.
"""

from typing import NamedTuple


class Game(NamedTuple):
    name: str
    least: int  # players needed for a real game
    most: int = 20
    rooms: int = 1  # games at the same time
    maps: int = 1
    race: bool = False
    fight: bool = False


# In the order of the compass
FAMILIES = {
    "PvP": {
        "bedwars": Game("BedWars", 2, rooms=2, fight=True),  # alone, a training against the clock
        "rush": Game("Rush", 2, rooms=3, fight=True),
        "tours": Game("Shiro", 2, rooms=3, fight=True),
        "hikabrain": Game("Hikabrain", 2, rooms=5, fight=True),
        "towers": Game("The Towers", 2, rooms=3, fight=True),
        "gun_game": Game("Gun Game", 2, fight=True),
        "peinture": Game("Bataille de peinture", 2, rooms=3, fight=True),
        "banniere": Game("Vol de bannière", 2, rooms=3, fight=True),
    },
    "Élimination": {
        "tnt_run": Game("TNT Run", 2),
        "spleef": Game("Spleef", 2),
        "de_a_coudre": Game("Dé à coudre", 2),
        "block_party": Game("Block Party", 2),
    },
    "Parcours": {
        "jump": Game("Jump", 1, maps=3, race=True),
        "dropper": Game("Dropper", 1, maps=6, race=True),
        "bateaux": Game("Course de bateaux", 1, maps=6, race=True),
        "elytres": Game("Course en élytres", 1, maps=6, race=True),
    },
    "Mystère": {
        "hide_seek": Game("Hide and Seek", 2, maps=3),
        "murder": Game("Murder", 4),
        "loup_garou": Game("Loup-garou", 6),
        "hanako": Game("Hanako", 1, most=8),
        "kamikakushi": Game("Kamikakushi", 1, most=8),
        "imposteur": Game("L'imposteur", 4, most=12),
    },
    "Création": {
        "build_battle": Game("Build Battle", 3),
        "pictionary": Game("Pictionary", 2),
        "telephone": Game("Téléphone dessiné", 3, most=8),
    },
}
# In the order of their numbers: the worlds keep them, no game may ever move
NUMBERED = (
    *("tnt_run", "spleef", "jump", "hide_seek", "murder", "loup_garou", "build_battle", "dropper"),
    *("de_a_coudre", "bedwars", "rush", "tours", "hikabrain", "towers", "hanako", "kamikakushi"),
    *("bateaux", "elytres", "block_party", "gun_game", "peinture", "banniere", "pictionary"),
    *("telephone", "imposteur"),
)
EXPECTED = {game: told for games in FAMILIES.values() for game, told in games.items()}
