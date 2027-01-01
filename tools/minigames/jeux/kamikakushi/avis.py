"""The notices of Kamikakushi: what matters is shown under the middle of the screen, then kept in a notebook.

The chat runs too fast for that. A notice is a subtitle in a font of our own (as the pills of hud.py, each glyph
carries its piece of the dark background). Minecraft draws a title on one line only: here every row has its own
font, lower than the one above, and the pen goes back to the left in between. All the widths are known when the
data pack is built, so nothing moves on the screen; only a digit can be a score.

A unit of a subtitle is two pixels of the interface; a drawing has four pixels for a unit.
"""

import re

from rendu import hud

ROWS, WIDE = 4, 190  # what fits between the sight and the goal, on a small screen too
HIGH, PX = 7, 4  # units of a row, pixels of a unit
BG = (12, 12, 18, 200)
SIZES = (16, 8, 4, 2, 1)  # units of the pieces of background
FILL = {k: chr(0xE100 + j) for j, k in enumerate(SIZES)}
EDGE = {k: chr(0xE110 + j) for j, k in enumerate(SIZES)}  # the coloured line on top
BACK = {2**j: chr(0xE120 + j) for j in range(9)}
NEG = BACK[1]
SPACE = 3
KINDS = {  # label, its colour on the screen, and in the notebook
    "indice": ("Indice", "#ffd65c", "#8a5a00"),
    "but": ("À faire", "#9be37a", "#2f6b1c"),
    "danger": ("Attention", "#ff5a5a", "#a02020"),
    "foret": ("La forêt murmure", "#6fd0ff", "#1f5f8a"),
    "secret": ("À toi seul", "#d9a8ff", "#6a3a8f"),
    "voix": (None, "white", None),  # somebody speaks: nothing to keep
}
MORE = """
À .#... ..#.. .###. #...# ##### #...# #...#
Ê ..#.. .#.#. ##### #.... ####. #.... #####
Ç .#### #.... #.... #.... .#### ..#.. .##..
â ..#.. .#.#. .###. ....# .#### #...# .####
û ..#.. .#.#. #...# #...# #...# #...# .####
ù .#... ..#.. #...# #...# #...# #...# .####
ë .#.#. ..... .###. #...# ##### #.... .####
ï #.# ... .#. .#. .#. .#. .#.
œ ..... ..... .#.#. #.#.# #.### #.#.. .#.##
? .###. #...# ....# ..##. ..#.. ..... ..#..
, . . . . . # # #
; . # . . . # # #
( ..# .#. #.. #.. #.. .#. ..#
) #.. .#. ..# ..# ..# .#. #..
« ..... ..#.# .#.#. #.#.. .#.#. ..#.# .....
» ..... #.#.. .#.#. ..#.# .#.#. #.#.. .....
° .#. #.# .#. ... ... ... ...
"""
GLYPHS = dict(hud.GL)
for line in MORE.strip().splitlines():
    key, *rows_ = line.split(" ")
    GLYPHS[key] = [x.replace(".", "0").replace("#", "1") for x in rows_]
