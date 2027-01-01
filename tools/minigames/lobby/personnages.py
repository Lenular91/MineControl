"""The characters of the server: their clothes are painted here, their hats and tools are small models.

A character is a mannequin of the game. Its profile names a skin of our own pack, so nothing is fetched from
anywhere; what it wears on the head or holds is a sheet of paper that looks like something else (item_model).
"""

from random import Random

from rendu.fenetres import light as light_file

SKIN, ITEM = "minijeux:entity/npc/", "minijeux:npc/"
INK, SNOW = (24, 18, 32), (250, 246, 244)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


GRAIN = 0.05
dark = lambda col, t=0.35: mix(col, INK, round(t / GRAIN) * GRAIN)  # few shades: a small picture
light = lambda col, t=0.3: mix(col, (255, 255, 255), t)

# part: (its corner on the skin, the one of what is worn over it, width, height, depth)
PARTS = {
    "head": ((0, 0), (32, 0), 8, 8, 8),
    "body": ((16, 16), (16, 32), 8, 12, 4),
    "arm_r": ((40, 16), (40, 32), 4, 12, 4),
    "arm_l": ((32, 48), (48, 48), 4, 12, 4),
    "leg_r": ((0, 16), (0, 32), 4, 12, 4),
    "leg_l": ((16, 48), (0, 48), 4, 12, 4),
}
SIDES = ("right", "front", "left", "back")
ARMS, LEGS = ("arm_r", "arm_l"), ("leg_r", "leg_l")


def corner(part, side, over=False):
    """The place of a face on the skin, and its size."""
    base, worn, w, h, d = PARTS[part]
    u, v = worn if over else base
    return {
        "right": (u, v + d, d, h),
        "front": (u + d, v + d, w, h),
        "left": (u + d + w, v + d, d, h),
        "back": (u + 2 * d + w, v + d, w, h),
        "top": (u + d, v, w, d),
        "bottom": (u + d + w, v, w, d),
    }[side]


class Skin:
    def __init__(self, seed):
        from PIL import Image

        self.im, self.random = Image.new("RGBA", (64, 64)), Random(seed)

    def dot(self, part, side, x, y, col, over=False):
        u, v, w, h = corner(part, side, over)
        if 0 <= x < w and 0 <= y < h:
            self.im.putpixel((u + x, v + y), (*col, 255))

    def fill(self, part, col, rows=None, over=False, sides=SIDES, grain=0.05, ends=True):
        """A plain cloth: a little grain, darker at the bottom and on the edges."""
        for side in (*sides, *(("top", "bottom") if ends else ())):
            _, _, w, h = corner(part, side, over)
            for y in range(h):
                if side in SIDES and rows and y not in rows:
                    continue
                for x in range(w):
                    shade = self.random.random() * grain
                    if side in SIDES:
                        shade += 0.10 * y / h + (0.07 if x in (0, w - 1) else 0)
                    if side in ("back", "bottom"):
                        shade += 0.05
                    self.dot(part, side, x, y, dark(col, shade), over)

    def ring(self, part, y, col, over=False):
        """A line all around."""
        for side in SIDES:
            for x in range(corner(part, side)[2]):
                self.dot(part, side, x, y, col, over)

    # ------------------------------------------------------------------ the face
    def head(self, flesh, hair, eyes=(58, 38, 30), fringe=1, back=8, brow=None):
        """fringe, back: how far the hair comes down on the front and on the back."""
        self.fill("head", flesh, grain=0.03)
        for side, low in (("front", fringe), ("right", 4), ("left", 4), ("back", back)):
            for y in range(low):
                for x in range(8):
                    self.dot("head", side, x, y, dark(hair, self.random.random() * 0.25))
        for side, front in (("right", 7), ("left", 0)):  # in front of the ears
            for y in range(4, 5):
                self.dot("head", side, front, y, dark(hair, 0.1))
            for y in range(4, back):
                for k in range(3):
                    self.dot("head", side, k if front else 7 - k, y, dark(hair, self.random.random() * 0.25))
        for x in range(8):
            for y in range(8):
                self.dot("head", "top", x, y, dark(hair, self.random.random() * 0.2))
        for a, b in ((1, 2), (6, 5)):  # white, then the eye itself
            self.dot("head", "front", a, 4, SNOW)
            self.dot("head", "front", b, 4, eyes)
        for x in (1, 2, 5, 6):
            self.dot("head", "front", x, 3, brow or dark(hair, 0.2))
        self.dot("head", "front", 3, 5, dark(flesh, 0.10))
        self.dot("head", "front", 4, 5, dark(flesh, 0.14))
        self.dot("head", "front", 3, 6, dark(mix(flesh, (190, 70, 70), 0.4), 0.12))
        self.dot("head", "front", 4, 6, dark(mix(flesh, (190, 70, 70), 0.4), 0.12))

    # ------------------------------------------------------------------ the clothes
    def kimono(self, cloth, lining, sash, trousers, flesh, sandal=(120, 82, 52), pattern=None):
        """Crossed over the chest, wide sleeves, a sash with its knot at the back, wide trousers."""
        self.fill("body", cloth)
        for y in range(7):  # left side over the right one
            for x in range(8):
                edge = 5 - y
                if x == edge or x == 2 + y and y < 3:
                    self.dot("body", "front", x, y, lining)
                elif 2 + y < x < edge:
                    self.dot("body", "front", x, y, dark(flesh, 0.05))
        self.dot("body", "front", 3, 0, dark(flesh, 0.12))
        self.dot("body", "front", 4, 0, dark(flesh, 0.12))
        for x in range(2, 6):
            self.dot("body", "back", x, 0, lining)
        for y in (7, 8, 9):
            self.ring("body", y, dark(sash, {7: 0, 8: 0.08, 9: 0.28}[y]))
        for x, y in (
            (2, 6),
            (3, 6),
            (4, 6),
            (5, 6),
            (2, 7),
            (5, 7),
            (3, 8),
            (4, 8),
            (3, 9),
            (4, 10),
            (3, 11),
            (4, 11),
        ):
            self.dot("body", "back", x, y, light(sash, 0.22), over=True)
        for arm in ARMS:
            self.fill(arm, flesh, grain=0.03)
            self.fill(arm, cloth, rows=range(0, 8))
            self.fill(arm, cloth, rows=range(2, 9), over=True, ends=False)  # the wide part of the sleeve
            self.ring(arm, 8, lining, over=True)
        for leg in LEGS:
            self.fill(leg, trousers)
            self.fill(leg, trousers, rows=range(0, 10), over=True, ends=False)
            for side in ("front", "back"):  # pleats
                for y in range(10):
                    for x in (1, 3):
                        self.dot(leg, side, x, y, dark(trousers, 0.28 + 0.01 * y), over=True)
            for side in SIDES:
                for x in range(4):
                    self.dot(leg, side, x, 10, SNOW)
                    self.dot(leg, side, x, 11, sandal)
            self.dot(leg, "front", 1, 10, sandal)
            for x in range(4):
                for y in range(4):
                    self.dot(leg, "bottom", x, y, sandal)
        for part, side, x, y, col in pattern or ():
            over = part in ARMS or part in LEGS
            self.dot(part, side, x, y, col, over)

    def flower(self, part, side, x, y, col, over=False):
        for a, b in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            self.dot(part, side, x + a, y + b, col, over)
        self.dot(part, side, x, y, (255, 224, 130), over)


