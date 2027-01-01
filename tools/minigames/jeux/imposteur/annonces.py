"""The impostor: what is shown over the screen. Who one is, a body, a meeting, a blow, the end; and the gauges.

They are letters of our own font: a title is four times as large as a text, so a picture of 96 dots is a letter
of 24. The gauges are read over the hotbar, at their own size.
"""

import math
import random

from jeux.imposteur.epreuves import INK, STEP, canvas, go, text
from jeux.imposteur.navire import COLOURS
from rendu.fenetres import mix
from rendu.hud import GL

FONT = "minijeux:annonce"
WHITE, GOLD, RED, TEAL = (255, 250, 244), (255, 214, 104), (226, 54, 58), (70, 200, 190)
DYES = [((c >> 16) & 255, (c >> 8) & 255, c & 255) for *_, c in COLOURS]
FIGURE = """
..kk.......kk..
.kcck.....kcck.
.kcCckkkkkcCck.
.kccccccccccck.
kccccccccccccck
kccwwwwwwwwwcck
kcwwwwwrwwwwwck
kcwwkwwwwwkwwck
kcwkkkwwwkkkwck
kcwwwwwkwwwwwck
kccwwwkwkwwwcck
.kccwwwwwwwcck.
..kkccccccckk..
.kcckccccckcck.
.kcckyyyyykcck.
.kcckccccckcck.
..kkccccccckk..
...kccckccck...
...kCCCkCCCk...
...kkkk.kkkk...
"""
GLYPHS = {}  # name -> (picture, its height in the game, how high it starts)
BANNERS = ("innocent", "imposteur", "corps", "reunion", "victoire", "defaite", "sabotage")
FALL = 6  # pictures of a blow
BAR, NOTCH = 104, 20  # the gauges: their length, their steps
SWING = 40  # places of the needle


def figure(im, x, y, col, size=2, night=0.0, away=False):
    """Somebody of the crew, seen from the front; away: only their shadow."""
    tones = {"k": INK, "c": col, "C": mix(col, INK, 0.35), "w": WHITE, "r": RED, "y": GOLD}
    for j, line in enumerate(FIGURE.split()):
        for k, c in enumerate(line):
            if c == ".":
                continue
            dot = mix(tones[c], (12, 8, 24), 1 if away else night)
            for a in range(size):
                for b in range(size):
                    p = (x + k * size + a, y + j * size + b)
                    if 0 <= p[0] < im.width and 0 <= p[1] < im.height:
                        im.putpixel(p, (*dot, 255))


def long(words, size):
    return sum((3 if c == " " else len(GL[c][0]) + 1) * size for c in words.replace("œ", "oe")) - size


def headline(im, y, words, col, size=3):
    """Large letters in the middle, with a dark edge and a lighter top."""
    x = (im.width - long(words, size)) // 2
    for a in range(-2, 3):
        for b in range(-2, 4):
            text(im, x + a, y + b, words, INK, size)
    text(im, x, y, words, col, size)
    for j in range(y, y + 4 * size):
        for k in range(im.width):
            if im.getpixel((k, j))[:3] == tuple(col):
                im.putpixel((k, j), (*mix(col, (255, 255, 255), 0.45), 255))


def rays(im, cx, cy, col, count=24, spin=0.0, reach=150):
    """A burst of light behind."""
    r = random.Random(count)
    for x in range(im.width):
        for y in range(im.height):
            a, far = math.atan2((y - cy) * 1.5, x - cx) + spin, math.hypot(x - cx, (y - cy) * 1.5)
            t = 1 - far / reach
            if t > 0.12 and int((a / math.tau + 1) * count * 2) % 2 == 0:
                im.putpixel(
                    (x, y),
                    (*mix(INK, col, min(1, 0.25 + t * 0.7)), 255 if t > 0.3 or r.random() < t * 3 else 0),
                )


def ribbon(im, y, h, col):
    """A band across the screen, brushed at both ends."""
    r = random.Random(h)
    for j in range(h):
        a, b = r.randrange(0, 16), im.width - r.randrange(0, 16)
        for x in range(a, b):
            shade = 0.25 if j in (0, h - 1) else 0.6 if j in (1, h - 2) else 0.72 + 0.1 * math.sin(x / 9 + j)
            im.putpixel((x, y + j), (*mix(col, INK, shade), 255))


