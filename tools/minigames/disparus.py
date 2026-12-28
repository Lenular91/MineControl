"""Who is met in Kamikakushi: the travellers of the night train, the girl on the rails, the statues, and the
one who counts, the man who wants the tickets, and what crawls under the glade. Their faces are in visages.py."""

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


def inspector():
    """The uniform of the last train, white gloves; two holes, and too many teeth, under the peak of his cap."""
    s = Skin(46)
    flesh, cloth = (206, 202, 192), (30, 32, 46)
    s.head(flesh, (24, 22, 26), fringe=2, back=4)
    for x in (1, 2, 5, 6):
        for y in (3, 4):
            s.dot("head", "front", x, y, (6, 5, 8))
    for x in range(8):
        s.dot("head", "front", x, 6 - (x in (0, 7)), (222, 214, 184) if x % 2 else (30, 10, 14))
    s.fill("body", cloth, grain=0.1)
    for y in range(1, 11, 3):
        s.dot("body", "front", 3, y, (196, 158, 74))
        s.dot("body", "front", 4, y, (196, 158, 74))
    for arm in ARMS:
        s.fill(arm, (226, 224, 216), grain=0.05)
        s.fill(arm, cloth, rows=range(0, 9), grain=0.1)
        for side in SIDES:
            for x in range(3):
                s.dot(arm, side, x, 8, (196, 158, 74))
    for leg in LEGS:
        s.fill(leg, cloth, grain=0.12)
        for side in SIDES:
            for x in range(4):
                s.dot(leg, side, x, 11, (12, 11, 14))
    return s.im


def crawler():
    """What lives under the glade: skin that never saw the day, earth on it, and no eyes at all."""
    s = Skin(47)
    skin, earth = (188, 180, 168), (62, 46, 38)
    for part in ("head", "body", *ARMS, *LEGS):
        s.fill(part, skin, grain=0.24)
    for x in range(1, 7):
        for y in (4, 5, 6, 7):
            s.dot("head", "front", x, y, (24, 6, 10) if 1 < x < 6 or y in (5, 6) else (120, 40, 44))
    for x in (1, 3, 5):
        s.dot("head", "front", x, 4, (214, 204, 170))
        s.dot("head", "front", x + 1, 7, (214, 204, 170))
    for y in range(12):  # ribs, then the spine
        for x in (1, 2, 5, 6):
            if y % 2 and y < 8:
                s.dot("body", "front", x, y, dark(skin, 0.45))
        s.dot("body", "back", 3 + y % 2, y, dark(skin, 0.5))
    for limb in (*ARMS, *LEGS):
        for side in SIDES:
            for x in range(3):
                for y in range(6, 12):
                    s.dot(limb, side, x, y, mix(skin, earth, (y - 5) / 6.5))
    return s.im


def files():
    """path -> picture, for the pack."""
    skins = {
        "compteuse": counter(),
        "fille": girl(),
        "statue": statue(),
        "controleur": inspector(),
        "rampante": crawler(),
        "voyageur": traveller(
            (58, 58, 64), (214, 212, 206), (30, 26, 28), (44, 44, 50), 43, tie=(96, 34, 40)
        ),
        "voyageuse": traveller((108, 82, 62), (188, 172, 156), (44, 30, 26), (52, 44, 52), 44),
    }
    return {f"assets/minijeux/textures/entity/npc/{name}.png": light_file(im) for name, im in skins.items()}