# ---------------------------------------------------------------------- who they are
FLESH, TAN, PALE = (232, 184, 148), (206, 150, 112), (248, 214, 192)
BLACK, GREY, WHITE = (40, 32, 40), (150, 146, 152), (232, 230, 232)
GOLD, LEATHER, IRON = (232, 186, 82), (122, 80, 50), (104, 108, 122)


def merchant(col, seed=1):
    """Under a straw hat: the kimono of the team, a gold sash and a small moustache."""
    s = Skin(seed)
    s.head(FLESH, (62, 42, 36), fringe=2, back=6)
    for x in (2, 3, 4, 5):
        s.dot("head", "front", x, 6, (62, 42, 36))
    s.dot("head", "front", 3, 7, (62, 42, 36))
    s.dot("head", "front", 4, 7, (62, 42, 36))
    s.kimono(col, SNOW, GOLD, dark(col, 0.62), FLESH)
    for x, y in ((1, 4), (6, 5)):  # the crest of the house
        s.dot("body", "front", x, y, light(col, 0.75))
    for x, y in ((3, 2), (4, 2), (2, 3), (5, 3), (3, 4), (4, 4), (3, 3), (4, 3)):
        s.dot("body", "back", x, y, light(col, 0.75) if (x, y) not in ((3, 3), (4, 3)) else GOLD)
    for x, y in ((6, 9), (6, 10), (7, 10), (6, 11), (7, 11), (7, 9)):  # a purse at the belt
        s.dot("body", "front", x, y, LEATHER if y > 9 else GOLD, over=True)
    return s.im


