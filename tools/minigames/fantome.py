"""What is only seen in the school of Hanako: her clothes, those of the dolls, and her face on the whole screen."""

import math
from random import Random

from fenetres import light as light_file
from personnages import ARMS, LEGS, SIDES, SNOW, Skin, dark, mix

HAIR, DEAD = (18, 14, 20), (206, 208, 200)
SCREEN = (160, 90)  # stretched over the screen of the player


def hanako():
    """A white blouse, a red skirt with its straps, bare feet; no eyes under the hair."""
    s = Skin(31)
    s.head(DEAD, HAIR, fringe=2, back=8)
    for y in range(3, 7):
        for x in (0, 7):
            s.dot("head", "front", x, y, HAIR)
    for x in (1, 2, 5, 6):  # two holes, and what runs down from them
        for y in (3, 4):
            s.dot("head", "front", x, y, (14, 8, 12))
    for x, y in ((2, 5), (5, 5), (5, 6)):
        s.dot("head", "front", x, y, (110, 24, 30))
    for x in range(2, 6):
        s.dot("head", "front", x, 6, (40, 10, 16))
        s.dot("head", "front", x, 7, (22, 6, 10) if x in (3, 4) else dark(DEAD, 0.3))
    blouse, skirt = (214, 210, 200), (142, 22, 30)
    s.fill("body", blouse, grain=0.12)
    s.fill("body", skirt, rows=range(7, 12), grain=0.2)
    for y in range(7):
        for side in ("front", "back"):
            for x in (1, 6):
                s.dot("body", side, x, y, dark(skirt, 0.1))
    for x, y in ((3, 2), (4, 4), (3, 5), (5, 6), (2, 6)):  # old stains
        s.dot("body", "front", x, y, (122, 44, 40))
    for arm in ARMS:
        s.fill(arm, DEAD, grain=0.08)
        s.fill(arm, blouse, rows=range(0, 5), grain=0.12)
        for side in SIDES:
            for x in range(3):
                s.dot(arm, side, x, 11, (70, 40, 44))
    for leg in LEGS:
        s.fill(leg, DEAD, grain=0.1)
        s.fill(leg, skirt, rows=range(0, 5), grain=0.2)
        s.fill(leg, skirt, rows=range(0, 6), over=True, ends=False, grain=0.2)
        for side in SIDES:
            for x in range(4):
                s.dot(leg, side, x, 11, (96, 78, 76))
    return s.im


def doll():
    """An ichimatsu: a white face that smiles, straight black hair, a red kimono."""
    s = Skin(32)
    white = (246, 240, 232)
    s.head(white, HAIR, eyes=(10, 8, 12), fringe=3, back=8)
    for x in (0, 7):
        for y in range(2, 8):
            s.dot("head", "front", x, y, HAIR)
    for x in (1, 2, 5, 6):
        s.dot("head", "front", x, 4, (12, 8, 14))
    for x in (1, 6):
        s.dot("head", "front", x, 5, (236, 150, 150))
    for x, y in ((2, 6), (3, 7), (4, 7), (5, 6)):  # wider than it should be
        s.dot("head", "front", x, y, (150, 16, 28))
    s.dot("head", "front", 3, 5, dark(white, 0.1))
    for y in range(4):  # a crack
        s.dot("head", "front", 5 + (y > 1), 3 + y, dark(white, 0.45))
    s.kimono((170, 28, 40), (246, 236, 220), (220, 172, 76), (150, 24, 36), white)
    for leg, x, y in (("leg_r", 1, 3), ("leg_l", 2, 6), ("leg_r", 2, 8)):
        s.flower(leg, "front", x, y, SNOW, over=True)
    return s.im


def face(step):
    """1: she is there, in the dark; 2: closer; 3: too close."""
    from PIL import Image, ImageDraw

    w, h = SCREEN
    r = Random(step)
    im = Image.new("RGB", SCREEN, (6, 3, 6))
    d = ImageDraw.Draw(im)
    size = (0.62, 1.0, 1.5)[step - 1]
    cx, cy = w / 2 + (3, -2, 0)[step - 1], h / 2 + (2, 4, 0)[step - 1]
    at = lambda x, y: (cx + x * size, cy + y * size)
    oval = lambda x, y, a, b, col: d.ellipse((*at(x - a, y - b), *at(x + a, y + b)), fill=col)
    oval(0, 0, 33, 46, (96, 92, 92))
    oval(0, -1, 30, 43, (168, 166, 158))
    oval(-2, -3, 25, 37, (204, 202, 190))
    for s in (-1, 1):
        oval(s * 13, -9, 11, 10, (110, 92, 94))  # sunken around the eyes
        oval(s * 13, -9, 9, 8.5, (20, 10, 14))
        d.line(
            (*at(s * 13, -1), *at(s * 14, 16), *at(s * 12, 27)),
            fill=(116, 20, 28),
            width=max(1, round(1.6 * size)),
        )
        d.line((*at(s * 9, -1), *at(s * 9, 9)), fill=(90, 16, 24), width=max(1, round(size)))
    oval(0, 6, 2.4, 1.6, (120, 108, 104))
    oval(0, 24, 13, 17, (84, 22, 28))  # the mouth, open far too wide
    oval(0, 24.5, 11, 15.5, (16, 4, 8))
    for k in range(-3, 4):  # teeth
        x = k * 3
        lift = 0.35 * abs(k)
        d.polygon(
            (*at(x - 1.3, 10.5 + lift), *at(x + 1.3, 10.5 + lift), *at(x, 15.5 + lift)), fill=(196, 186, 160)
        )
        d.polygon(
            (*at(x - 1.3, 38.5 - lift), *at(x + 1.3, 38.5 - lift), *at(x, 34 - lift)), fill=(176, 166, 142)
        )
    for k in range(120):  # the hair, over everything
        side = -1 if k % 2 else 1
        x = side * (r.random() ** 0.6 * 24 + 12)
        low = r.uniform(24, 70) if abs(x) > 18 else r.uniform(-24, -10)
        bend = r.uniform(-5, 5)
        d.line(
            (*at(x * 0.55, -48), *at(x, -26), *at(x + bend * 0.4, low * 0.4), *at(x + bend, low)),
            fill=mix(HAIR, (52, 44, 56), r.random() * 0.7),
            width=max(1, round(r.uniform(1.2, 3.4) * size)),
        )
    for s in (-1, 1):  # two points of light, whatever covers them
        oval(s * 11.5, -8, 2.6, 2.6, (120, 10, 18))
        oval(s * 11.5, -8, 1.7, 1.7, (236, 40, 40))
        oval(s * 11.5, -8, 0.7, 0.7, (255, 230, 214))
    out = im.load()
    for y in range(h):  # darkness at the edges, dirt everywhere
        for x in range(w):
            far = math.hypot((x - w / 2) / w, (y - h / 2) / h) * 1.5
            t = min(1, max(0, far - 0.35)) * (1.2 if step < 3 else 0.7)
            red = (40, 0, 4) if step == 3 else (4, 2, 5)
            out[x, y] = mix(mix(out[x, y], (0, 0, 0), r.random() * 0.16), red, min(1, t))
    return im.quantize(28).convert("RGBA")


def files():
    """path -> picture, for the pack."""
    out = {f"assets/minijeux/textures/misc/hanako_{k}.png": light_file(face(k)) for k in (1, 2, 3)}
    out["assets/minijeux/textures/entity/npc/hanako.png"] = light_file(hanako())
    out["assets/minijeux/textures/entity/npc/poupee.png"] = light_file(doll())
    return out