units = lambda c: SPACE if c == " " else -(-(3 * len(GLYPHS[c][0]) + 3) // PX)
width = lambda text: sum(map(units, text))


def split(n, pieces):
    """The pieces that make n units."""
    out = []
    for k in sorted(pieces, reverse=True):
        out += [k] * (n // k)
        n %= k
    return out


tiles = lambda n, of=FILL: "".join(of[k] + NEG for k in split(n, of))
back = lambda n: "".join(BACK[k] for k in split(n, BACK))
join = lambda text: "".join(tiles(SPACE) if c == " " else c + NEG for c in text)


def wrap(parts, wide=WIDE):
    """[(text or score, colour)] -> rows of the same; a score is one digit, stuck to what precedes it."""
    words, word = [], []
    for what, colour in parts:
        if isinstance(what, dict):
            word.append((what, colour, units("0")))
            continue
        for c in what:
            if c in " \n":
                words += [word] if word else []
                word = []
                if c == "\n":
                    words.append(None)
            else:
                assert c in GLYPHS, ("no drawing for", c, what)
                word.append((c, colour, units(c)))
    words += [word] if word else []
    rows, row, used = [], [], 0
    for w in [*words, None]:
        size = sum(u for *_, u in w) if w else 0
        if w is None or (row and used + SPACE + size > wide):
            rows += [row] if row else []
            row, used = [], 0
        if w:
            if row:
                row.append((" ", "white", SPACE))
                used += SPACE
            row += w
            used += size
    return rows


def pages(parts, label=True):
    """What one has to read, in as many notices as it takes: each one has its rows."""
    rows, most = wrap(parts), ROWS - bool(label)
    for wide in range(WIDE, 40, -2):  # as narrow as it can be with these rows: no word alone on the last one
        if len(closer := wrap(parts, wide)) > len(rows) or max(sum(u for *_, u in r) for r in closer) > wide:
            break
        rows = closer
    many = -(-len(rows) // most)
    cut = [round(k * len(rows) / many) for k in range(many + 1)]
    return [rows[a:b] for a, b in zip(cut, cut[1:])]


# A page of a book: its width in pixels, its lines, and the letters of the game that are not six pixels wide
PAGE, LINES = 114, 14
NARROW = {c: n for n, some in ((2, "i.,:;!|'’"), (3, "l"), (4, "tI[] "), (5, 'fk<>()*"')) for c in some}


def lines(text, bold=False):
    """How many lines of a book this takes."""
    count = 1
    used = 0
    for word in re.findall(r"\n|[^ \n]+| +", text):
        size = sum(NARROW.get(c, 6) + bold for c in word)
        if word == "\n" or used + size > PAGE and word.strip():
            count, used = count + 1, 0
        used += 0 if word == "\n" else size
    return count


def leaves(title, parts):
    """[(text or score, colour)], cut after a sentence when a page of the notebook cannot hold it all."""
    head = lines(title + "\n\n", True) - 1
    words = lambda leaf: "".join(what if isinstance(what, str) else "00" for what, _ in leaf)
    out = [[]]
    for what, colour in parts:
        pieces = [what] if isinstance(what, dict) else re.findall(r".+?(?:[.!?…]+[ \n»]*|\n+|$)", what, re.S)
        for piece in pieces:
            if out[-1] and head + lines(words([*out[-1], (piece, colour)]).rstrip()) > LINES:
                out.append([])
            out[-1].append((piece, colour))
    assert len(out) < 3, ("too long for two pages of the notebook", title)
    return out


def notice(label, rows, colour):
    """The text component of a notice, as wide on every row. label: words or digits, in this colour."""
    rows = ([[c for row in wrap([(what, colour) for what in label]) for c in row]] if label else []) + rows
    assert 0 < len(rows) <= ROWS, ("a notice is too long", label, rows)
    size = max(sum(u for *_, u in row) for row in rows) + 8
    out = [{"text": tiles(size, EDGE) + back(size), "font": "minijeux:avis_1", "color": colour}]
    for j, row in enumerate(rows, 1):
        used = sum(u for *_, u in row)
        left = (size - used) // 2
        runs = [[tiles(left), "white"]]
        for what, col, _ in row:
            if isinstance(what, dict):
                runs += [[what, col], [NEG, "white"]]
            elif runs[-1][1] == col or what == " ":
                runs[-1][0] += join(what)
            else:
                runs.append([join(what), col])
        runs.append([tiles(size - used - left) + (back(size) if j < len(rows) else ""), "white"])
        out += [
            (what if isinstance(what, dict) else {"text": what})
            | {"font": f"minijeux:avis_{j}", "color": col}
            for what, col in runs
            if what
        ]
    return {"text": "", "shadow_color": 0, "extra": out}


def lasts(rows):
    """The ticks one needs to read it."""
    return min(200, 50 + 2 * sum(map(len, rows)))


def files(_light):
    """The fonts, for the pack of the players."""
    from PIL import Image

    keys = sorted(GLYPHS)
    cw, ch = PX * max(map(units, keys)), PX * HIGH
    lines = [keys[k : k + 16] for k in range(0, len(keys), 16)]
    im = Image.new("RGBA", (16 * cw, len(lines) * ch))
    for y0, line in enumerate(lines):
        for x0, c in enumerate(line):
            im.paste(BG, (x0 * cw, y0 * ch, x0 * cw + PX * units(c), (y0 + 1) * ch))
            for colour, d in (((52, 52, 58, 255), 2), ((255, 255, 255, 255), 0)):
                for y, bits in enumerate(GLYPHS[c]):
                    for x, bit in enumerate(bits):
                        if bit == "1":
                            a, b = x0 * cw + 3 * x + d, y0 * ch + 1 + 3 * y + d
                            im.paste(colour, (a, b, a + 3, min(b + 3, (y0 + 1) * ch)))
    plate = Image.new("RGBA", (PX * SIZES[0] * len(SIZES), 2 * ch))
    for j, k in enumerate(SIZES):
        x = j * PX * SIZES[0]
        plate.paste(BG, (x, 0, x + PX * k, ch))
        plate.paste((255, 255, 255, 255), (x, ch, x + PX * k, ch + PX // 2))
    chars = ["".join(line).ljust(16, "\0") for line in lines]
    out = {
        "assets/minijeux/textures/font/avis.png": im,
        "assets/minijeux/textures/font/avis_fond.png": plate,
    }
    for j in range(ROWS):
        ascent = HIGH - 1 - HIGH * j
        # both lines of the plate: the background of a row, and the coloured line above the first one
        picture = lambda name, chars, up=ascent: {
            "type": "bitmap",
            "file": f"minijeux:font/{name}.png",
            "height": HIGH,
            "ascent": up,
            "chars": chars,
        }
        out[f"assets/minijeux/font/avis_{j + 1}.json"] = {
            "providers": [
                {"type": "space", "advances": {c: -k for k, c in BACK.items()}},
                picture("avis", chars),
                picture("avis_fond", ["".join(FILL.values()), "\0" * len(SIZES)]),
                *(
                    [picture("avis_fond", ["\0" * len(SIZES), "".join(EDGE.values())], HIGH)]
                    if j == 0
                    else []
                ),
            ]
        }
    return out