def smith(col, seed=2):
    """Bare arms, a leather apron, soot, and the headband of the team."""
    s = Skin(seed)
    s.head(TAN, BLACK, fringe=1, back=5)
    for side, xs in (("front", range(8)), ("right", (5, 6, 7)), ("left", (0, 1, 2))):  # a thick beard
        for x in xs:
            for y in (6, 7):
                if not (side == "front" and y == 6 and x in (3, 4)):
                    s.dot("head", side, x, y, dark(BLACK, s.random.random() * 0.3))
    for x in range(1, 7):
        s.dot("head", "front", x, 7, BLACK, over=True)
    s.ring("head", 1, light(col, 0.12), over=True)
    s.ring("head", 2, dark(col, 0.12), over=True)
    for x, y in ((3, 1), (4, 1), (3, 2), (4, 2)):
        s.dot("head", "front", x, y, SNOW, over=True)
    for x, y in ((3, 3), (5, 3), (2, 4), (5, 4), (2, 5), (6, 5)):  # the ends of its knot
        s.dot("head", "back", x, y, col, over=True)
    s.fill("body", dark(col, 0.25))
    for y in range(3):
        for x in range(2 + y // 2, 6 - y // 2):
            s.dot("body", "front", x, y, TAN)
    for arm in ARMS:
        s.fill(arm, TAN, grain=0.05)
        s.fill(arm, dark(col, 0.25), rows=range(0, 3))
        s.fill(arm, SNOW, rows=(8, 9), ends=False)  # strips of cloth around the wrists
        for side in SIDES:
            s.dot(arm, side, s.random.randrange(4), 5, dark(TAN, 0.3))
    for y in range(3, 12):  # the apron
        for x in range(1, 7):
            s.dot("body", "front", x, y, dark(LEATHER, 0.03 * y + s.random.random() * 0.12), over=True)
    for y in range(3):
        s.dot("body", "front", 1, y, LEATHER, over=True)
        s.dot("body", "front", 6, y, LEATHER, over=True)
        s.dot("body", "back", 1 + y, y, LEATHER, over=True)
        s.dot("body", "back", 6 - y, y, LEATHER, over=True)
    s.ring("body", 7, dark(LEATHER, 0.45), over=True)
    for x, y in ((3, 9), (4, 9), (3, 10), (4, 10), (5, 9), (2, 9)):  # a pocket
        s.dot("body", "front", x, y, dark(LEATHER, 0.42), over=True)
    for leg in LEGS:
        s.fill(leg, (70, 62, 78))
        s.fill(leg, SNOW, rows=(7, 8, 9), ends=False)
        s.ring(leg, 8, dark(SNOW, 0.2))
        s.fill(leg, (90, 58, 40), rows=(10, 11), ends=False)
        for x in range(4):  # the apron comes down to the knees
            for y in range(4):
                s.dot(leg, "front", x, y, dark(LEATHER, 0.3 + s.random.random() * 0.1), over=True)
    return s.im


def samurai(seed=3, red=(164, 34, 38), lace=GOLD):
    """The guard of the pagoda: plates of red lacquer laced in gold, a mask under the helmet."""
    s = Skin(seed)
    s.head(FLESH, BLACK, fringe=1, back=8)
    for side, xs in (("front", range(8)), ("right", range(4, 8)), ("left", range(0, 4))):  # the mask
        for x in xs:
            for y in (5, 6, 7):
                s.dot("head", side, x, y, dark((120, 24, 30), 0.1 * (y - 5)), over=side == "front")
    for x in (2, 3, 4, 5):
        s.dot("head", "front", x, 6, SNOW if x in (2, 5) else INK, over=True)
    s.dot("head", "front", 3, 5, GOLD, over=True)
    s.dot("head", "front", 4, 5, GOLD, over=True)
    s.fill("body", (44, 36, 52))
    s.fill("body", red, rows=range(1, 8), over=True, ends=False)
    for y in (3, 6):
        s.ring("body", y, dark(red, 0.5), over=True)
        for side in SIDES:
            for x in range(0, corner("body", side)[2], 2):
                s.dot("body", side, x, y, lace, over=True)
    for x, y in ((3, 1), (4, 1), (2, 2), (5, 2), (3, 2), (4, 2)):
        s.dot("body", "front", x, y, lace, over=True)
    s.ring("body", 8, SNOW, over=True)
    s.ring("body", 9, dark(SNOW, 0.15), over=True)
    for y in (10, 11):
        for side in SIDES:
            for x in range(corner("body", side)[2]):
                s.dot("body", side, x, y, red if (x + y) % 3 else lace, over=True)
    for arm in ARMS:
        s.fill(arm, (44, 36, 52))
        s.fill(arm, red, rows=range(0, 5), over=True)  # the plate of the shoulder
        for side in SIDES:
            for x in range(4):
                s.dot(arm, side, x, 2, lace if x % 2 else dark(red, 0.4), over=True)
                s.dot(arm, side, x, 4, lace, over=True)
        s.fill(arm, IRON, rows=(7, 8, 9), ends=False)
        s.ring(arm, 8, dark(IRON, 0.4))
        s.fill(arm, LEATHER, rows=(10, 11), ends=False)
    for leg in LEGS:
        s.fill(leg, (56, 44, 62))
        s.fill(leg, red, rows=range(0, 5), over=True, ends=False)
        for side in SIDES:
            for x in range(4):
                s.dot(leg, side, x, 2, lace if x % 2 else dark(red, 0.4), over=True)
                s.dot(leg, side, x, 4, lace, over=True)
        s.fill(leg, IRON, rows=(6, 7, 8, 9), ends=False)
        s.ring(leg, 6, lace)
        for x in range(4):
            for side in SIDES:
                s.dot(leg, side, x, 10, SNOW)
                s.dot(leg, side, x, 11, (120, 82, 52))
    return s.im


def tea_lady(seed=4):
    """The tea house: a pink kimono with blossoms, a wide green sash, her hair in a bun."""
    pink, green = (240, 150, 186), (92, 146, 112)
    s = Skin(seed)
    s.head(PALE, (52, 34, 44), eyes=(92, 58, 44), fringe=2, back=7)
    for x in (0, 7):
        for y in range(2, 6):
            s.dot("head", "front", x, y, (52, 34, 44))
    for x in (1, 6):
        s.dot("head", "front", x, 5, (250, 178, 178))
    for x in (3, 4):
        s.dot("head", "front", x, 6, (206, 62, 78))
    s.kimono(pink, SNOW, green, pink, PALE)
    for side, x, y in (("front", 1, 3), ("front", 6, 5), ("back", 2, 3), ("back", 6, 4)):
        s.flower("body", side, x, y, SNOW)
    for leg, x, y in (("leg_r", 1, 4), ("leg_l", 2, 7), ("leg_l", 1, 1), ("leg_r", 2, 8)):
        s.flower(leg, "front", x, y, SNOW, over=True)
        s.flower(leg, "back", 3 - x, y, SNOW, over=True)
    for arm in ARMS:
        for side, y in (("front", 5), ("right", 6), ("left", 4), ("back", 6)):
            s.flower(arm, side, 2, y, SNOW, over=True)
    s.ring("body", 8, (246, 206, 116))
    return s.im


def master(seed=5):
    """The old man of the dojo: white hair, a black coat over white, a red belt."""
    s = Skin(seed)
    s.head((226, 180, 150), WHITE, fringe=0, back=7, brow=WHITE)
    for x in (1, 6):
        s.dot("head", "front", x, 4, dark((226, 180, 150), 0.12))  # eyes almost closed
    for x in (0, 1, 6, 7):
        s.dot("head", "front", x, 3, WHITE, over=True)
    for x in range(1, 7):
        s.dot("head", "front", x, 6, WHITE, over=True)
        s.dot("head", "front", x, 7, dark(WHITE, 0.08), over=True)
    s.kimono(WHITE, (200, 196, 206), (170, 36, 42), (70, 66, 84), (226, 180, 150))
    coat = (48, 42, 62)
    for y in range(12):  # open on the white
        for side in ("right", "left", "back"):
            for x in range(corner("body", side)[2]):
                s.dot("body", side, x, y, dark(coat, s.random.random() * 0.2), over=True)
        for x in (0, 1, 6, 7):
            s.dot("body", "front", x, y, GOLD if x in (1, 6) else coat, over=True)
    for a, b in ((3, 2), (4, 2), (2, 3), (5, 3), (2, 4), (5, 4), (3, 5), (4, 5)):
        s.dot("body", "back", a, b, GOLD, over=True)
    for arm in ARMS:
        s.fill(arm, coat, rows=range(0, 8), over=True)
        s.ring(arm, 8, GOLD, over=True)
    return s.im


def ronin(col, hair, seed):
    """The two rivals of the ring: short armour over the clothes of their clan."""
    s = Skin(seed)
    s.head(FLESH, hair, eyes=dark(col, 0.2), fringe=2, back=8)
    s.dot("head", "front", 2, 2, FLESH)
    s.dot("head", "front", 5, 2, FLESH)
    s.kimono(dark(col, 0.12), light(col, 0.7), (54, 44, 62), (52, 46, 66), FLESH)
    s.ring("head", 1, col, over=True)
    s.dot("head", "front", 3, 1, GOLD, over=True)
    s.dot("head", "front", 4, 1, GOLD, over=True)
    for y in range(3, 7):  # a plate on the heart
        for x in range(4, 8):
            s.dot("body", "front", x, y, dark(IRON, 0.05 * y + 0.2 * (x in (4, 7))), over=True)
    for k in range(8):
        s.dot("body", "front", k, max(0, 6 - k), LEATHER, over=True)
        s.dot("body", "back", k, min(6, k), LEATHER, over=True)
    s.dot("body", "front", 5, 4, light(col, 0.3), over=True)
    s.dot("body", "front", 6, 5, light(col, 0.3), over=True)
    s.fill("arm_r", IRON, rows=range(0, 4), over=True)
    for side in SIDES:
        for x in range(4):
            s.dot("arm_r", side, x, 1, col, over=True)
            s.dot("arm_r", side, x, 3, dark(IRON, 0.5), over=True)
    for arm in ARMS:  # strips of cloth from the wrist to the elbow
        for y in (9, 10):
            s.ring(arm, y, dark(SNOW, 0.12 if y % 2 else 0.25))
    return s.im


# The guides of the lobby (guides.py), one for each family of games
def ninja(seed=31):
    """Only the eyes are seen; an orange scarf and a belt of the same colour."""
    cloth, orange = (44, 42, 58), (255, 148, 70)
    s = Skin(seed)
    s.head(TAN, cloth, eyes=(60, 44, 40), fringe=3, back=8)
    for side in ("right", "left"):
        for x in range(8):
            for y in range(8):
                s.dot("head", side, x, y, dark(cloth, s.random.random() * 0.2))
    for x in range(8):
        for y in (5, 6, 7):  # the mask
            s.dot("head", "front", x, y, dark(cloth, 0.05 * (y - 4)))
    s.ring("head", 1, orange, over=True)
    s.ring("head", 2, dark(orange, 0.2), over=True)
    for x in (3, 4):
        s.dot("head", "front", x, 1, IRON, over=True)
        s.dot("head", "front", x, 2, light(IRON, 0.3), over=True)
    s.fill("body", cloth)
    for y in range(6):  # crossed, darker than the rest
        s.dot("body", "front", 5 - y if y < 6 else 0, y, dark(cloth, 0.45))
        s.dot("body", "front", min(7, 2 + y), y, dark(cloth, 0.3))
    for y, t in ((0, 0), (1, 0.15)):  # the scarf
        s.ring("body", y, dark(orange, t), over=True)
    for y in range(2, 8):
        s.dot("body", "back", 2, y, dark(orange, 0.04 * y), over=True)
        s.dot("body", "back", 3, y, dark(orange, 0.1 + 0.04 * y), over=True)
    s.ring("body", 8, orange, over=True)
    s.ring("body", 9, dark(orange, 0.28), over=True)
    for k in range(8):  # the strap of the sword
        s.dot("body", "front", k, min(7, k + 1), LEATHER, over=True)
    for arm in ARMS:
        s.fill(arm, cloth)
        s.fill(arm, IRON, rows=(7, 8), over=True, ends=False)
        s.fill(arm, TAN, rows=(10, 11), ends=False)
        s.ring(arm, 9, dark(cloth, 0.4))
    for leg in LEGS:
        s.fill(leg, cloth)
        for y in (6, 7, 8, 9):
            s.ring(leg, y, dark(cloth, 0.3 if y % 2 else 0.1))
        s.ring(leg, 11, dark(cloth, 0.55))
    return s.im


def pilgrim(seed=32):
    """A monk on the road: a sky blue robe over white, a big string of wooden beads, a shaved head."""
    robe, under = (104, 158, 190), (238, 232, 222)
    s = Skin(seed)
    s.head(TAN, dark(TAN, 0.15), fringe=0, back=2, brow=(70, 54, 46))
    s.kimono(under, SNOW, LEATHER, under, TAN)
    for y in range(12):  # the robe leaves one shoulder bare
        for side in ("right", "left", "back"):
            for x in range(corner("body", side)[2]):
                if side != "right" or y > 2:
                    s.dot("body", side, x, y, dark(robe, s.random.random() * 0.15 + 0.01 * y), over=True)
        for x in range(8):
            if x >= 5 - y:
                s.dot("body", "front", x, y, dark(robe, s.random.random() * 0.15 + 0.01 * y), over=True)
    for x, y in ((1, 1), (1, 3), (2, 4), (3, 5), (4, 5), (5, 4), (6, 3), (6, 1)):
        s.dot("body", "front", x, y, LEATHER if (x + y) % 2 else dark(LEATHER, 0.3), over=True)
    s.fill("arm_l", robe, rows=range(0, 8), over=True)
    s.ring("arm_l", 8, dark(robe, 0.3), over=True)
    for leg in LEGS:
        s.fill(leg, robe, rows=range(0, 6), over=True, ends=False)
        s.ring(leg, 6, dark(robe, 0.3), over=True)
    return s.im


def fox(seed=33):
    """The spirit of the shrine: white hair, golden eyes, red marks, a violet kimono over a white one."""
    violet, red = (132, 84, 186), (206, 52, 62)
    s = Skin(seed)
    s.head(PALE, WHITE, eyes=(240, 178, 50), fringe=2, back=8, brow=WHITE)
    for x in (0, 7):
        for y in range(2, 7):
            s.dot("head", "front", x, y, dark(WHITE, 0.05))
        s.dot("head", "front", x and 6, 5, red)  # a stroke under each eye
    s.dot("head", "front", 3, 2, red)
    s.dot("head", "front", 4, 2, red)
    s.dot("head", "front", 3, 6, red)
    s.dot("head", "front", 4, 6, red)
    s.kimono(violet, SNOW, GOLD, SNOW, PALE)
    for side, x, y in (("front", 1, 3), ("front", 6, 5), ("back", 2, 3), ("back", 6, 4)):
        s.flower("body", side, x, y, light(violet, 0.65))
    for arm in ARMS:
        for side, y in (("front", 5), ("right", 6), ("left", 4), ("back", 6)):
            s.flower(arm, side, 2, y, light(violet, 0.65), over=True)
    for leg in LEGS:
        s.fill(leg, violet, rows=range(0, 9), over=True, ends=False)
        for y in range(9):
            s.dot(leg, "front", 2 if leg == "leg_l" else 1, y, SNOW, over=True)
    return s.im


def craftsman(seed=34):
    """The workshop: a short coat of gold, an apron with spots of every paint."""
    s = Skin(seed)
    col = (226, 176, 62)
    s.head(FLESH, (84, 56, 40), fringe=2, back=6)
    s.kimono(col, SNOW, (70, 62, 78), (74, 84, 120), FLESH)
    s.ring("head", 1, SNOW, over=True)
    s.ring("head", 2, dark(SNOW, 0.15), over=True)
    for x in (1, 4, 6):
        s.dot("head", "front", x, 1, (54, 96, 200), over=True)
    for y in range(4, 12):
        for x in range(1, 7):
            s.dot("body", "front", x, y, dark((206, 186, 158), 0.02 * y + s.random.random() * 0.06), over=True)
    for leg in LEGS:
        for x in range(4):
            for y in range(4):
                s.dot(leg, "front", x, y, dark((206, 186, 158), 0.1), over=True)
    paints = ((226, 72, 76), (72, 150, 226), (110, 190, 96), (246, 150, 196), (255, 204, 70))
    for k in range(13):  # the spots
        x, y = s.random.randrange(1, 7), s.random.randrange(4, 12)
        s.dot("body", "front", x, y, paints[k % 5], over=True)
    for k, leg in enumerate((*LEGS, *LEGS)):
        s.dot(leg, "front", s.random.randrange(4), s.random.randrange(4), paints[k], over=True)
    for k, arm in enumerate(ARMS):
        s.dot(arm, "front", 1 + k, 9, paints[k])
    return s.im


TEAM = {"rouge": (196, 48, 46), "bleu": (56, 98, 196), "vert": (74, 154, 70), "jaune": (222, 170, 44)}


def skins():
    """name -> picture."""
    out = {}
    for k, (team, col) in enumerate(TEAM.items()):
        out[f"marchand_{team}"] = merchant(col, 10 + k)
        out[f"forgeron_{team}"] = smith(col, 20 + k)
    out |= {"gardien": samurai(), "marchande": tea_lady(), "maitre": master()}
    out |= {"ninja": ninja(), "moine": pilgrim(), "kitsune": fox(), "artisan": craftsman()}
    out["samourai"] = samurai(30, (46, 44, 66), (255, 107, 126))
    out["akane"] = ronin((198, 44, 48), (70, 24, 28), 6)
    out["aoi"] = ronin((54, 96, 200), (30, 34, 58), 7)
    return out


# ---------------------------------------------------------------------- hats and tools
# Each is made of boxes: (from, to, material[, (axis, angle)]). On a head, whose box goes from 1.6 to 14.4
# on each axis, north is the face. In a hand, the thing stands along y and the fist closes on y = 1.
MATERIALS = {
    "paille": ((222, 190, 118), (196, 158, 86)),
    "paille2": ((204, 168, 98), (176, 138, 74)),
    "nuit": ((52, 66, 122), (38, 48, 96)),
    "nuit2": ((70, 88, 156), (52, 66, 122)),
    "laque": ((172, 36, 40), (138, 26, 34)),
    "laque2": ((66, 40, 58), (48, 30, 46)),
    "or": ((246, 204, 96), (214, 162, 62)),
    "acier": ((226, 232, 240), (190, 198, 212)),
    "fer": ((112, 116, 130), (88, 92, 106)),
    "bois": ((136, 92, 58), (108, 70, 44)),
    "tresse": ((44, 36, 50), (222, 216, 226)),
    "cheveux": ((56, 36, 46), (42, 26, 36)),
    "cheveux2": ((78, 28, 32), (58, 20, 26)),
    "blanc": ((240, 238, 240), (214, 212, 220)),
    "rose": ((250, 164, 200), (236, 128, 176)),
    "ruban": ((206, 48, 52), (170, 34, 42)),
    "noir": ((26, 20, 28), (14, 10, 16)),
    "papier": ((236, 226, 200), (214, 200, 168)),
    "encre": ((168, 22, 30), (124, 14, 24)),
    "verre": ((255, 246, 190), (255, 226, 130)),
    "cuivre": ((214, 122, 84), (176, 92, 64)),
    "peinture": ((72, 150, 226), (50, 120, 200)),
}
STEP, ROW = 4, 8  # dots of a side of the square of a material; how many of them on a line of the picture


def cloth():
    """The colours of the models, one square each."""
    from PIL import Image

    im, r = Image.new("RGBA", (STEP * ROW, STEP * ROW)), Random(8)
    for k, (a, b) in enumerate(MATERIALS.values()):
        for x in range(STEP):
            for y in range(STEP):
                col = a if (x + y) % 2 == 0 or r.random() < 0.3 else mix(a, b, 0.75)
                im.putpixel((STEP * (k % ROW) + x, STEP * (k // ROW) + y), (*col, 255))
    return im


def round_layer(y, tall, r, material, flat=1.0):
    """An octagon around the middle of the head: two bars and the same two, turned."""
    half, out = r * 0.414, []
    for k, turn in enumerate((None, ("y", 45))):
        for j, (a, b) in enumerate(((r, half), (half, r))):
            lift = 0.012 * (2 * k + j)  # never two faces in the same place
            out.append(
                ((8 - a, y - lift, 8 - b * flat), (8 + a, y + tall + lift, 8 + b * flat), material, turn)
            )
    return out


def straw_hat(a, b, knot):
    """A wide cone."""
    out = []
    for k, r in enumerate((13, 11, 9, 7, 5, 3)):
        out += round_layer(12.6 + 0.95 * k, 0.95, r, (a, b)[k % 2])
    return [*out, ((7, 18.2, 7), (9, 19.2, 9), knot)]


def helmet():
    """A samurai's: a bowl, plates down to the neck, golden horns."""
    red, steel, gold = "laque", "laque2", "or"
    return [
        ((0.6, 11, 0.6), (15.4, 15.6, 15.4), steel),
        ((2, 15.6, 2), (14, 17.2, 14), steel),
        ((4.5, 17.2, 4.5), (11.5, 18.2, 11.5), steel),
        ((7, 18.2, 7), (9, 19.4, 9), gold),
        *(((x, 11.2, 0.3), (x + 0.6, 17.4, 15.7), gold) for x in (4.2, 7.7, 11.2)),
        ((0, 10.6, -2.2), (16, 11.6, 1), red),  # over the eyes
        ((0, 11.6, -0.4), (16, 12.5, 0.6), gold),
        *(  # down to the neck, wider and wider
            box
            for k in range(3)
            for box in (
                ((-0.6 - k, 8.4 - 2.7 * k, 15 + k), (16.6 + k, 11 - 2.7 * k, 16 + k), (red, steel)[k % 2]),
                ((-0.6 - k, 8.4 - 2.7 * k, 4), (0.4 - k, 11 - 2.7 * k, 15 + k), (red, steel)[k % 2]),
                ((15.6 + k, 8.4 - 2.7 * k, 4), (16.6 + k, 11 - 2.7 * k, 15 + k), (red, steel)[k % 2]),
            )
        ),
        ((-2.4, 9.4, 1.6), (-0.4, 13.4, 4), gold),
        ((16.4, 9.4, 1.6), (18.4, 13.4, 4), gold),
        ((6.4, 12, -1.6), (9.6, 15.2, -0.4), gold),
        ((7.2, 12.8, -1.9), (8.8, 14.4, -1.6), red),
        ((4.4, 13, -1.3), (6, 23, -0.7), gold, ("z", 22.5)),
        ((10, 13, -1.3), (11.6, 23, -0.7), gold, ("z", -22.5)),
    ]


def bun():
    """Her hair, held by a comb with a flower."""
    return [
        ((3.4, 13.6, 8.4), (12.6, 18.4, 15.6), "cheveux"),
        ((4.6, 18.4, 9.6), (11.4, 19.8, 14.4), "cheveux"),
        ((1.2, 15.6, 11.6), (14.8, 16.4, 12.4), "or"),
        ((14.6, 14.8, 11), (15.8, 17.2, 13), "ruban"),
        ((13.6, 11, 1.2), (15.6, 14.6, 4.8), "rose"),
        ((13.8, 12, 0.2), (15.4, 13.6, 5.8), "rose"),
        ((15.4, 12, 2.2), (16.1, 13.6, 3.8), "or"),
        ((14.6, 8.6, 2.6), (15, 11, 3), "or"),
        ((14.4, 7.4, 2.4), (15.2, 8.6, 3.2), "rose"),
    ]


def beard():
    """The master's, down to the belt, and his topknot."""
    return [
        ((3.6, 0.4, 0.2), (12.4, 3.4, 2), "blanc"),
        ((4.4, -2.8, 0.1), (11.6, 0.4, 1.8), "blanc"),
        ((5.4, -5.8, 0), (10.6, -2.8, 1.6), "blanc"),
        ((6.8, -8.4, 0), (9.2, -5.8, 1.4), "blanc"),
        ((6, 14.4, 8), (10, 16, 12), "blanc"),
        ((6.8, 16, 8.8), (9.2, 18.6, 11.2), "blanc"),
        ((6.2, 15.6, 8.2), (9.8, 16.4, 11.8), "ruban"),
    ]


def ponytail():
    return [
        ((5, 11, 14.6), (11, 16.6, 17.2), "cheveux2"),
        ((4.6, 13, 14.2), (11.4, 14.6, 17.6), "ruban"),
        ((5.6, 4, 16.4), (10.4, 12.4, 18.6), "cheveux2"),
        ((6.4, -2, 17), (9.6, 4, 18.8), "cheveux2"),
        ((10.8, 6, 16.8), (12.4, 14, 17.2), "ruban", ("z", 22.5)),
        ((3.6, 6, 16.8), (5.2, 14, 17.2), "ruban", ("z", -22.5)),
    ]


def katana():
    return [
        ((7.3, -3, 7.2), (8.7, 4, 8.8), "tresse"),
        ((7.2, -3.8, 7.1), (8.8, -3, 8.9), "or"),
        ((6.4, 4, 6.2), (9.6, 4.8, 9.8), "or"),
        ((7.6, 4.8, 7.2), (8.4, 14, 8.8), "acier"),
        ((7.6, 13.9, 7.5), (8.4, 20, 9.1), "acier"),
        ((7.6, 19.9, 8.1), (8.4, 22.4, 9.2), "acier"),
    ]


def hammer():
    return [
        ((7.2, -3, 7.2), (8.8, 11, 8.8), "bois"),
        ((5.4, 9.6, 3), (10.6, 14.6, 13), "fer"),
        ((5, 9.2, 2), (11, 15, 4), "acier"),
        ((5, 9.2, 12), (11, 15, 14), "acier"),
        ((7, 14.6, 7), (9, 15.6, 9), "or"),
    ]


def ears():
    """Those of a fox, and its mask pushed to the side of the head."""
    out = []
    for x in (1.4, 10.6):
        out += [
            ((x, 14, 5.6), (x + 4, 16.4, 8), "blanc"),
            ((x + 0.6, 16.4, 5.9), (x + 3.4, 18.6, 7.7), "blanc"),
            ((x + 1.3, 18.6, 6.2), (x + 2.7, 20.4, 7.4), "ruban"),
            ((x + 1, 14.6, 5.3), (x + 3, 18, 5.7), "rose"),
        ]
    return [
        *out,
        ((15, 6.4, 2.4), (16.4, 14.6, 10), "blanc"),
        ((16.4, 7, 4.4), (18, 10, 8), "blanc"),
        ((18, 7.6, 5.6), (18.6, 8.8, 6.8), "noir"),
        ((16.3, 11, 3.2), (16.7, 12, 5.2), "ruban"),
        ((16.3, 11, 7.2), (16.7, 12, 9.2), "ruban"),
        ((15.1, 14.6, 2.6), (16.3, 17, 4.4), "ruban"),
        ((15.1, 14.6, 8), (16.3, 17, 9.8), "ruban"),
    ]


def staff():
    """A pilgrim's: a long stick and rings of brass that sound at each step."""
    return [
        ((7.3, -14, 7.3), (8.7, 20, 8.7), "bois"),
        ((7, 20, 7), (9, 21.4, 9), "or"),
        ((4.4, 21.4, 7.4), (11.6, 22.6, 8.6), "or"),
        ((4.4, 22.6, 7.4), (5.6, 27, 8.6), "or"),
        ((10.4, 22.6, 7.4), (11.6, 27, 8.6), "or"),
        ((5.2, 27, 7.4), (10.8, 28.2, 8.6), "or"),
        ((3.2, 21.8, 6.6), (4.4, 24.6, 9.4), "cuivre"),
        ((11.6, 21.8, 6.6), (12.8, 24.6, 9.4), "cuivre"),
    ]


def star():
    """A throwing star, thin as a blade."""
    return [
        ((7.5, 2, 4), (8.5, 10, 12), "fer"),
        ((7.4, 0, 7), (8.6, 12, 9), "acier"),
        ((7.4, 5, 2), (8.6, 7, 14), "acier"),
        ((7.3, 5, 7), (8.7, 7, 9), "noir"),
    ]


def brush():
    """A large one, its hair full of blue."""
    return [
        ((7.2, -4, 7.2), (8.8, 12, 8.8), "bois"),
        ((6.8, 12, 6.8), (9.2, 14, 9.2), "or"),
        ((6.4, 14, 6.4), (9.6, 17, 9.6), "blanc"),
        ((6.6, 17, 6.6), (9.4, 20, 9.4), "peinture"),
        ((7.3, 20, 7.3), (8.7, 22, 8.7), "peinture"),
    ]


def fan():
    """A round one, of paper."""
    disc = lambda r, x, material: [
        ((8 - x, 11 - a, 8 - b), (8 + x, 11 + a, 8 + b), material)
        for a, b in ((r, r * 0.5), (r * 0.86, r * 0.82), (r * 0.5, r))
    ]
    return [
        ((7.4, -2, 7.4), (8.6, 5, 8.6), "bois"),
        *disc(6.4, 0.3, "rose"),
        *disc(4.6, 0.42, "blanc"),
        *disc(1.8, 0.54, "ruban"),
    ]


def lamp():
    """An old hand lamp, held forward."""
    return [
        ((6.9, -2.5, 6.9), (9.1, 8, 9.1), "fer"),
        ((6.4, 1.5, 6.4), (9.6, 2.4, 9.6), "laque2"),
        ((6, 8, 6), (10, 9.6, 10), "cuivre"),
        ((5.2, 9.6, 5.2), (10.8, 12.6, 10.8), "fer"),
        ((5.8, 12.6, 5.8), (10.2, 13, 10.2), "verre"),
        ((9, 5, 7.4), (9.8, 6.6, 8.6), "ruban"),
    ]


def talisman():
    """A strip of paper with its red signs, the same on both sides."""
    out = [((4.8, 0, 7.7), (11.2, 16, 8.3), "papier")]
    for a, b, c, d in (
        (5.4, 14.4, 10.6, 15.2),
        (7.5, 1.4, 8.5, 13.6),
        (5.8, 11.6, 10.2, 12.5),
        (6.4, 9, 9.6, 9.9),
        (5.6, 6.2, 10.4, 7.1),
        (5.8, 3.4, 6.7, 6.2),
        (9.3, 3.4, 10.2, 6.2),
    ):
        out.append(((a, b, 7.55), (c, d, 8.45), "encre"))
    return out


def battery():
    return [
        ((5, 2, 5), (11, 11, 11), "laque2"),
        ((4.9, 11, 4.9), (11.1, 14, 11.1), "cuivre"),
        ((6.8, 14, 6.8), (9.2, 15.4, 9.2), "acier"),
    ]


def suitcase():
    """Lying on a seat, two straps around it."""
    return [
        ((1, 0, 3.5), (15, 5, 12.5), "bois"),
        ((0.9, 2.2, 3.4), (15.1, 2.8, 12.6), "laque2"),
        ((3.4, -0.1, 3.3), (4.8, 5.1, 12.7), "noir"),
        ((11.2, -0.1, 3.3), (12.6, 5.1, 12.7), "noir"),
        ((6.4, 1.8, 2.6), (9.6, 3.2, 3.5), "cuivre"),
    ]


def named_doll():
    """A wooden doll without arms, a strip of paper around its neck: a name is on it."""
    face = [
        ((6.2, 11.6, 4.7), (7.2, 12.2, 5.2), "noir"),
        ((8.8, 11.6, 4.7), (9.8, 12.2, 5.2), "noir"),
        ((7.6, 9.9, 4.7), (8.4, 10.3, 5.2), "encre"),
    ]
    return [
        ((5.6, 0, 5.6), (10.4, 8, 10.4), "ruban"),
        ((5.4, 2.4, 5.4), (10.6, 3.2, 10.6), "or"),
        ((5, 8.4, 5), (11, 14, 11), "papier"),
        ((4.8, 13, 4.8), (11.2, 14.8, 11.2), "noir"),
        ((4.8, 9.4, 8), (11.2, 14, 11.2), "noir"),
        *face,
        ((6.8, 3.6, 5.1), (9.2, 8.2, 5.5), "blanc"),
        ((7.7, 4.2, 5), (8.3, 7.6, 5.4), "noir"),
    ]


def letter():
    return [
        ((3, 7.6, 2), (13, 8.2, 14), "papier"),
        *[((4.4, 8.1, z), (11.6 - (z * 7) % 3, 8.35, z + 0.7), "noir") for z in (3.6, 5.6, 7.6, 9.6)],
        ((10, 8.1, 11.2), (11.8, 8.4, 13), "encre"),
    ]


def fuse():
    return [
        ((6, 2, 6), (10, 5, 10), "cuivre"),
        ((6.6, 5, 6.6), (9.4, 11, 9.4), "verre"),
        ((7.6, 5, 7.6), (8.4, 11, 8.4), "ruban"),
        ((6, 11, 6), (10, 14, 10), "cuivre"),
    ]


def spool():
    """Red thread around old wood."""
    return [
        ((3, 1, 3), (13, 2.6, 13), "bois"),
        ((4.4, 2.6, 4.4), (11.6, 12, 11.6), "ruban"),
        ((4.2, 4.6, 4.2), (11.8, 5.4, 11.8), "encre"),
        ((4.2, 8.6, 4.2), (11.8, 9.4, 11.8), "encre"),
        ((3, 12, 3), (13, 13.6, 13), "bois"),
        ((7.4, 13.6, 7.4), (8.6, 40, 8.6), "ruban"),
    ]


HATS = {
    "fusible": fuse(),
    "bobine": spool(),
    "valise": suitcase(),
    "kokeshi": named_doll(),
    "lettre": letter(),
    "ofuda": talisman(),
    "pile": battery(),
    "kasa": straw_hat("paille", "paille2", "ruban"),
    "kasa_nuit": straw_hat("nuit", "nuit2", "or"),
    "casque": helmet(),
    "chignon": bun(),
    "barbe": beard(),
    "queue": ponytail(),
    "renard": ears(),
}
TOOLS = {
    "katana": katana(),
    "marteau": hammer(),
    "eventail": fan(),
    "lampe": lamp(),
    "baton": staff(),
    "shuriken": star(),
    "brosse": brush(),
}
HELD = {  # upright, a little forward
    f"{view}_{hand}hand": {"rotation": turn, "translation": move, "scale": [0.85] * 3}
    for hand in ("right", "left")
    for view, turn, move in (
        ("thirdperson", [40, -90, 0], [0, 2.7, 5.4]),
        ("firstperson", [0, -90, 25], [1, 3, 1]),
    )
}


AHEAD = {  # a lamp shows what is in front
    f"{view}person_{hand}hand": {"rotation": turn, "translation": move, "scale": [size] * 3}
    for view, turn, move, size in (
        ("third", [0, 0, 0], [0, 2, 1], 0.85),
        ("first", [-72, 0, 0], [0, 3.5, -1], 0.7),
    )
    for hand in ("right", "left")
}


def model(boxes):
    """The model of the pack: the six faces of each box show the square of its material."""
    names, faces = list(MATERIALS), ("north", "south", "east", "west", "up", "down")
    out = []
    for a, b, material, *turn in boxes:
        k = names.index(material)
        side = 16 / ROW  # a picture counts sixteen, whatever its size
        u, v = side * (k % ROW), side * (k // ROW)
        element = {
            "from": [round(q, 3) for q in a],
            "to": [round(q, 3) for q in b],
            "faces": {face: {"uv": [u, v, u + side, v + side], "texture": "#t"} for face in faces},
        }
        if turn and turn[0]:
            axis, angle = turn[0]
            middle = [8, 8, 8] if axis == "y" else [round((p + q) / 2, 3) for p, q in zip(a, b)]
            element["rotation"] = {"origin": middle, "axis": axis, "angle": angle}
        out.append(element)
    return {"textures": {"t": "minijeux:item/npc", "particle": "minijeux:item/npc"}, "elements": out}


def files():
    """path -> picture or JSON, for the pack."""
    out = {f"assets/minijeux/textures/entity/npc/{name}.png": light_file(im) for name, im in skins().items()}
    out["assets/minijeux/textures/item/npc.png"] = cloth()
    for name, boxes in {**HATS, **TOOLS}.items():
        out[f"assets/minijeux/models/npc/{name}.json"] = model(boxes) | (
            {"display": AHEAD if name == "lampe" else HELD} if name in TOOLS else {}
        )
        out[f"assets/minijeux/items/npc/{name}.json"] = {
            "model": {"type": "minecraft:model", "model": f"minijeux:npc/{name}"}
        }
    return out


# ---------------------------------------------------------------------- in the game
def worn(what):
    """An item of the equipment: one of our models, or one of the game."""
    if what in HATS or what in TOOLS:
        return f'{{id:"minecraft:paper",count:1,components:{{"minecraft:item_model":"{ITEM}{what}"}}}}'
    return f'{{id:"minecraft:{what}",count:1}}'


def profile(skin, slim=False):
    return f'profile:{{texture:"{SKIN}{skin}",model:"{"slim" if slim else "wide"}"}}'
