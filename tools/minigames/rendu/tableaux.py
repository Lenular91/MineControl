"""Where the pieces stand in each window (ADR 0108): the home of the compass, the gate of a duel.

A window gives its title (Title, pieces.py); the items that stand on it are made by catalogue.py and menus.py, at the same places.
"""

import re

from rendu import pieces
from rendu.pieces import GLOW, GLOW_LOW, GLOW_UP, OVER, PINK, QUIET, SLOT, TOP, WHITE, Title, arrow, banner, board, ground, image, rail, rose, rule, tab

LINE = lambda row: TOP + SLOT * row + 1  # the top of the pictures of a row
LEFT = lambda column: 7 + SLOT * column + 1
MOST_TOLD = 40  # players that a board can count
MAUVE, GREEN = "#c9b0dc", "#8ff0a0"

# ---------------------------------------------------------------------- what windows share
# the looks of a board: what the data pack says of a place -> (name of the picture, how it is drawn)
LOOKS = {
    "calme": {},
    "attend": {"up": GLOW_UP, "low": GLOW_LOW, "top": (255, 214, 244), "side": GLOW, "bottom": GLOW, "glow": GLOW},
    "joue": {"up": (70, 48, 84), "low": (54, 36, 68), "top": (246, 206, 128), "side": (190, 142, 96), "bottom": (206, 158, 104)},
    "bas": {"up": QUIET, "low": (38, 27, 58), "top": (176, 112, 192), "side": (116, 72, 138), "bottom": (128, 80, 150)},
}


def plate(font, w, h, look, y):
    """(letters, how far) of a board, whose halo spills two pixels around."""
    spill = 2 if "glow" in LOOKS[look] else 0
    letters, far = font.picture(f"plaque_{w}x{h}_{look}", lambda: board(w, h, **LOOKS[look]), y - spill)
    return font.move(-spill) + letters if spill else letters, far - spill


def put_plate(t, x, y, w, h, look="bas"):
    t.put(f"plaque_{w}x{h}_{look}", lambda: board(w, h, **LOOKS[look]), x, y)


