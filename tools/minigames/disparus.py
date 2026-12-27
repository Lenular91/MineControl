"""Who is met in Kamikakushi: the travellers of the night train, the girl on the rails, the statues, and the
one who counts. And what she shows on the whole screen: no eyes, no nose, and a mouth the wrong way."""

import math
from random import Random

from fantome import SCREEN
from fenetres import light as light_file
from personnages import ARMS, LEGS, SIDES, Skin, dark, mix

HAIR, WAX, NAVY = (16, 13, 18), (222, 220, 212), (26, 30, 48)


def counter():
    """All in white, and nothing where the face should be but a seam."""
    s = Skin(41)
    s.head(WAX, HAIR, fringe=1, back=8)
    for y in range(1, 8):
        for x in range(8):
            s.dot("head", "front", x, y, dark(WAX, 0.05 * (x in (0, 7)) + 0.02 * ((x * 3 + y) % 3)))
    for y in range(1, 8):
        s.dot("head", "front", 3, y, dark(WAX, 0.24))
        s.dot("head", "front", 4, y, dark(WAX, 0.12))
    for y in range(8):
        for x in (0, 7):
            s.dot("head", "front", x, y, HAIR)
    robe = (232, 231, 226)
    s.kimono(robe, (198, 198, 196), (206, 206, 202), robe, WAX, sandal=(60, 52, 54))
    for arm in ARMS:  # black fingers, as if they had been in ink
        for side in SIDES:
            for x in range(3):
                for y in (9, 10, 11):
                    s.dot(arm, side, x, y, dark((52, 44, 50), 0.12 * (y - 9)))
    for leg in LEGS:
        for side in SIDES:
            for x in range(4):
                for y in (8, 9):
                    s.dot(leg, side, x, y, mix(robe, (70, 56, 48), 0.3 * (y - 7)), over=True)
    return s.im


def girl():
    """The uniform of a school of 1926, bobbed hair, and eyes without any white."""
    s = Skin(42)
    flesh = (226, 212, 200)
    s.head(flesh, HAIR, eyes=(6, 5, 8), fringe=3, back=7)
    for a, b in ((1, 2), (6, 5)):
        for y in (3, 4):
            s.dot("head", "front", a, y, (8, 6, 10))
            s.dot("head", "front", b, y, (8, 6, 10))
    for x in (0, 7):
        for y in range(3, 7):
            s.dot("head", "front", x, y, HAIR)
    for x in range(2, 6):
        s.dot("head", "front", x, 6, (120, 44, 48))
    s.fill("body", NAVY, grain=0.12)
    for x in range(8):  # the collar of a sailor, a red knot
        for y in range(3):
            if y < 2 or x in (0, 1, 6, 7):
                s.dot("body", "front", x, y, (212, 210, 202) if (x + y) % 5 else (170, 168, 164))
            s.dot("body", "back", x, y, (212, 210, 202) if y < 2 else NAVY)
    for x, y in ((3, 2), (4, 2), (3, 3), (4, 3), (2, 4), (5, 4)):
        s.dot("body", "front", x, y, (150, 24, 34))
    for arm in ARMS:
        s.fill(arm, flesh, grain=0.05)
        s.fill(arm, NAVY, rows=range(0, 9), grain=0.12)
    for leg in LEGS:
        s.fill(leg, flesh, grain=0.05)
        s.fill(leg, NAVY, rows=range(0, 6), grain=0.14)
        s.fill(leg, NAVY, rows=range(0, 7), over=True, ends=False, grain=0.16)
        for side in SIDES:
            for x in range(4):
                for y in (8, 9, 10, 11):
                    s.dot(leg, side, x, y, (58, 46, 42) if y > 9 else (226, 224, 218))
    return s.im


