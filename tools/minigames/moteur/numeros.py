"""The numbers of the arenas, and what is added to them (ADR 0101).

``mj_lieu`` tells where a player is: 0 the lobby, 1 the first arena, 2 the second... Who watches from the balcony of an
arena has its number and BALCONY. The trigger ``mj_carte`` has a range as wide for each thing it can ask for. MineControl
reads ``mj_lieu`` in the console (minigames_tracker.py): both must agree.
"""

BALCONY = 1000
MOST = BALCONY - 1  # arenas
PLAYING = f"1..{MOST}"  # in an arena, to play
WATCHING = f"{BALCONY + 1}.."  # on a balcony
WATCH, WINDOW, BUSIEST, ANY, AGAIN = (k * BALCONY for k in range(1, 6))  # what « mj_carte » asks for
# What « mj_menu » asks for, under a million: a page of a family, then a page of the maps of a game. Above, what was clicked.
FAMILY_PAGES, MAP_PAGES = 1000, 20_000
A_FAMILY, A_GAME = 100, 200  # numbers kept for each one: 199 pages of six maps hold more than the 999 arenas
CLICKED = 1_000_000


def family_page(family, page):
    assert 1 <= page < A_FAMILY and FAMILY_PAGES + A_FAMILY * (family + 1) <= MAP_PAGES, (family, page)
    return FAMILY_PAGES + A_FAMILY * family + page


def map_page(game, page):
    assert 1 <= page < A_GAME and 1 <= game <= MOST, (game, page)
    return MAP_PAGES + A_GAME * game + page


assert map_page(MOST, A_GAME - 1) < CLICKED

MODULO = "#balcon mj_n"  # holds BALCONY
LOAD = [f"scoreboard players set {MODULO} {BALCONY}"]


def arena(score):
    """Turns a score from who plays or watches into the number of the arena."""
    return f"scoreboard players operation {score} %= {MODULO}"
