"""A window of the menus: what is drawn and what answers to a click, said once and from the same squares (ADR 0108).

Every place is (row, column, columns, rows) in slots. A button draws its board over exactly these slots and puts its item on them, so
the mouse never finds a button beside its drawing. The build stops if two of them share a slot, or if a text does not fit its board.

The pictures of a game are in its own folder, jeux/<id>/images/, and all of them are optional:
    banniere.png     344 x 46    over its windows; nothing important in its left half, where the title stands
    icone.png        ~44 x 44    before the title; else the picture of its pill, in relief
    carte.png        168 x 78    its only map, at its gate
    carte_<n>.png    96 x 40     its map n, on the card of the map (larger: its middle); else its vignette (vignettes.py)
A game that brings none has the banner of the home: nothing else has to be written for it. tools/dev/illustrations.py makes them
from an illustration.
"""

import re
import textwrap
from pathlib import Path

from moteur.commun import SC
from rendu import pieces
from rendu.pieces import GLOW, GLOW_LOW, GLOW_UP, OVER, PINK, QUIET, SLOT, WHITE, Title, blank, board, image, mix

GAMES_AT = Path(__file__).resolve().parents[1] / "jeux"
MAUVE, GREEN, GOLD, SNOW = "#c9b0dc", "#8ff0a0", "#ffd68a", "#fff4fb"
RED = "#ff9a9a"
MOST_TOLD = 40  # players that a board can count
SOUND = {"sound": "UI_BUTTON_CLICK"}
CLOSE = {"type": "close"}

# the looks of a board: what the data pack says of a place -> how it is drawn
LOOKS = {
    "calme": {},
    "attend": {"up": GLOW_UP, "low": GLOW_LOW, "top": (255, 214, 244), "side": GLOW, "bottom": GLOW, "glow": GLOW},
    "joue": {"up": (70, 48, 84), "low": (54, 36, 68), "top": (246, 206, 128), "side": (190, 142, 96), "bottom": (206, 158, 104)},
    "bas": {"up": QUIET, "low": (38, 27, 58), "top": (176, 112, 192), "side": (116, 72, 138), "bottom": (128, 80, 150)},
    "danger": {"up": (122, 44, 66), "low": (88, 30, 52), "top": (255, 168, 176), "side": (206, 92, 112), "bottom": (214, 104, 120)},
}

rgb = lambda text: tuple(int(text[k : k + 2], 16) for k in (1, 3, 5))
spread = lambda at, columns, rows: [9 * (at[0] + r) + at[1] + c for r in range(rows) for c in range(columns)]
arg = lambda key: f"%zmenu_argument_{key}%"
says = lambda key, value, how="EQUALS_STRING": {"type": "placeholder", "placeholder": arg(key), "value": str(value), "action": how}
seen = lambda *rules: {"view-requirement": {"requirements": list(rules)}}
command = lambda text: {"type": "player_command", "commands": [text]}


def of_game(game, name):
    """A picture of its folder, or None."""
    file = GAMES_AT / game / "images" / f"{name}.png"
    return file if file.exists() else None


def banner_of(name, instead):
    """The banner of a family or of a window, once it is drawn: images/bannieres/<name>.png."""
    return name if (pieces.IMAGES / f"bannieres/{name}.png").exists() else instead


def icon_of(g):
    """(name, how it is drawn) of the picture of a game."""
    file = of_game(g["id"], "icone")
    return (f"icone_{g['id']}", lambda: image(file)) if file else (f"relief_{g['pill'][0]}", lambda: pieces.relief(g["pill"][0]))


def shared(name):
    """(name, how it is drawn) of a picture that the windows share: of images/icones, else of the pills, half as large."""
    if (pieces.IMAGES / f"icones/{name}.png").exists():
        art = lambda: pieces.edged(image(f"icones/{name}")) if name == "onglet_accueil" else image(f"icones/{name}")  # a black roof
        return f"i_{name}", art
    return f"petit_{name}", lambda: pieces.relief(name, 1)


def scene(name, art, w, h):
    """The middle of a picture of a place, in a thin frame whose corners are cut. w, h: in pixels of the window."""

    def draw():
        im, found = blank(2 * w, 2 * h), art()
        x, y = (found.width - 2 * w) // 2, (found.height - 2 * h) // 2
        assert x >= 0 and y >= 0, f"{name}: {found.size} is too small for {2 * w} by {2 * h}"
        im.paste(found.crop((x, y, x + 2 * w, y + 2 * h)), (0, 0))
        for x in range(2 * w):
            for y in range(2 * h):
                near = min(x, 2 * w - 1 - x), min(y, 2 * h - 1 - y)
                if sum(near) < 3:
                    im.putpixel((x, y), (0, 0, 0, 0))
                elif min(near) < 2 or sum(near) < 5:
                    im.putpixel((x, y), (*(mix(pieces.LINE, pieces.EDGE, 0.15) if min(near) else pieces.EDGE), 255))
        return im

    return name, draw