def banner(name):
    im, d = canvas(240, 96)
    if name == "innocent":
        rays(im, 120, 40, TEAL)
        for k, x in enumerate((12, 46, 80, 130, 164, 198)):
            figure(im, x, 20 + abs(k * 2 - 5) * 1, DYES[(1, 3, 4, 9, 10, 5)[k]], 2, 0.12 * abs(k * 2 - 5) / 2)
        ribbon(im, 62, 32, TEAL)
        headline(im, 66, "innocent", (150, 255, 226), 3)
    elif name == "imposteur":
        rays(im, 120, 40, RED, 18)
        for x in (24, 60, 150, 186):
            figure(im, x, 24, RED, 2, away=True)
        figure(im, 98, 4, (74, 24, 34), 3, 0.1)
        for k in range(26):  # the blade
            d.rectangle((150 + k, 52 - k, 152 + k, 54 - k), fill=(*mix((255, 90, 90), WHITE, k / 40), 255))
        ribbon(im, 62, 32, RED)
        headline(im, 66, "imposteur", (255, 120, 116), 3)
    elif name == "corps":
        rays(im, 120, 46, RED, 14, 0.2, 170)
        d.ellipse((70, 40, 170, 62), fill=(90, 14, 26, 255))
        part, _ = canvas(45, 60)
        figure(part, 0, 0, DYES[8], 3, 0.1)
        im.alpha_composite(part.rotate(90, expand=True), (90, 14))
        ribbon(im, 60, 34, RED)
        headline(im, 65, "corps signalé", WHITE, 3)
    elif name == "reunion":
        rays(im, 120, 40, GOLD, 20)
        bell = "...yy...|..yyyy..|.ywyyyo.|.ywyyyo.|.ywyyyo.|yywyyyoo|oooooooo|...nn..."
        tones = {"y": GOLD, "w": WHITE, "o": (206, 140, 50), "n": (120, 78, 50)}
        for j, line in enumerate(bell.split("|")):
            for k, c in enumerate(line):
                if c != ".":
                    d.rectangle((96 + 6 * k, 6 + 6 * j, 101 + 6 * k, 11 + 6 * j), fill=(*tones[c], 255))
        ribbon(im, 60, 34, (200, 150, 50))
        headline(im, 65, "réunion", (255, 240, 190), 3)
    elif name == "sabotage":
        rays(im, 120, 60, RED, 30, 0.1, 140)
        for s in (-1, 1):
            for k in range(3):
                x = 120 + s * (70 + 16 * k)
                d.polygon([(x, 70), (x + s * 9, 78), (x, 86), (x + s * 4, 78)], fill=(*GOLD, 255))
        ribbon(im, 60, 34, RED)
        headline(im, 65, "sabotage", (255, 214, 120), 3)
    else:
        won = name == "victoire"
        rays(im, 120, 40, (90, 160, 255) if won else RED, 24)
        for k, x in enumerate((22, 60, 105, 150, 188)):
            if won:
                figure(im, x, 14 + 5 * abs(k - 2), DYES[(1, 3, 0, 10, 4)[k]], 2 if k != 2 else 2)
            else:
                figure(im, x, 14 + 5 * abs(k - 2), DYES[8], 2, away=k != 2)
        ribbon(im, 62, 32, (70, 120, 220) if won else RED)
        headline(im, 66, "victoire" if won else "défaite", (190, 226, 255) if won else (255, 130, 124), 3)
    return im


