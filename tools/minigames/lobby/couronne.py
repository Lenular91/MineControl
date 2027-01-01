"""The crown of the founder, sent with the pack as a letter of a font (ADR 0072).

It takes the place of « ♛ » in a font of its own: the server still writes that letter in its console, where
MineControl reads it. Drawn twice as fine as the letters of the game, and no higher than a line of text.
"""

from rendu.fenetres import light
from rendu.hud import ICONS, PAL

LETTER, FONT = "♛", "minijeux:titre"
HIGH, ASCENT = 9, 8
PART = {"text": LETTER, "font": FONT, "color": "white", "bold": False}  # a colour would tint the drawing
TEXT = f"<font:{FONT}><white><!b>{LETTER}</!b></white></font>"  # the same, for the menu plugin
INKS = {
    "k": (74, 36, 26),
    "h": (255, 246, 196),
    "y": (255, 212, 96),
    "o": (238, 160, 58),
    "O": (178, 98, 36),
    "r": (232, 58, 84),
    "R": (158, 24, 58),
    "w": (255, 224, 230),
    "c": (126, 226, 255),
    "C": (52, 140, 214),
}
# The left half and the middle column; the right half is its mirror
HALF = """
............
............
.kkk........
krrrk.......
krwrk.......
krrRk.......
.kykk......k
.khyk.....kk
.khyyk...kyy
.khyyyk.kyyy
.khyyyykyyyy
.khyyyyyyyyy
.khyyyyyyyyy
.kOOOOOOOOOO
.khycCyyyyrr
.kyyCCyyyyrR
.kooooooooOO
..kkkkkkkkkk
"""


def draw():
    from PIL import Image

    rows = HALF.split()
    im = Image.new("RGBA", (2 * len(rows[0]) - 1, len(rows)))
    middle = im.width // 2
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".":
                for at in (x, im.width - 1 - x):
                    shade = "o" if c == "h" and at > middle else c  # the light comes from the left
                    im.putpixel((at, y), (*INKS[shade], 255))
    flower = {
        (middle - 4 + x, y): PAL[c]
        for y, row in enumerate(ICONS["fleur"].split())
        for x, c in enumerate(row)
        if c != "."
    }
    for x, y in flower:  # a dark line around it
        for a, b in ((-1, 0), (1, 0), (0, 1), (0, -1)):
            spot = (x + a, y + b)
            if spot not in flower and spot[1] >= 0:
                im.putpixel(spot, (*INKS["k"], 255))
    for spot, col in flower.items():
        im.putpixel(spot, (*col, 255))
    return im


def files():
    """path -> picture or JSON."""
    file = "font/couronne.png"
    provider = {
        "type": "bitmap",
        "file": f"minijeux:{file}",
        "height": HIGH,
        "ascent": ASCENT,
        "chars": [LETTER],
    }
    return {
        f"assets/minijeux/textures/{file}": light(draw()),
        "assets/minijeux/font/titre.json": {"providers": [provider]},
    }