def icon(t, name, x, y, wide, high):
    """A picture in the middle of a place."""
    art = image(f"icones/{name}")
    if name == "onglet_accueil":  # a black roof
        art = pieces.edged(art)
    t.put(f"i_{name}", lambda: art, x + (wide - art.width // 2) // 2, y + (high - art.height // 2) // 2)


def button(t, x, y, w, h, art, text, look="bas", colour=WHITE):
    """An icon and a word, both in the middle of a board."""
    put_plate(t, x, y, w, h, look)
    a, gap = image(f"icones/{art}").width // 2, 4
    start = x + (w - a - gap - t.font.wide(text)) // 2
    icon(t, art, start, y, a, h)
    t.text(text, start + a + gap, y + (h - 8) // 2, colour)


def pink(t, x, y, w, h, art, text):
    """The large button of a window."""
    t.put(f"rose_{w}x{h}", lambda: rose(w, h), x, y)
    a, gap = image(f"icones/{art}").width // 2, 5
    start = x + (w - a - gap - t.font.wide(text, "titre")) // 2
    icon(t, art, start, y, a, h)
    t.text(text, start + a + gap, y + (h - 9) // 2, alphabet="titre")


def top(t, name):
    t.put("socle", ground, 0, -OVER)
    t.put(f"ban_{name}", lambda: banner(name), 2, 2 - OVER)


def star(font, loved, y):
    """Of a favourite game, or its shadow."""
    name = "favoris" if loved else "favoris_non"
    art = image("icones/favoris")
    if not loved:
        pale = art.convert("L").point(lambda v: 40 + v // 3)
        art = pieces.tinted(pale, art.getchannel("A"))
    letters, far = font.picture(f"i_{name}", lambda: art, y + (16 - art.height // 2) // 2)
    gap = (2 * SLOT - art.width // 2) // 2
    return font.move(gap) + letters, gap + far


def foot(t):
    """Back, the star (argument f), the home."""
    y = LINE(5)
    button(t, 6, y, 3 * SLOT, 16, "retour", "Retour")
    put_plate(t, LEFT(4) - 10, y, 2 * SLOT, 16)
    t.choice("h.etoile.@f", LEFT(4) - 10, {n: star(t.font, n, y) for n in (0, 1)})
    button(t, 170 - 3 * SLOT, y, 3 * SLOT, 16, "onglet_accueil", "Accueil")


# ---------------------------------------------------------------------- the home
CARDS = [(row, column) for row in (1, 2, 3) for column in (1, 5)]
CARD = 4 * SLOT - 2, 16
NAME = 50  # pixels for a name, right of its item
LISTS = ("favoris", "recents")
HEADS = {"decouvre": "À découvrir", "moment": "En ce moment", "favoris": "Favoris", "recents": "Récents"}
NOTHING = {
    "favoris": ("Aucun favori pour l'instant", "Touche F sur un jeu : il vient ici"),
    "recents": ("Aucune partie pour l'instant", "Tes derniers jeux viendront ici"),
}


def words(font, name):
    """A name on one line, or on two: cut at a space or a hyphen."""
    if font.wide(name) <= NAME:
        return [name]
    cuts = [(name[: m.end()].strip(), name[m.end() :]) for m in re.finditer("[ -]", name)]
    fits = [cut for cut in cuts if max(map(font.wide, cut)) <= NAME]
    assert fits, f"« {name} » is too long for its card: give its sheet a « short » name"
    return list(min(fits, key=lambda cut: max(map(font.wide, cut))))


def home(font, games, tabs, orders):
    """games: id -> name on its card; tabs: the icons of the column; orders: what the arrows may ask for (catalogue.LISTS).
    Arguments: tete the heading, compte its count, v what an empty list says, avant and apres the arrows, j how many others
    are connected; of each card, e its look (catalogue.CALM and the next ones) and d its game."""
    t = Title(font, "accueil", "HANAMI, choisis ton jeu")
    top(t, "accueil")
    t.text("HANAMI", 29, -4, alphabet="grand")
    t.text("Choisis ton jeu", 30, 9, PINK)
    t.put("rail", lambda: rail(105), 21, 20)
    for k, name in enumerate(["accueil", *tabs]):
        if k:
            t.put(f"onglet_{name}", lambda name=name: tab(f"onglet_{name}"), 3, LINE(k))
        else:
            t.put("onglet_ici", lambda: tab("onglet_accueil", active=True), 1, LINE(0) - 1)
    # the heading, its thread, how many games
    y, left, right = LINE(0) + 4, 29, 168

    def head(key, text):
        def draw(s):
            end = s.text(text, left, y, alphabet="titre") + 4
            w = (108 if key in LISTS else 130) - end
            s.put(f"fil_{w}", lambda: rule(w), end, y + 2)

        return t.part(left, draw)

    t.choice("h.tete.@tete", left, {key: head(key, text) for key, text in HEADS.items()})
    counts = {"jeux": (f"{len(games)} jeux", right)}
    counts |= {f"{n}sur{m}": (f"{n}/{m}", 130) for m in (2, 3) for n in range(1, m + 1)}
    t.choice("h.compte.@compte", 100, {key: t.part(100, lambda s: s.text(text, at - font.wide(text), y)) for key, (text, at) in counts.items()}, MAUVE)
    for side, (key, column) in enumerate((("avant", 7), ("apres", 8))):
        x = LEFT(column) + 1
        t.choice(f"h.{key}.@{key}", x, {n: font.picture(f"fleche_{side}", lambda: arrow(side), LINE(0) + 1) for n in orders})
    # the cards
    w, h = CARD

    def named(s, x, y, name):
        lines = words(font, name)
        for j, line in enumerate(lines):
            s.centred(line, x, NAME, y + (4 if len(lines) == 1 else 8 * j))

    for k, (row, column) in enumerate(CARDS, 1):
        x, y = LEFT(column), LINE(row)
        t.choice(f"h.carte{row}.@e{k}", x, {n: plate(font, w, h, look, y) for n, look in enumerate(("calme", "attend", "joue", "joue"), 1)})
        t.choice(f"h.nom{row}.@d{k}", x + 18, {i: t.part(0, lambda s: named(s, 0, y, name)) for i, name in games.items()})
    empty = lambda lines: lambda s: [s.centred(line, LEFT(1), 142, LINE(2) + 2 + 11 * j) for j, line in enumerate(lines)]
    t.choice("h.vide.@v", LEFT(1), {key: t.part(LEFT(1), empty(lines)) for key, lines in NOTHING.items()}, MAUVE)
    # one's own games, then chance
    y = LINE(4)
    button(t, LEFT(1), y, w, h, "favoris", "Favoris")
    button(t, LEFT(5), y, w, h, "recents", "Récents")
    y = LINE(5) - 1

    def last(others):
        def draw(s):
            pink(s, LEFT(1), y, SLOT * (6 if others else 8) - 2, 17, "de", "Jeu aléatoire")
            if others:
                put_plate(s, LEFT(7), y, 2 * SLOT - 2, 17)
                start = LEFT(7) + (2 * SLOT - 2 - 17 - font.wide(str(others))) // 2
                icon(s, "gens_1", start, y, 14, 17)
                s.text(str(others), start + 17, y + 5)

        return t.part(LEFT(1), draw)

    t.choice("h.bas.@j", LEFT(1), {n: last(n) for n in range(MOST_TOLD + 1)})
    return t


# ---------------------------------------------------------------------- a duel, at its gate
MODES = [(0, 6), (0, 90), (2, 6), (2, 90)]  # the first row of slots, x
MODE, MIDDLE = (80, 24), 88


def duel(font, g, teams, sizes):
    """sizes: how many a side -> its name. Arguments: w<size> how many wait."""
    t = Title(font, g["id"], g["name"])
    top(t, g["id"])
    t.text(g["name"].upper(), 35, 0, alphabet="grand")
    text = f"{teams} équipes"
    wide = font.wide(text, "titre")
    w, y = (160 - wide) // 2 - 6, 21
    t.put(f"fil_{w}", lambda: rule(w), 8, y + 2)
    t.centred(text, 8, 160, y, alphabet="titre")
    t.put(f"fil_{w}", lambda: rule(w), 168 - w, y + 2)
    w, h = MODE
    for (row, x), (size, name) in zip(MODES, sizes.items()):
        y = (31, 59)[row // 2]
        t.choice(f"h.mode{row}.@w{size}", x, {n: plate(font, w, h, "attend" if n else "calme", y) for n in range(MOST_TOLD + 1)})
        icon(t, f"gens_{size}", x + 2, y, 30, h)
        t.text(name, x + 33, y + 3, alphabet="titre")
        t.choice(f"h.places{row}.{size * teams}.@w{size}", x + 33, {0: font.written(f"{size * teams} joueurs", y + 13)}, PINK)
        told = lambda n: f"{n} prêt" + "s" * (n > 1)
        t.choice(f"h.attente{row}.@w{size}", x + 33, {n: font.written(told(n), y + 13) for n in range(1, MOST_TOLD + 1)}, GREEN)
    pink(t, 6, LINE(4) - 2, 164, 17, "oeil", "Regarder")
    foot(t)
    return t
