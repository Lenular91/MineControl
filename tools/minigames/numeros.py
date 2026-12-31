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
MODULO = "#balcon mj_n"  # holds BALCONY
LOAD = [f"scoreboard players set {MODULO} {BALCONY}"]


def arena(score):
    """Turns a score from who plays or watches into the number of the arena."""
    return f"scoreboard players operation {score} %= {MODULO}"