def traveller(coat, shirt, hair, trousers, seed, tie=None):
    """Asleep on the last train: closed eyes, a coat."""
    s = Skin(seed)
    flesh = (214, 178, 150)
    s.head(flesh, hair, fringe=2, back=5)
    for x in (1, 2, 5, 6):
        s.dot("head", "front", x, 3, flesh)
        s.dot("head", "front", x, 4, dark(flesh, 0.5))
    s.fill("body", coat, grain=0.1)
    for y in range(8):
        for x in (3, 4):
            s.dot("body", "front", x, y, shirt if y < 7 else dark(coat, 0.2))
        if tie:
            s.dot("body", "front", 3 + y % 2, y, tie)
    for arm in ARMS:
        s.fill(arm, flesh, grain=0.04)
        s.fill(arm, coat, rows=range(0, 10), grain=0.1)
    for leg in LEGS:
        s.fill(leg, trousers, grain=0.1)
        for side in SIDES:
            for x in range(4):
                s.dot(leg, side, x, 11, (28, 24, 26))
    return s.im


def statue():
    """A small stone guardian of lost children, with its red bib."""
    s = Skin(45)
    stone = (134, 136, 132)
    for part in ("head", "body", *ARMS, *LEGS):
        s.fill(part, stone, grain=0.22)
    for x in (1, 2, 5, 6):
        s.dot("head", "front", x, 4, dark(stone, 0.55))
    for x in (3, 4):
        s.dot("head", "front", x, 6, dark(stone, 0.45))
    for x, y in ((0, 0), (1, 0), (6, 7), (7, 7), (7, 6)):  # moss
        s.dot("head", "front", x, y, (84, 104, 62))
    for y in range(5):
        for x in range(8):
            if abs(x - 3.5) < 4.2 - 0.5 * y:
                s.dot("body", "front", x, y, dark((168, 32, 38), 0.06 * y), over=True)
    return s.im


def _dress(im, r, step, most, tint):
    """Darkness at the edges, dirt everywhere."""
    w, h = SCREEN
    out = im.load()
    for y in range(h):
        for x in range(w):
            far = math.hypot((x - w / 2) / w, (y - h / 2) / h) * 1.5
            t = min(1, max(0, far - 0.35)) * (1.2 if step < most else 0.7)
            out[x, y] = mix(mix(out[x, y], (0, 0, 0), r.random() * 0.16), tint, min(1, t))
    return im.quantize(24).convert("RGBA")


def _hair(d, r, at, size, inner):
    w = lambda a, b: max(1, round(r.uniform(a, b) * size))
    for k in range(110):
        x = (-1 if k % 2 else 1) * (r.random() ** 0.6 * 22 + inner)
        low, turn = r.uniform(30, 72), r.uniform(-4, 4)
        d.line(
            (*at(x * 0.5, -50), *at(x, -28), *at(x + turn * 0.4, low * 0.4), *at(x + turn, low)),
            fill=mix(HAIR, (50, 44, 54), r.random() * 0.7),
            width=w(1.2, 3.2),
        )


def blank(step):
    """1: a face without a face; 2: the seam opens; 3: all of it is a mouth."""
    from PIL import Image, ImageDraw

    r = Random(50 + step)
    w, h = SCREEN
    im = Image.new("RGB", SCREEN, (5, 4, 7))
    d = ImageDraw.Draw(im)
    size = (0.66, 1.05, 1.6)[step - 1]
    cx, cy = w / 2 + (-3, 2, 0)[step - 1], h / 2 + (1, 3, 0)[step - 1]
    at = lambda x, y: (cx + x * size, cy + y * size)
    oval = lambda x, y, a, b, col: d.ellipse((*at(x - a, y - b), *at(x + a, y + b)), fill=col)
    oval(0, 0, 32, 47, (110, 108, 106))
    oval(0, -1, 29, 44, (190, 188, 180))
    oval(-2, -3, 24, 38, (220, 218, 210))
    for s in (-1, 1):  # hollows where the eyes would be
        oval(s * 12, -10, 9, 7, (198, 194, 188))
        oval(s * 12, -9, 6, 4, (186, 181, 176))
    wide = (0.8, 7, 17)[step - 1]
    side = lambda y: wide * max(0, 1 - ((y - 2) / 40) ** 2) ** 0.7  # half of the opening at that height
    rows = [y / 2 for y in range(-74, 84)]
    for part, col in ((1.25, (120, 40, 44)), (1, (12, 4, 7))):
        d.polygon([at(side(y) * part + 0.4, y) for y in rows] + [at(-side(y) * part - 0.4, y) for y in rows[::-1]], fill=col)  # fmt: skip
    if step > 1:
        for y in range(-30, 36, 5):  # teeth on both sides, up to the forehead
            for s in (-1, 1):
                a = side(y) * s
                d.polygon(
                    (
                        *at(a, y - 2),
                        *at(a, y + 2),
                        *at(a - s * wide * r.uniform(0.35, 0.62), y + r.uniform(-1, 1)),
                    ),
                    fill=mix((206, 198, 176), (150, 134, 110), r.random()),
                )
    else:
        for y in range(-28, 34, 6):  # stitches
            d.line((*at(-2.4, y), *at(2.4, y + 1.4)), fill=(96, 70, 72), width=1)
    _hair(d, r, at, size, 17)
    return _dress(im, r, step, 3, (4, 3, 8) if step < 3 else (34, 0, 6))