class Window(Title):
    """plain: its title for who has no texture pack."""

    def __init__(self, font, name, plain, rows=6):
        super().__init__(font, name, plain)
        self.rows, self.items, self.slots = rows, {}, {}
        self.put(f"socle_{rows}", lambda: pieces.ground(rows), 0, -OVER)

    # ------------------------------------------------------------------ places
    @staticmethod
    def rect(at):
        """(x, y, width, height) of the board over these slots."""
        row, column, columns, rows = (*at, 1, 1)[:4] if len(at) < 4 else at
        return 8 + SLOT * column, 18 + SLOT * row, SLOT * columns - 2, SLOT * rows - 2

    def place(self, key, at, item, act=None, when=None, either=None, state="", sign=None, **more):
        """An item over these slots. key: of the place, shared by its states; either: another name for places of which only one is
        shown at a time; act: what a click does; when: the rules that show it; sign: the ordinary item that stands there for who
        has no pack, when the name of the place does not say it (pieces.SIGNS)."""
        row, column, columns, rows = (*at, 1, 1)[:4] if len(at) < 4 else at
        assert 0 <= row and row + rows <= self.rows and 0 <= column and column + columns <= 9, f"{self.name}: {key} is outside"
        slots = spread((row, column), columns, rows)
        for slot in slots:
            other, group = self.slots.setdefault(slot, (key, either))
            assert other == key or (either and group == either), f"{self.name}: {key} and {other} share a slot"
        name = f"{key}_{state}" if state != "" else key
        assert name not in self.items, f"{self.name}: {name} twice"
        item = pieces.signed(item, sign or pieces.SIGNS.get(key) or pieces.SIGNS.get(key.split("_")[0]))
        answer = {**SOUND, **(act if isinstance(act, dict) else {"actions": act})} if act else {}
        self.items[name] = {**({"slot": slots[0]} if len(slots) == 1 else {"slots": slots}), "item": item, **(seen(*when) if when else {}), **answer, **more}

    @staticmethod
    def tip(colour, name, lines=(), small=True):
        """What the mouse reads on a drawn button."""
        return pieces.unseen(f"<{colour}><b>{SC(name) if small else name}</b>", list(lines))

    # ------------------------------------------------------------------ pictures and letters
    def fits(self, text, wide, alphabet="texte"):
        long = self.font.wide(text, alphabet)
        if long > wide:
            self.font.faults.append(f"{self.name}: « {text} » takes {long} pixels, there are {wide}")
        return long

    def lines(self, text, wide, most):
        """A text on so many lines at most, cut at its spaces. One that does not fit stops the build: nobody reads the end of « ... »."""
        out, words = [""], text.split(" ")
        for word in words:
            longer = f"{out[-1]} {word}".strip()
            if self.font.wide(longer) <= wide:
                out[-1] = longer
            elif len(out) < most:
                out.append(word)
            else:
                self.font.faults.append(f"{self.name}: « {text} » does not fit on {most} lines of {wide} pixels")
                break
        return [line for line in out if line]

    def drawn(self, picture, x, y, wide, high):
        """A picture in the middle of a place. picture: (name, how it is drawn)."""
        name, draw = picture
        im = self.font.pictures.get(name) or draw()
        self.put(name, lambda: im, x + (wide - im.width // 2) // 2, y + (high - im.height // 2) // 2)
        return im.width // 2

    def plate(self, at, look="bas"):
        """(letters, how far) of a board, whose halo spills two pixels around."""
        _, y, w, h = self.rect(at)
        spill = 2 if "glow" in LOOKS[look] else 0
        letters, far = self.font.picture(f"plaque_{w}x{h}_{look}", lambda: board(w, h, **LOOKS[look]), y - spill)
        return self.font.move(-spill) + letters if spill else letters, far - spill

    def board(self, at, look="bas"):
        x, y, w, h = self.rect(at)
        spill = 2 if "glow" in LOOKS[look] else 0
        self.put(f"plaque_{w}x{h}_{look}", lambda: board(w, h, **LOOKS[look]), x - spill, y - spill)

    def looks(self, at, key, looks):
        """A board whose look changes: value of the argument « key » -> its look."""
        row, _, columns, rows = at
        kind = "-".join(f"{look}{list(looks.values()).count(look)}" for look in dict.fromkeys(looks.values()))
        x = self.rect(at)[0]
        self.choice(f"h.plaque.{columns}x{rows}.{row}.{kind}.@{key}", x, {value: self.plate(at, look) for value, look in looks.items()})

    def panel(self, at):
        x, y, w, h = self.rect(at)
        self.put(f"panneau_{w}x{h}", lambda: pieces.panel(w, h), x, y)
        return x, y, w, h

    def cells(self, squares, look="calme"):
        """The places of items."""
        for row, column in squares:
            self.put(f"case_{look}", lambda: pieces.cell(look), 7 + SLOT * column, 17 + SLOT * row)

    def label(self, at, art, text, colour=WHITE, alphabet="texte", gap=4, lift=0):
        """A picture and a word in the middle of a place; the picture goes if there is no room for both. lift: pixels kept under them."""
        x, y, w, h = self.rect(at)
        h -= lift
        name, draw = shared(art) if isinstance(art, str) else art or (None, None)
        im = (self.font.pictures.get(name) or draw()) if name else None
        long = self.font.wide(text, alphabet)
        if im and w - long - im.width // 2 - gap < 8:  # the word would touch the edge of its board
            gap = min(gap, 2)
        side = im.width // 2 + gap if im else 0
        if long + side > w - 4:
            self.fits(text, w - 4, alphabet)
            im, side = None, 0
        start = x + (w - side - long) // 2
        if im:
            self.drawn((name, lambda: im), start, y, im.width // 2, h)
        self.text(text, start + side, y + (h - (9 if alphabet != "texte" else 8)) // 2, colour, alphabet)

    # ------------------------------------------------------------------ buttons
    def button(self, key, at, art, text, tip, act, look="bas", colour=WHITE, **more):
        """A board with a picture and a word, and its click."""
        self.board(at, look)
        self.label(at, art, text, colour)
        self.place(key, at, tip, act, **more)

    def large(self, key, at, art, text, tip, act, look="calme", **more):
        """The same on two rows: the picture over the word."""
        self.board(at, look)
        x, y, w, h = self.rect(at)
        if art in pieces.ICONS:
            art = (f"relief_{art}", lambda name=art: pieces.relief(name))
        elif image(f"icones/{art}").width < 20:
            art = (f"double_{art}", lambda name=art: image(f"icones/{name}").resize([2 * side for side in image(f"icones/{name}").size], 0))
        self.drawn(shared(art) if isinstance(art, str) else art, x, y + 2, w, h - 14)
        self.fits(text, w - 4)
        self.centred(text, x, w, y + h - 11)
        self.place(key, at, tip, act, **more)

    def adopt(self, items, either=None):
        """Items that were made elsewhere, each one on its slots, over places that are drawn here."""
        for name, button in items.items():
            for slot in button.get("slots", [button.get("slot")]):
                other, group = self.slots.setdefault(slot, (f"case {slot}", either))
                assert other == f"case {slot}", f"{self.name}: {name} and {other} share a slot"
                assert 0 <= slot < 9 * self.rows, f"{self.name}: {name} is outside"
            assert name not in self.items, f"{self.name}: {name} twice"
            self.items[name] = button

    def pink(self, key, at, art, text, tip, act, lift=0, **more):
        """The large button of a window: what most people come for. lift: pixels kept under its word, for a second line."""
        x, y, w, h = self.rect(at)
        self.put(f"rose_{w}x{h}", lambda: pieces.rose(w, h), x, y)
        self.label(at, art, text, alphabet="titre", gap=5, lift=lift)
        self.place(key, at, tip, act, **more)

    def arrow(self, key, at, right, tip, act, **more):
        x, y, *_ = self.rect(at)
        self.put(f"plaque_fleche_{int(right)}", lambda: pieces.arrow(right), x, y)
        self.place(key, at, tip, act, **more)

    # ------------------------------------------------------------------ what most windows have
    def banner(self, art, title, icon=None, sub=None, typed=None):
        """Over the window. art: a game, or a picture of images/bannieres; typed: a second line only known at the opening."""
        file = of_game(art["id"], "banniere") if isinstance(art, dict) else None
        name = art["id"] if file else art if isinstance(art, str) else "accueil"
        source = file or f"bannieres/{name}"
        self.put(f"ban_{name}", lambda: pieces.banner(image(source)), 2, 2 - OVER)
        if icon is None and isinstance(art, dict):
            icon = icon_of(art)
        x = 9
        if icon:
            self.drawn(shared(icon) if isinstance(icon, str) else icon, 7, -6, 25, 22)
            x = 36
        up = title.upper()
        large = not set(up) - set(pieces.CAPITALS) - {" "} and self.font.wide(up, "grand") <= 88
        two = bool(sub or typed)
        long = self.fits(up, 168 - x, "grand" if large else "titre")
        under = max(long, self.font.wide(sub) if sub else 96 if typed else 0)  # the longest name of a player takes 96
        if under > 66:  # the picture starts there
            wide = min(20 * (under // 20) + 30, 178 - x)  # never past the banner
            self.put(f"voile_{wide}", lambda: pieces.veil(wide, 22), x - 4, 2 - OVER + 1)
        self.text(up, x, (-6 if large else -5) if two else (-2 if large else 0), alphabet="grand" if large else "titre")
        if sub:
            self.fits(sub, 110)
            self.text(sub, x + 1, 8, PINK)
        self.second = typed and (typed, x + 1, 8)

    def heading(self, row, text, right=None, left=0, colour=MAUVE, end=9):
        """The name of what follows, a thread of gold, and how many they are."""
        x, y = (10 if not left else 7 + SLOT * left + 4), 18 + SLOT * row + 4
        stop = 7 + SLOT * end - 3
        if right:
            long = self.font.wide(right)
            self.text(right, stop - long, y, colour)
            stop -= long + 5
        after = self.text(text, x, y, alphabet="titre") + 4
        if after > stop + 8:
            self.font.faults.append(f"{self.name}: « {text} » runs into what follows it")
        wide = stop - after
        if wide >= 12:
            self.put(f"fil_{wide}", lambda: pieces.rule(wide), after, y + 2)

    def foot(self, back, home=None, number=None, love=None, turns=None, page=None):
        """The last row: back, the star of a game (argument f) or the arrows of the pages, the home.
        back, home, love: (tip, actions); turns: the same for the page before and after, None where there is none."""
        row = self.rows - 1
        self.button("retour", (row, 0, 3, 1), "retour", "Retour", *back)
        if home:
            self.button("accueil", (row, 6, 3, 1), "onglet_accueil", "Accueil", *home)
        if love:
            self.star(row, love)
        if turns:
            for (tip_act, column, right, key) in ((turns[0], 3, False, "precedent"), (turns[1], 5, True, "suivant")):
                if tip_act:
                    self.arrow(key, (row, column), right, *tip_act)
            if page and not love:
                x, y, w, _ = self.rect((row, 4))
                self.centred(page, x, w, y + 4, MAUVE)
        elif not love:
            x, y, w, h = self.rect((row, 3, 3, 1))
            self.drawn(shared("fleurs"), x, y, w, h)

    def star(self, row, love):
        """Of a favourite game, or its shadow."""
        at = (row, 4)
        self.board(at)
        x, y, w, h = self.rect(at)
        full = image("icones/favoris")
        small = full.resize((20, 20), 0) if full.width > 24 else full
        options = {}
        for state, art in ((0, pieces.pale(small)), (1, small)):
            letters, far = self.font.picture(f"etoile_{state}", lambda art=art: art, y + (h - art.height // 2) // 2)
            gap = (w - art.width // 2) // 2
            options[state] = (self.font.move(gap) + letters, gap + far)
        self.choice(f"h.etoile{row}.@f", x, options)
        for state, (tip, act) in enumerate(love):
            self.place("favori", at, tip, act, when=[says("f", state)], state=state)

    # ------------------------------------------------------------------ what it gives to the menu plugin
    def content(self):
        if getattr(self, "second", None):
            self.typed(*self.second[:3], PINK)
        return {"size": 9 * self.rows, "name": self.written(), "items": self.items}


def words(font, name, wide):
    """A name on one line, or on two: cut at a space or a hyphen."""
    if font.wide(name) <= wide:
        return [name]
    cuts = [(name[: m.end()].strip(), name[m.end() :]) for m in re.finditer("[ -]", name)]
    fits = [cut for cut in cuts if max(map(font.wide, cut)) <= wide]
    if not fits:
        font.faults.append(f"« {name} » is too long for its card: give its sheet a « short » name")
        return [name]
    return list(min(fits, key=lambda cut: max(map(font.wide, cut))))


def brief(font, name, short, wide):
    """A name on one line: the whole of it, or the short one of its sheet."""
    for text in (name, short):
        if text and font.wide(text) <= wide:
            return text
    font.faults.append(f"« {name} » takes {font.wide(name)} pixels and its card has {wide}: give its sheet a short name")
    return name


lore = lambda text, wide=44: textwrap.wrap(text, wide)