def fall(k):
    """A blow, for who gets it: the shadow comes, the blade passes, the mask breaks."""
    im, d = canvas(256, 112)
    r = random.Random(5)
    for y in range(112):
        a = r.randrange(0, 12)
        for x in range(a, 256 - r.randrange(0, 12)):
            im.putpixel(
                (x, y),
                (
                    *mix((120, 14, 26), INK, 0.35 + 0.3 * abs(y - 56) / 56 + 0.1 * math.sin(x / 7 + y / 3)),
                    255,
                ),
            )
    lean = (0, 0, 6, 14, 20, 24)[k]
    shadow, _ = canvas(75, 100)
    figure(shadow, 0, 0, (40, 10, 20), 5, 0.5)
    im.alpha_composite(shadow, ((-50, 10, 34, 24, 10, -20)[k], 8))
    if k < 3:
        figure(im, 150 + lean, 26, (214, 206, 214), 4)
    else:  # in two halves
        whole, _ = canvas(60, 80)
        figure(whole, 0, 0, (214, 206, 214), 4)
        im.alpha_composite(
            whole.crop((0, 0, 60, 36)).rotate(-6 * (k - 2), expand=True), (150 + lean, 26 - 3 * (k - 3))
        )
        im.alpha_composite(whole.crop((0, 36, 60, 80)), (150 + lean // 2, 64 + 4 * (k - 3)))
        for q in range(26):
            x, y = 178 + r.randrange(-26 - 8 * (k - 2), 34 + 8 * (k - 2)), 60 + r.randrange(-16, 22)
            d.rectangle((x, y, x + 2, y + 2), fill=(*(RED if q % 3 else (250, 190, 200)), 255))
    if k in (2, 3):
        for q in range(150):  # the blade, a crescent of light
            t = q / 150
            x, y = 96 + 130 * t, 96 - 84 * t - 26 * math.sin(math.pi * t)
            w = (5 if k == 2 else 2) * math.sin(math.pi * t) + 1
            d.ellipse(
                (x - w, y - w, x + w, y + w), fill=(*mix(RED, WHITE, 0.4 + 0.6 * math.sin(math.pi * t)), 255)
            )
    return im


def gauges():
    """A bar that fills up, then a bar with a place to reach, and the needle."""
    frame = lambda d: (
        d.rounded_rectangle((0, 0, BAR - 1, 10), 3, fill=(*INK, 230), outline=(*GOLD, 255)),
        d.rectangle((3, 3, BAR - 4, 7), fill=(44, 34, 62, 255)),
    )
    for k in range(NOTCH + 1):
        im, d = canvas(BAR, 11)
        frame(d)
        if k:
            w = 3 + round((BAR - 7) * k / NOTCH)
            for x in range(3, w + 1):
                d.line((x, 3, x, 7), fill=(*mix((62, 160, 130), (150, 255, 190), x / BAR), 255))
            d.line((3, 3, w, 3), fill=(220, 255, 230, 255))
        GLYPHS[f"jauge_{k}"] = (im, 11, 9)
    for size, wide in (("large", 26), ("juste", 15)):
        im, d = canvas(BAR, 11)
        frame(d)
        d.rectangle((BAR // 2 - wide // 2, 3, BAR // 2 + wide // 2, 7), fill=(120, 230, 150, 255))
        d.line((BAR // 2 - wide // 2, 3, BAR // 2 + wide // 2, 3), fill=(220, 255, 220, 255))
        GLYPHS[f"cible_{size}"] = (im, 11, 9)
    im, d = canvas(5, 15)
    d.polygon([(0, 0), (4, 0), (2, 3)], fill=(*WHITE, 255))
    d.rectangle((1, 2, 3, 12), fill=(255, 90, 90, 255))
    d.polygon([(0, 14), (4, 14), (2, 11)], fill=(*WHITE, 255))
    GLYPHS["aiguille"] = (im, 15, 11)


def progress(k):
    """The tasks of everybody, in the pill of the bar at the top of the screen."""
    from rendu.hud import BG, H

    im, d = canvas(64, H)
    d.rectangle((0, 0, 63, H - 1), fill=BG)
    d.rounded_rectangle((1, 3, 61, 9), 2, fill=(20, 40, 30, 255), outline=(60, 110, 80, 255))
    if k:
        w = 2 + round(58 * k / NOTCH)
        d.rectangle((2, 4, w, 8), fill=(86, 206, 104, 255))
        d.line((2, 4, w, 4), fill=(190, 255, 190, 255))
    return im


for _name in BANNERS:
    GLYPHS[_name] = (banner(_name), 24, 20)
for _k in range(FALL):
    GLYPHS[f"coup_{_k}"] = (fall(_k), 28, 17)
gauges()
for _k in range(NOTCH + 1):
    GLYPHS[f"taches_{_k}"] = (progress(_k), 13, 7)

char = lambda name: chr(0xE400 + list(GLYPHS).index(name))
show = lambda name, col="white": {"text": char(name), "font": FONT, "color": col, "shadow_color": 0}


def needle(place, goal):
    """The bar with its needle, from 0 to SWING."""
    x = 1 + round((BAR - 7) * place / SWING)
    words = char(f"cible_{goal}") + go(x - BAR - 1) + char("aiguille") + go(BAR - x - 5)
    return {"text": words, "font": FONT, "color": "white", "shadow_color": 0}


def files(light):
    """path -> picture or JSON, for the pack."""
    out, at = {}, "assets/minijeux"
    providers = [{"type": "space", "advances": {c: n for n, c in STEP.items()}}]
    for name, (im, tall, up) in GLYPHS.items():
        out[f"{at}/textures/font/ann_{name}.png"] = light(im)
        providers.append(
            {
                "type": "bitmap",
                "file": f"minijeux:font/ann_{name}.png",
                "height": tall,
                "ascent": up,
                "chars": [char(name)],
            }
        )
    out[f"{at}/font/annonce.json"] = {"providers": providers}
    return out