def smile():
    """The girl, much too close."""
    from PIL import Image, ImageDraw

    r = Random(61)
    w, h = SCREEN
    im = Image.new("RGB", SCREEN, (3, 4, 9))
    d = ImageDraw.Draw(im)
    at = lambda x, y: (w / 2 + x * 1.3, h / 2 + 1 + y * 1.3)
    oval = lambda x, y, a, b, col: d.ellipse((*at(x - a, y - b), *at(x + a, y + b)), fill=col)
    oval(0, 0, 33, 40, (128, 122, 122))
    oval(0, -1, 30, 37, (204, 196, 188))
    for s in (-1, 1):
        oval(s * 13, -7, 9.5, 11, (120, 104, 108))
        oval(s * 13, -7, 8, 9.6, (5, 4, 8))
        oval(s * 13 + 2, -10, 1.1, 1.1, (214, 220, 236))
    top, low = lambda x: 13 - 9 * (x / 23) ** 2, lambda x: 28 - 24 * (x / 23) ** 2  # from ear to ear
    for grow, col in ((1.6, (96, 24, 30)), (0, (12, 3, 6))):
        xs = [x / 2 for x in range(-46, 47)]
        d.polygon([at(x, top(x) - grow) for x in xs] + [at(x, low(x) + grow) for x in xs[::-1]], fill=col)
    for k in range(-6, 7):
        x = k * 3.1
        tooth = mix((224, 218, 200), (150, 138, 114), r.random())
        d.polygon((*at(x - 1.4, top(x)), *at(x + 1.4, top(x)), *at(x + 1, top(x) + 4.4), *at(x - 1, top(x) + 4.4)), fill=tooth)  # fmt: skip
        d.polygon((*at(x - 1.2, low(x)), *at(x + 1.2, low(x)), *at(x, low(x) - 3.6)), fill=dark(tooth, 0.2))
    d.pieslice((*at(-36, -50), *at(36, 8)), 180, 360, fill=HAIR)  # the fringe, cut straight
    d.rectangle((*at(-34, -22), *at(34, -17)), fill=HAIR)
    for s in (-1, 1):
        d.rectangle((*at(s * 31 - 5, -24), *at(s * 31 + 5, 30)), fill=HAIR)
    return _dress(im, r, 1, 2, (2, 3, 9))


def files():
    """path -> picture, for the pack."""
    out = {f"assets/minijeux/textures/misc/kami_{k}.png": light_file(blank(k)) for k in (1, 2, 3)}
    out["assets/minijeux/textures/misc/kami_4.png"] = light_file(smile())
    skins = {
        "compteuse": counter(),
        "fille": girl(),
        "statue": statue(),
        "voyageur": traveller(
            (58, 58, 64), (214, 212, 206), (30, 26, 28), (44, 44, 50), 43, tie=(96, 34, 40)
        ),
        "voyageuse": traveller((108, 82, 62), (188, 172, 156), (44, 30, 26), (52, 44, 52), 44),
    }
    return out | {
        f"assets/minijeux/textures/entity/npc/{name}.png": light_file(im) for name, im in skins.items()
    }
