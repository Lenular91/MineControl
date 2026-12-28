"""The creatures of the two horror games, sculpted for them: nobody there has the shape of a player any more.

Drawn with the tools of sculpture.py: sixteen to a block, x to their own left, z before them. A joint is written
once for the left (« _g ») and mirrored for the right (« _d »).
"""

import math

import sculpture
from personnages import ARMS, LEGS, Skin, dark
from sculpture import Bone, Box, Creature, Move, drawn, mirrored, mix, over, stuff

BLACK, INK, HAIR = (8, 6, 11), (24, 19, 26), (46, 37, 46)
WAX, BONE, GUM = (218, 214, 204), (216, 206, 170), (92, 22, 30)
MUD = (66, 48, 38)

hair = stuff(HAIR, 0.12, 0.6, 0.1, seed=3)
torn_hair = lambda n=7: stuff(HAIR, 0.12, 0.6, 0.15, ragged=n, edge=0, seed=4)
void = stuff(BLACK, 0.03, seed=5)
teeth = stuff(BONE, 0.12, 0.25, 0.2, edge=0.25, seed=6)
gum = stuff(GUM, 0.2, 0.2, 0.2, seed=7)


def flip(box):
    """The same box on the other side."""
    (x1, y1, z1), (x2, y2, z2) = box.a, box.b
    turn = box.turn and (
        box.turn[0],
        box.turn[1] * (1 if box.turn[0] == "x" else -1),
        (-box.turn[2][0], *box.turn[2][1:]),
    )
    return Box((-x2, y1, z1), (-x1, y2, z2), mirrored(box.paint), turn, box.fine, box.skip)


def pair(name, parent, pivot, boxes, glow=0):
    """A joint on each side. parent: of the left one; its mirror hangs from the mirror of that one."""
    other = parent[:-2] + "_d" if parent and parent.endswith("_g") else parent
    return {
        f"{name}_g": Bone(parent, pivot, boxes, glow),
        f"{name}_d": Bone(other, (-pivot[0], *pivot[1:]), [flip(b) for b in boxes], glow),
    }


def both(name, rx=0, ry=0, rz=0, rx_d=None):
    """The same turn on each side; rx_d: another swing on the right."""
    return {f"{name}_g": (rx, ry, rz), f"{name}_d": (rx if rx_d is None else rx_d, -ry, -rz)}


def cycle(n, pose):
    """n poses of a step; pose(s, c): the sine and the cosine of where it is."""
    return [pose(math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n)) for k in range(n)]


# ---------------------------------------------------------------------- the one who counts
def counter():
    """Two blocks and a half of white cloth. Her face is a seam, and the seam opens."""
    robe, sash = (226, 223, 214), (150, 146, 148)
    cloth = stuff(robe, 0.07, 0.22, 0.08, MUD, 3, seed=11)
    plain = stuff(robe, 0.07, 0.2, 0.05, seed=12)
    skin = stuff(WAX, 0.12, 0.1, 0.05, (52, 44, 50), seed=13)
    ink = stuff((36, 30, 36), 0.15, 0.2, 0.2, seed=14)

    def half(w, h):  # a wax cheek, with the stitches of the seam on its inner side
        out = {}
        for y in range(h):
            out[0, y] = (70, 24, 30)
            if y % 3 == 1:
                out[1, y] = out[2, y] = (54, 34, 38)
        for x, y in ((3, 5), (4, 6), (5, 6), (3, 6), (4, 5)):  # where an eye should be, a hollow
            out[x, y] = mix(WAX, INK, 0.28)
        return out

    face = stuff(WAX, 0.08, 0.06, 0.12, seed=15)
    cheek = [
        Box(
            (0, 36, 0),
            (4, 43.5, 4),
            over(over(face, half), lambda w, h: {(x, y): GUM for x in range(w) for y in range(h)}, "right"),
            fine=2,
        ),
        *[
            Box((-0.05, 36.6 + 1.3 * k, 1.2 + 0.3 * (k % 2)), (0.9, 37.3 + 1.3 * k, 4.05), teeth, fine=2)
            for k in range(5)
        ],
    ]
    fingers = [
        Box(
            (6 + 0.15 * k, 0.8 + 0.7 * abs(k - 1.5), -1.5 + 0.8 * k),
            (6.7 + 0.15 * k, 8, -0.95 + 0.8 * k),
            ink,
            fine=2,
        )
        for k in range(4)
    ]
    bones = {
        "torse": Bone(
            None,
            (0, 20, 0),
            [
                Box((-4.2, 19, -2.6), (4.2, 26, 2.6), plain),
                Box(
                    (-5.7, 25, -3),
                    (5.7, 33, 3),
                    over(
                        plain,
                        lambda w, h: {
                            (w // 2 + s * k, k): mix(robe, INK, 0.45)
                            for k in range(h - 1)
                            for s in ((1, -1) if k < 4 else (1,))
                        },
                    ),
                ),
                Box((-3.4, 3.4, -3.75), (3.4, 21, 3.75), cloth),
                Box((-4.7, 20.5, -3.1), (4.7, 24, 3.1), stuff(sash, 0.1, 0.1, 0.2, seed=16)),
                Box((-3.4, 19, -4.4), (3.4, 25, -3), stuff(sash, 0.1, 0.3, 0.1, ragged=2, seed=17)),
            ],
        ),
        **pair(
            "jambe",
            None,
            (2.6, 20, 0),
            [
                Box((-0.1, 6, -3.4), (5.4, 20.5, 3.4), plain),
                Box((-0.2, 1, -4.2), (6.4, 9, 4.2), cloth),
                Box((1.8, 0, -1.4), (3.8, 3, 0.8), skin),
                Box((1.6, 0, -1.2), (4, 1.1, 4.4), skin),
            ],
        ),
        "tete": Bone(
            "torse",
            (0, 33, 0),
            [
                Box((-1.3, 32, -1.3), (1.3, 37, 1.3), skin),
                Box((-3.3, 36.4, -3.3), (3.3, 43.4, 2.2), void),
                Box((-4, 36, -4), (4, 44.4, 0), hair),
                Box((-4.4, 43.3, -4.4), (4.4, 45, 4.4), hair),
                Box((3.7, 23, -1), (5.2, 44.8, 3.4), torn_hair()),
                Box((-5.2, 21, -1), (-3.7, 44.8, 3.4), torn_hair()),
                Box((3.1, 33, 4.05), (4.4, 44.6, 4.6), torn_hair(4)),
                Box((-4.4, 30, 4.05), (-2.9, 44.6, 4.6), torn_hair(5)),
            ],
        ),
        "joue_g": Bone("tete", (3.9, 40, 0.4), cheek),
        "joue_d": Bone("tete", (-3.9, 40, 0.4), [flip(b) for b in cheek]),
        "cheveux": Bone("tete", (0, 43, -3.8), [Box((-4.7, 20.5, -6), (4.7, 44.7, -3.8), torn_hair(9))]),
        **pair(
            "bras",
            "torse",
            (5.8, 31.5, 0),
            [Box((5, 21, -2.2), (8.5, 33, 2.2), plain)],
        ),
        **pair(
            "avant",
            "bras_g",
            (6.8, 21.5, 0),
            [
                Box((5.3, 13, -2.9), (8.3, 22.2, 2.5), cloth),
                Box((6, 9, -0.9), (7.6, 21, 0.9), skin),
                Box((5.7, 7.4, -1.6), (7.8, 10, 1.6), ink),
                *fingers,
                Box((5, 4.6, 0.9), (5.7, 8.6, 1.5), ink, fine=2),
            ],
        ),
    }
    calm = lambda s, c=0: {
        "torse": (5 + 2 * s, 0, 1.5 * c),
        "tete": (9 - 2 * s, 5 * c, 13 + 3 * s),
        "cheveux": (-7 + 2 * s, 0, 0),
        **both("bras", -4 + 2 * s, 0, 5),
        **both("avant", -10 - 3 * s, 0, -3),
    }
    walk = lambda s, c: {
        "torse": (12 + 2 * abs(s), 4 * s, 3 * s),
        "tete": (-6, -4 * s, 16 - 5 * s),
        "cheveux": (6 + 4 * c, 0, 4 * s),
        **both("jambe", -20 * s, 0, 1, 20 * s),
        **both("bras", 8 * s, 0, 5, -8 * s),
        **both("avant", -12 + 6 * s, 0, -3, -12 - 6 * s),
    }
    run = lambda s, c: {
        "torse": (32, 7 * s, 5 * s, 0, 1.4 * abs(c) - 1, 0),
        "tete": (-30, -9 * s, 22 * s),
        **both("joue", 0, 58 + 10 * c, 0),
        "cheveux": (52 + 10 * c, 0, 9 * s),
        **both("jambe", -40 * s, 0, 2, 40 * s),
        **both("bras", -112 + 13 * s, 0, 12, -112 - 13 * s),
        **both("avant", -16 - 14 * s, 0, -8, -16 + 14 * s),
    }
    hides = lambda s: {
        "torse": (7, 0, 2.5 * s),
        "tete": (13, 0, 4 * s),
        "cheveux": (-10, 0, -3 * s),
        **both("bras", -45, 0, 15),
        **both("avant", -135, 0, 15),
    }
    stare = lambda lean, turn, jaw: {
        "torse": (9, 0, -lean / 6),
        "tete": (-4, turn, lean),
        **both("joue", 0, jaw, 0),
        "cheveux": (4, 0, -lean / 2),
        **both("bras", 6, 0, 17),
        **both("avant", -22, 0, -10),
    }
    close = lambda s: {
        "torse": (30, 0, 3 * s),
        "tete": (-24, 0, 24 + 12 * s),
        **both("joue", 0, 26 + 12 * s, 0),
        "cheveux": (14, 0, 8 * s),
        **both("bras", 16, 0, 12),
        **both("avant", -6, 0, -4),
    }
    return Creature(
        "compteuse",
        bones,
        {
            "repos": Move(cycle(4, calm), 13),
            "marche": Move(cycle(4, walk), 52, step=True),
            "court": Move(cycle(4, run), 92, step=True),
            "compte": Move([hides(1), hides(-1)], 11),
            "guette": Move(
                [
                    stare(34, 0, 12),
                    stare(34, 0, 12),
                    stare(-26, 14, 5),
                    stare(41, -10, 22),
                    stare(41, -10, 12),
                ],
                8,
            ),
            "souffle": Move([close(1), close(-1)], 14),
        },
        sizes=(0.8, 1, 1.25),
        shadow=0.6,
    )


# ---------------------------------------------------------------------- the little girl
def girl():
    """The uniform of a school of 1926, a bob, and a head that is a little too large for her."""
    navy, flesh = (28, 32, 52), (224, 212, 202)
    wool, skin = stuff(navy, 0.12, 0.12, 0.1, seed=21), stuff(flesh, 0.06, 0.03, 0.1, seed=22)
    pleats = stuff(navy, 0.08, 0.5, 0.05, ragged=1, seed=23)
    white, red = (
        stuff((206, 204, 196), 0.08, 0.05, 0.1, seed=24),
        stuff((150, 26, 36), 0.1, 0.2, 0.1, seed=25),
    )
    look = drawn(
        """
              
              
              
              
  vvv    vvv  
 vkkkv  vkkkv 
 vkkkv  vkkkv 
 vkkkv  vkkkv 
  kkv    vkk  
  k   pp   k  
  k        k  
    r    r    
     rrrr     
""",
        {"k": (7, 5, 9), "v": (120, 92, 100), "p": (196, 176, 168), "r": (112, 26, 34)},
    )
    lock = lambda n=2: stuff(HAIR, 0.08, 0.4, 0.05, ragged=n, edge=0.05, seed=26)
    bones = {
        "corps": Bone(
            None,
            (0, 9, 0),
            [
                Box((-3.2, 7.6, -2.1), (3.2, 11.5, 2.1), wool),
                Box((-3.9, 4.8, -2.9), (3.9, 8.6, 2.9), pleats, fine=2),
                Box((-2.9, 11, -1.7), (2.9, 16, 1.7), wool),
                Box(
                    (-3.2, 13.8, -2.1),
                    (3.2, 16.3, 1.9),
                    over(white, lambda w, h: {(x, h - 1): navy for x in range(w)}, "back"),
                ),
                Box((-1.1, 12.3, 1.8), (1.1, 14.4, 2.5), red),
            ],
        ),
        **pair(
            "jambe",
            "corps",
            (1.3, 8.4, 0),
            [
                Box((0.5, 1, -0.8), (2.1, 9, 0.8), stuff((40, 36, 44), 0.1, 0.1, 0.1, seed=27)),
                Box((0.3, 0, -1), (2.3, 1.4, 2.2), stuff((34, 24, 22), 0.1, seed=28)),
            ],
        ),
        "tete": Bone(
            "corps",
            (0, 16, 0),
            [
                Box((-0.9, 15.5, -0.9), (0.9, 17.4, 0.9), skin),
                Box((-3.6, 16.9, -3.3), (3.6, 23.4, 3.3), over(skin, look), fine=2),
                Box((-4, 22, -3.8), (4, 24.3, 3.8), hair),
                Box((-3.9, 20.9, 3.2), (3.9, 24, 3.9), lock(), fine=2),
                Box((3.3, 17.4, -3.9), (4.3, 24.1, 2.7), lock(), fine=2),
                Box((-4.3, 17.4, -3.9), (-3.3, 24.1, 2.7), lock(), fine=2),
                Box((-4.1, 17, -4.4), (4.1, 24.2, -3.1), lock(3), fine=2),
            ],
        ),
        **pair(
            "bras",
            "corps",
            (3.3, 15.5, 0),
            [
                Box((2.7, 9.4, -1.1), (4.6, 16, 1.1), wool),
                Box(
                    (2.95, 5.4, -0.75), (4.35, 10, 0.75), stuff(flesh, 0.06, 0.03, 0.1, (90, 70, 74), seed=29)
                ),
            ],
        ),
    }
    tilt = lambda head, turn=0, s=0: {
        "corps": (0, 0, 1.5 * s),
        "tete": (4, turn, head),
        **both("bras", 0, 0, 3),
    }
    skip_ = lambda s, c: {
        "corps": (6, 0, 3 * s, 0, 0.8 * abs(c), 0),
        "tete": (-6, 0, 12 * s),
        **both("jambe", -30 * s, 0, 0, 30 * s),
        **both("bras", 24 * s, 0, 5, -24 * s),
    }
    return Creature(
        "fille",
        bones,
        {
            # she looks, and little by little her head goes over
            "repos": Move(
                [tilt(3), tilt(7, 0, 1), tilt(16), tilt(29, 0, -1), tilt(46), tilt(52, 6, 1), tilt(-8, -5)],
                15,
            ),
            "marche": Move(cycle(4, skip_), 34, step=True),
            "court": Move(cycle(4, skip_), 60, step=True),
        },
        sizes=(0.9, 1.2),
        shadow=0.35,
    )


# ---------------------------------------------------------------------- the inspector
def inspector():
    """The last train still has one. His neck grew, to look over the seats; his smile goes round his head."""
    navy, flesh, gold = (30, 33, 50), (196, 188, 174), (190, 152, 70)
    coat, tails = stuff(navy, 0.1, 0.12, 0.12, seed=31), stuff(navy, 0.1, 0.22, 0.12, MUD, 2, seed=32)
    skin, glove = (
        stuff(flesh, 0.12, 0.1, 0.1, seed=33),
        stuff((214, 212, 204), 0.08, 0.05, 0.15, (90, 40, 40), seed=34),
    )
    shoe = stuff((20, 18, 22), 0.06, seed=35)

    def buttons(w, h):
        return {(x, y): gold for x in (w // 2 - 2, w // 2 + 1) for y in range(1, h, 3)}

    face = drawn(
        """
              
              
 aaa      aaa 
 kkkk    kkkk 
 kkkk    kkkk 
 akka    akka 
  aa  aa  aa  
      kk      
a            a
aa          aa
""",
        {"k": BLACK, "a": mix(flesh, INK, 0.45)},
    )
    grin = lambda w, h: {
        (x, y): (BONE if x % 3 else INK) if 0 < y < h else GUM for x in range(w) for y in range(h)
    }
    row_of = lambda y1, y2: [
        Box((-3.5, y1, 3.3), (3.5, y2, 4.05), over(teeth, grin), fine=2),
        *[
            Box(
                (s * 3.05 - 0.5, y1, -1.5),
                (s * 3.05 + 0.5, y2, 3.4),
                over(over(teeth, grin, "left"), grin, "right"),
                fine=2,
            )
            for s in (1, -1)
        ],
    ]
    bones = {
        "torse": Bone(
            None,
            (0, 16, 0),
            [
                Box((-4.4, 15.5, -2.6), (4.4, 25, 2.6), over(coat, buttons)),
                Box((-5.6, 23.5, -2.9), (5.6, 27.6, 2.9), over(coat, buttons)),
                Box(
                    (-4.6, 16.4, -2.8),
                    (4.6, 18, 2.8),
                    over(
                        shoe,
                        lambda w, h: {
                            (w // 2 - 1, 0): gold,
                            (w // 2, 0): gold,
                            (w // 2 - 1, 1): gold,
                            (w // 2, 1): gold,
                        },
                    ),
                ),
                *[
                    Box((s * 5 - 1.6, 27.4, -2), (s * 5 + 1.6, 28.1, 2), stuff(gold, 0.15, 0.1, seed=36))
                    for s in (1, -1)
                ],
                Box((-2, 26.6, -1.8), (2, 28.8, 2), stuff((206, 204, 198), 0.08, seed=37)),
            ],
        ),
        **pair(
            "jambe",
            None,
            (2.2, 16, 0),
            [
                Box((0.6, 1, -1.5), (3.6, 16.4, 1.5), stuff((24, 26, 38), 0.1, 0.1, 0.1, seed=38)),
                Box((0, 7.5, -3), (4.7, 16.6, 2.9), tails),
                Box((0.4, 0, -1.7), (3.8, 2, 3.6), shoe),
            ],
        ),
        "cou": Bone(
            "torse",
            (0, 27.5, 0),
            [
                Box(
                    (-1.2, 26.5, -1.1),
                    (1.2, 35, 1.1),
                    over(
                        skin,
                        lambda w, h: {
                            (x, y): mix(flesh, INK, 0.35) for x in range(w) for y in range(1, h, 2)
                        },
                    ),
                )
            ],
        ),
        "tete": Bone(
            "cou",
            (0, 34.5, 0),
            [
                Box((-3.4, 36, -3), (3.4, 41.2, 4), over(skin, face), fine=2),
                Box((-3.2, 34, -3), (3.2, 36.2, 3), void),
                *row_of(34.9, 36.1),
                Box((-3.6, 35.4, -3.4), (3.6, 40.6, -2.4), hair),
                Box(
                    (-4, 40.4, -3.7),
                    (4, 43.2, 4.3),
                    over(
                        coat,
                        lambda w, h: {
                            (w // 2 - 1, 0): gold,
                            (w // 2, 0): gold,
                            (w // 2 - 1, 1): gold,
                            (w // 2, 1): gold,
                        },
                    ),
                ),
                Box((-4.6, 42.6, -4.2), (4.6, 43.9, 4.8), coat),
                Box((-3.9, 40.1, 4.2), (3.9, 40.8, 6.8), shoe),
            ],
        ),
        "machoire": Bone(
            "tete",
            (0, 35, -2.4),
            [Box((-3.5, 32.4, -2.8), (3.5, 33.9, 4.1), skin), *row_of(33.7, 34.85)],
        ),
        "yeux": Bone(
            "tete",
            (0, 38.8, 4),
            [
                Box(
                    (s * 2.2 - 0.35, 38.5, 3.95),
                    (s * 2.2 + 0.35, 39.2, 4.12),
                    stuff((255, 236, 190), 0, edge=0),
                )
                for s in (1, -1)
            ],
            glow=15,
        ),
        **pair("bras", "torse", (6, 26.5, 0), [Box((4.9, 16, -1.7), (7.7, 27.3, 1.7), coat)]),
        **pair(
            "avant",
            "bras_g",
            (6.3, 16.5, 0),
            [
                Box(
                    (5, 6, -1.5),
                    (7.6, 17, 1.5),
                    over(coat, lambda w, h: {(x, h - 1): gold for x in range(w)}),
                ),
                Box((5.3, 3, -1.3), (7.3, 6.4, 1.3), glove),
                *[Box((5.9, 0, -1.3 + 0.7 * k), (6.6, 3.4, -0.8 + 0.7 * k), glove, fine=2) for k in range(4)],
            ],
        ),
        "lanterne": Bone(
            "avant_d",
            (-6.3, 1, 0),
            [
                Box((-6.6, -1.2, -0.2), (-6, 1.2, 0.2), shoe),
                Box((-8, -2, -1.7), (-4.6, -1.2, 1.7), shoe),
                Box((-7.6, -5.4, -1.3), (-5, -2, 1.3), stuff((255, 196, 104), 0.1, 0.1, seed=39)),
                Box((-8, -6.2, -1.7), (-4.6, -5.4, 1.7), shoe),
            ],
            glow=14,
        ),
    }
    arm = {"avant_g": (-14, 0, -4), "avant_d": (-74, 0, 0)}  # the lantern before him
    still = lambda s, c: {
        "torse": (3, 0, 0),
        "cou": (12 + 3 * s, 0, 3 * c),
        "tete": (-10, 9 * s, 7 * c),
        "machoire": (2, 0, 0),
        **both("bras", -4, 0, 5),
        **arm,
        "lanterne": (78 + 5 * s, 0, 4 * c),
    }
    stiff = lambda s, c: {
        "torse": (4, 5 * s, 0),
        "cou": (20, 16 * c, 8 * s),
        "tete": (-16, 22 * c, 10 * s),
        "machoire": (3 + 3 * c, 0, 0),
        **both("jambe", -24 * s, 0, 1, 24 * s),
        **both("bras", 16 * s, 0, 5, -6),
        **arm,
        "lanterne": (80 + 12 * s, 0, 8 * c),
    }
    sniff = lambda s: {
        "torse": (24, 0, 0),
        "cou": (62 + 6 * s, 0, 14 * s),
        "tete": (-52, 8 * s, 30 * s),
        "machoire": (34 + 8 * s, 0, 0),
        **both("bras", 10, 0, 12),
        **arm,
        "lanterne": (40, 0, 4 * s),
    }
    return Creature(
        "controleur",
        bones,
        {
            "repos": Move(cycle(4, still), 12),
            "marche": Move(cycle(4, stiff), 44, step=True),
            "court": Move(cycle(4, stiff), 70, step=True),
            "flaire": Move([sniff(0.2), sniff(1), sniff(0.4), sniff(-1)], 10),
        },
        sizes=(0.95,),
        shadow=0.5,
    )


# ---------------------------------------------------------------------- what crawls
def crawler():
    """It was somebody, long ago. Its elbows are above its back, and it has no eyes."""
    pale = (190, 180, 166)
    skin = stuff(pale, 0.22, 0.12, 0.1, seed=41)
    limb = stuff(pale, 0.2, 0.15, 0.1, MUD, seed=42)
    claw = stuff((52, 40, 36), 0.15, 0.2, 0.2, seed=43)
    ribs = over(
        over(
            skin,
            lambda w, h: {(x, y): mix(pale, INK, 0.5) for x in range(1, w, 2) for y in range(1, h)},
            "left",
        ),
        lambda w, h: {(x, y): mix(pale, INK, 0.5) for x in range(1, w, 2) for y in range(1, h)},
        "right",
    )
    knobs = lambda z1, z2: [
        Box((-0.7, 13.8, z), (0.7, 15.6 - 0.1 * (z % 3), z + 1.1), skin) for z in range(z1, z2, 2)
    ]
    crown = lambda y1, y2: [
        Box((-2.9 + 1.2 * k, y1, 17.4), (-2.2 + 1.2 * k, y2 + 0.3 * (k % 2), 18.2), teeth, fine=2)
        for k in range(5)
    ]
    head = over(
        stuff(pale, 0.16, 0.1, 0.05, (120, 60, 60), seed=44),
        lambda w, h: {
            (x, y): mix(pale, INK, 0.25 + 0.1 * ((x + y) % 2))
            for x in (2, 3, 4, w - 3, w - 4, w - 5)
            for y in (3, 4, 5)
        },
    )
    bones = {
        "torse": Bone(
            None,
            (0, 12, 0),
            [
                Box((-4, 8.6, -1), (4, 14.2, 9), ribs),
                Box((-4.8, 11.4, 5), (4.8, 14.5, 9.4), skin),
                *knobs(-1, 9),
            ],
        ),
        "bassin": Bone(
            "torse",
            (0, 12, -0.5),
            [
                Box((-2.2, 9.8, -8), (2.2, 13.4, 0), ribs),
                Box((-3.7, 9, -12.5), (3.7, 13.9, -7), stuff((88, 80, 70), 0.2, 0.2, 0.1, ragged=2, seed=45)),
                *knobs(-11, -1),
            ],
        ),
        "tete": Bone(
            "torse",
            (0, 12.4, 8.5),
            [
                Box((-1.4, 10.8, 8), (1.4, 13.7, 12.5), skin),
                Box((-3.4, 10.7, 11.5), (3.4, 16.6, 18), head, fine=2),
                Box((-3, 10, 12.5), (3, 10.8, 17.6), gum),
                *crown(9.2, 10.9),
                Box((3.35, 3.5, 12), (3.9, 16, 16), torn_hair(9)),
                Box((-3.9, 5, 12), (-3.35, 16, 15.4), torn_hair(8)),
                Box((-3.2, 8, 11), (3.2, 16.8, 11.6), torn_hair(8)),
            ],
        ),
        "machoire": Bone(
            "tete",
            (0, 10.6, 12),
            [
                Box((-3.1, 7.9, 11.6), (3.1, 9.4, 18.1), skin),
                Box((-2.5, 9.3, 12.5), (2.5, 9.7, 17.4), gum),
                Box((-0.9, 9.6, 13), (0.9, 10, 19.5), stuff((132, 34, 44), 0.1, 0.1, seed=46)),
                *crown(9.2, 10.4),
            ],
        ),
        **pair("bras", "torse", (4.4, 13, 7), [Box((3.5, 2.6, 6.1), (5.3, 13.8, 7.9), limb)]),
        **pair(
            "avant",
            "bras_g",
            (4.4, 3, 7),
            [
                Box((3.7, -13.6, 6.3), (5.1, 3.8, 7.7), limb),
                Box((3.3, -15.8, 5.7), (5.5, -13.2, 9), claw),
                *[
                    Box(
                        (3.3 + 0.8 * k, -16, 8.8),
                        (3.9 + 0.8 * k, -15.2, 11.6 - 0.5 * abs(k - 1)),
                        claw,
                        fine=2,
                    )
                    for k in range(3)
                ],
            ],
        ),
        **pair("cuisse", "bassin", (3.2, 12, -9.5), [Box((2.2, 2.8, -10.6), (4.3, 12.8, -8.4), limb)]),
        **pair(
            "jambe",
            "cuisse_g",
            (3.2, 3, -9.5),
            [
                Box((2.5, -12, -10.2), (3.9, 3.8, -8.8), limb),
                Box((2.2, -14, -10.4), (4.3, -11.8, -5.6), claw),
            ],
        ),
    }
    # an arm goes up and out from the shoulder, then down to the ground
    prop = lambda a, b, c, d: {
        "bras_g": (a, 0, 122),
        "avant_g": (0, 0, -134 + b),
        "bras_d": (c, 0, -122),
        "avant_d": (0, 0, 134 - d),
    }
    back = lambda a, b, c, d: {
        "cuisse_g": (a, 0, 114),
        "jambe_g": (0, 0, -126 + b),
        "cuisse_d": (c, 0, -114),
        "jambe_d": (0, 0, 126 - d),
    }
    listen = lambda turn, lean, jaw, s: {
        "torse": (-4 + 2 * s, 0, 0),
        "tete": (-8, turn, lean),
        "machoire": (jaw, 0, 0),
        **prop(-12, 0, -12, 0),
        **back(14, 0, 14, 0),
    }
    crawl = lambda reach, jaw, high: (
        lambda s, c: {
            "torse": (-3, 6 * s, 5 * s, 0, 0.8 * abs(s), 0),
            "bassin": (2, -10 * s, -6 * s),
            "tete": (-10 - high, -8 * s, 14 * c),
            "machoire": (jaw + 6 * c, 0, 0),
            **prop(-10 - reach * s, 10 * max(0, c), -10 + reach * s, 10 * max(0, -c)),
            **back(12 + reach * s, 9 * max(0, -c), 12 - reach * s, 9 * max(0, c)),
        }
    )
    return Creature(
        "rampante",
        bones,
        {
            "repos": Move(
                [
                    listen(0, 0, 8, 0),
                    listen(38, 12, 5, 1),
                    listen(38, 26, 12, 0),
                    listen(-42, -10, 6, 1),
                    listen(-42, -30, 16, 0),
                ],
                9,
            ),
            "marche": Move(cycle(4, crawl(26, 10, 0)), 36, step=True),
            "court": Move(cycle(4, crawl(40, 46, 14)), 58, step=True),
        },
        sizes=(1.1,),
        shadow=0.7,
        runs=17,
    )


# ---------------------------------------------------------------------- Hanako
def hanako():
    """All that one sees of her face, between two locks of wet hair, is an eye."""
    flesh, white, red = (196, 196, 190), (208, 204, 194), (128, 26, 34)
    skin = stuff(flesh, 0.16, 0.1, 0.1, (70, 58, 70), seed=51)
    shirt = stuff(white, 0.1, 0.14, 0.12, (92, 70, 58), seed=52)
    skirt = stuff(red, 0.1, 0.45, 0.1, ragged=2, seed=53)
    nails = stuff((40, 30, 36), 0.1, 0.1, 0.1, seed=54)

    def curtain(w, h):  # the hole before her left eye
        return {(x, y): None for x in (5, 6) for y in (3, 4, 5)}

    face = drawn(
        """
              
              
              
              
        kkkkk 
        kkkkk 
        kkkkk 
        kkkkk 
              
   kkkkkkkk   
   krkrkrkk   
    kkkkkk    
""",
        {"k": BLACK, "r": GUM},
    )
    straps = lambda w, h: {
        (x, y): red for x in (w // 4 - 1, w // 4, w - w // 4 - 1, w - w // 4) for y in range(h)
    }
    bones = {
        "torse": Bone(
            None,
            (0, 14, 0),
            [
                Box((-3.6, 13.5, -2.1), (3.6, 22.6, 2.1), over(over(shirt, straps), straps, "back")),
                Box((-3.8, 13.2, -2.3), (3.8, 15.2, 2.3), stuff(red, 0.1, 0.1, 0.2, seed=55)),
                Box((-2.4, 21.6, -2.4), (2.4, 23, 2.4), shirt),
            ],
        ),
        **pair(
            "jambe",
            None,
            (1.7, 14, 0),
            [
                Box((-0.1, 7, -3), (4.4, 14.4, 3), skirt, fine=2),
                Box((0.7, 0, -1), (2.7, 8, 1), skin),
                Box((0.6, 0, -1), (2.9, 1, 3), skin),
            ],
        ),
        "tete": Bone(
            "torse",
            (0, 22.6, 0),
            [
                Box((-1, 22, -1), (1, 25, 1), skin),
                Box(
                    (-3.5, 24, -3.3),
                    (3.5, 30.4, 3.3),
                    over(stuff(flesh, 0.12, 0.06, 0.1, seed=56), face),
                    fine=2,
                ),
                Box((-4, 28.8, -3.9), (4, 31.2, 3.9), hair),
                Box((3.4, 14, -3.8), (4.5, 31, 3.7), torn_hair(9)),
                Box((-4.5, 13, -3.8), (-3.4, 31, 3.7), torn_hair(9)),
            ],
        ),
        "frange": Bone(
            "tete",
            (0, 30.8, 3.6),
            [
                Box(
                    (-4.1, 12.5, 3.5),
                    (4.1, 31.1, 4.4),
                    over(
                        over(torn_hair(9), curtain),
                        lambda w, h: {(w - 1 - x, y): None for x, y in curtain(w, h)},
                        "back",
                    ),
                )
            ],
        ),
        "oeil": Bone(
            "tete",
            (2.4, 27.3, 3.3),
            [Box((1.7, 26.8, 3.32), (2.7, 27.7, 3.5), stuff((255, 60, 44), 0, edge=0))],
            glow=15,
        ),
        "cheveux": Bone("tete", (0, 30, -3.8), [Box((-4.3, 9.5, -5.4), (4.3, 31, -3.7), torn_hair(10))]),
        **pair(
            "bras",
            "torse",
            (4.3, 21.8, 0),
            [Box((3.4, 17, -1.4), (6, 22.6, 1.4), shirt), Box((3.9, 12.6, -0.85), (5.6, 18, 0.85), skin)],
        ),
        **pair(
            "avant",
            "bras_g",
            (4.75, 13, 0),
            [
                Box((4, 3.6, -0.75), (5.5, 13.4, 0.75), skin),
                Box((3.8, 2, -1.2), (5.7, 4, 1.2), skin),
                *[
                    Box(
                        (4.4, -1.6 + 0.6 * abs(k - 1.5), -1.2 + 0.65 * k),
                        (5, 2.4, -0.75 + 0.65 * k),
                        nails,
                        fine=2,
                    )
                    for k in range(4)
                ],
            ],
        ),
    }
    twitch = lambda head, turn, s: {
        "torse": (8 + 2 * s, 0, 2 * s),
        "tete": (3, turn, head),
        "frange": (-5, 0, -head / 6),
        "cheveux": (-6, 0, -head / 3),
        **both("bras", -4 + 2 * s, 0, 3),
        **both("avant", -8, 0, 0),
    }
    limp = lambda s, c: {
        "torse": (16 + 3 * abs(s), 4 * s, 6 * s),
        "tete": (10, 0, -13 + 9 * s),
        "frange": (-22 + 5 * c, 0, 6),
        "cheveux": (-4 + 4 * c, 0, 6 * s),
        **both("jambe", -26 * s, 0, 1, 12 * s),
        **both("bras", -8 + 6 * s, 0, 4, -8 - 6 * s),
        **both("avant", -12, 0, -2),
    }
    chase = lambda s, c: {
        "torse": (36, 8 * s, 6 * s, 0, 1.2 * abs(c) - 1, 0),
        "tete": (-32 + 6 * c, 14 * s, 24 * s),
        "frange": (12 + 8 * c, 0, 0),
        "cheveux": (46 + 10 * c, 0, 8 * s),
        **both("jambe", -46 * s, 0, 1, 46 * s),
        **both("bras", -108 + 22 * s, 0, 10, -108 - 22 * s),
        **both("avant", -26 - 14 * s, 0, -6, -26 + 14 * s),
    }
    knock = lambda up: {
        "torse": (14, 12, 0),
        "tete": (24, -6, 8),
        "frange": (-34, 0, 0),
        "bras_g": (-4, 0, 4),
        "bras_d": (-74 - 12 * up, 0, -4),
        "avant_d": (-14 - 52 * up, 0, 0),
    }
    return Creature(
        "hanako",
        bones,
        {
            "repos": Move(
                [twitch(0, 0, 0), twitch(9, 5, 1), twitch(26, 8, 0), twitch(28, 6, 1), twitch(-15, -12, 0)], 9
            ),
            "marche": Move(cycle(4, limp), 32, step=True),
            "court": Move(cycle(4, chase), 66, step=True),
            "frappe": Move([knock(1), knock(0)], 4),
        },
        sizes=(1,),
        shadow=0.45,
        runs=20,
    )


# ---------------------------------------------------------------------- those that only stand there
def doll(cloth, pose=0, rope=False):
    """A doll in a kimono, as in the houses of the old families. pose: 0 waits, 1 wants to be held, 2 bites."""
    china = (228, 220, 208)
    r = stuff(cloth, 0.1, 0.2, 0.12, seed=61)
    blossom = lambda w, h: {
        (x, y): (222, 182, 176) if (x * 5 + y * 3) % 11 else (212, 168, 84)
        for x in range(w)
        for y in range(h)
        if (x * 7 + y * 4) % 13 < 2
    }
    silk = over(r, blossom)
    skin = stuff(china, 0.06, 0.03, 0.08, seed=62)
    look = {
        0: """
            
            
            
            
 kkk    kkk 
 kwk    kwk 
 kkk    kkk 
        c   
     rr c   
       c    
            
""",
        1: """
            
            
            
  c         
 ckk    kkk 
 kck    kkk 
 kkc    kkk 
   c        
   rrrrrr   
    rrrr    
            
""",
        2: """
            
            
            
 kkk   c    
 kkk    ckk 
 kkk    kck 
  b     kkk 
  bkkkkkkk  
  bkwkwkwk  
   kkkkkkk  
   kwkwkwk  
""",
    }[pose]
    colours = {"k": BLACK, "w": (226, 222, 210), "c": (110, 92, 88), "r": (146, 26, 36), "b": (120, 18, 26)}
    lean = {0: 0, 1: 22.5, 2: -22.5}[pose]
    neck = (0, 11.5, 0)
    head = lambda a, b, paint, fine=1.0: Box(a, b, paint, ("z", lean, neck) if lean else None, fine)
    lock = stuff(HAIR, 0.08, 0.4, 0.05, ragged=1, edge=0.05, seed=63)
    reach = {0: 0, 1: -45, 2: -45}[pose]
    sleeve = lambda s: [
        Box(
            tuple(p for p in (min(s * 2.6, s * 4.6), 5.6, -1.6)),
            (max(s * 2.6, s * 4.6), 11.3, 1.6),
            silk,
            ("x", reach if s > 0 or pose == 1 else 0, (s * 3.6, 10.8, 0)) if reach else None,
        ),
        Box(
            (min(s * 3, s * 4.2), 4.2, -0.6),
            (max(s * 3, s * 4.2), 6, 0.6),
            skin,
            ("x", reach if s > 0 or pose == 1 else 0, (s * 3.6, 10.8, 0)) if reach else None,
        ),
    ]
    boxes = [
        Box((-3.4, 0, -2.4), (3.4, 5, 2.4), silk),
        Box((-2.9, 4.6, -2), (2.9, 11.6, 2), silk),
        Box((-3.1, 6.4, -2.2), (3.1, 8.9, 2.2), stuff((186, 146, 70), 0.12, 0.15, 0.1, seed=64)),
        Box((-1.8, 5.8, -3.2), (1.8, 9.2, -2.1), stuff((186, 146, 70), 0.12, 0.3, 0.1, seed=65)),
        *sleeve(1),
        *sleeve(-1),
        head((-3, 11.7, -2.8), (3, 17.2, 2.8), over(skin, drawn(look, colours)), 2),
        head((-3.4, 15.8, -3.2), (3.4, 18, 3.2), hair),
        head((-3.3, 15.1, 2.7), (3.3, 17.8, 3.3), lock, 2),
        head((2.7, 11.4, -3.3), (3.6, 17.8, 2.2), lock, 2),
        head((-3.6, 11.4, -3.3), (-2.7, 17.8, 2.2), lock, 2),
        head((-3.4, 11.2, -3.7), (3.4, 17.8, -2.7), lock, 2),
    ]
    if rope:
        hemp = stuff((132, 112, 80), 0.2, 0.2, seed=66)
        boxes += [
            Box((-1.5, 11.2, -1.5), (1.5, 12, 1.5), hemp),
            Box((-0.4, 11, -3.6), (0.4, 24, -2.9), hemp),
            *[Box((s * 1.5 - 0.6, -2.6, -0.6), (s * 1.5 + 0.6, 0.4, 0.8), skin) for s in (1, -1)],
        ]
    return boxes


def jizo():
    """A small stone guardian of lost children, with its red bib."""
    grey = (128, 130, 126)
    stone = stuff(grey, 0.24, 0.05, 0.12, (74, 88, 58), seed=71)
    wool = stuff((156, 34, 38), 0.14, 0.25, 0.1, ragged=1, seed=72)
    look = drawn(
        """
            
            
            
            
 kkk    kkk 
   k    k   
     kk     
            
    kkkk    
            
""",
        {"k": mix(grey, INK, 0.55)},
    )
    return [
        Box((-4.4, 0, -3.4), (4.4, 1.6, 3.4), stone),
        Box((-3.4, 1.4, -2.5), (3.4, 9, 2.5), stone),
        Box((-3.8, 1.4, -2.8), (3.8, 4, 2.8), stone),
        Box((-1.2, 5, 2.2), (1.2, 7.4, 3.4), stone),
        Box((-3.1, 5.4, 2.4), (3.1, 9.4, 3.1), wool),
        Box((-3.2, 8.2, -2.7), (3.2, 9.4, 2.7), stuff((156, 34, 38), 0.14, 0.25, 0.1, seed=73)),
        Box((-2.9, 9.2, -2.8), (2.9, 14.4, 2.6), over(stuff(grey, 0.2, 0.03, 0.1, seed=74), look), fine=2),
        Box((-3.1, 13, -3), (3.1, 15.4, 2.8), stuff((156, 34, 38), 0.14, 0.35, 0.05, seed=75)),
    ]


def traveller(woman, seated):
    """Nobody ever remembers the face of who sat opposite. These have none."""
    coat = (104, 82, 64) if woman else (58, 60, 70)
    dark_ = (46, 40, 48) if woman else (36, 38, 46)
    flesh = (208, 186, 168)
    k = 81 + 2 * woman
    cloth, low = stuff(coat, 0.1, 0.12, 0.1, seed=k), stuff(dark_, 0.1, 0.12, 0.1, seed=k + 1)
    skin, shoe = stuff(flesh, 0.07, 0.03, 0.12, seed=85), stuff((26, 22, 26), 0.08, seed=86)
    smooth = over(
        skin, lambda w, h: {(x, y): mix(flesh, INK, 0.16) for x in (3, 4, w - 5, w - 4) for y in (5, 6)}
    )
    front = lambda w, h: (
        {(x, y): (196, 190, 182) for x in (w // 2 - 1, w // 2) for y in range(5)}
        | ({} if woman else {(w // 2, y): (104, 34, 40) for y in range(5)})
    )
    y = 0 if seated else 13.5  # the seat, or the hips
    top = [
        Box((-4, y, -2.3), (4, y + 11.5, 2.3), over(cloth, front)),
        Box((-1.2, y + 11, -1.2), (1.2, y + 13.2, 1.2), skin),
        Box((-3.2, y + 12.6, -3), (3.2, y + 19.4, 3), smooth, fine=2),
        Box((-3.5, y + 17.6, -3.4), (3.5, y + 20, 3.3), hair),
        Box((-3.5, y + (11.5 if woman else 14.5), -3.6), (3.5, y + 18.5, -2.6), hair),
        *[
            Box((s * 3.35 - 0.35, y + (12.6 if woman else 16), -3.2), (s * 3.35 + 0.35, y + 18.5, 0.8), hair)
            for s in (1, -1)
        ],
    ]
    if seated:
        legs = [
            part
            for s in (1, -1)
            for part in (
                Box((s * 2 - 1.6, -0.2, -2), (s * 2 + 1.6, 3.4, 8.6), low),
                Box((s * 2 - 1.4, -9, 5.8), (s * 2 + 1.4, 0.4, 8.4), low),
                Box((s * 2 - 1.5, -10.2, 5.6), (s * 2 + 1.5, -8.6, 10), shoe),
                Box((s * 4.9 - 1.2, y + 4.4, -1.6), (s * 4.9 + 1.2, y + 11.3, 1.6), cloth),
                Box((s * 4.4 - 1.1, 3.4, -1), (s * 4.4 + 1.1, 5.6, 6), cloth),
                Box((s * 3.6 - 0.9, 3.4, 5.6), (s * 3.6 + 0.9, 5, 8), skin),
            )
        ]
    else:
        legs = [
            part
            for s in (1, -1)
            for part in (
                Box((s * 2 - 1.6, 1, -1.6), (s * 2 + 1.6, 14, 1.6), low),
                Box((s * 2 - 1.7, 0, -1.7), (s * 2 + 1.7, 1.6, 3), shoe),
                Box((s * 5.1 - 1.2, 12, -1.6), (s * 5.1 + 1.2, 24.6, 1.6), cloth),
                Box((s * 5.1 - 0.9, 9.4, -1.1), (s * 5.1 + 0.9, 12.2, 1.1), skin),
            )
        ]
        if woman:
            legs.append(Box((-4.4, 6, -2.7), (4.4, 14, 2.7), stuff(coat, 0.1, 0.3, 0.1, ragged=1, seed=87)))
    return top + legs


# ---------------------------------------------------------------------- what the puzzles are made of (enigmes.py)
def bell():
    """A temple bell, hung by a red rope: struck from outside, it has no clapper."""
    bronze = (112, 116, 92)
    metal = stuff(bronze, 0.18, 0.08, 0.1, (64, 96, 82), seed=91)
    band = stuff((82, 80, 62), 0.16, 0.05, 0.05, seed=92)
    knobs = lambda w, h: {(x, y): (168, 166, 128) for x in range(1, w, 3) for y in range(1, h - 1, 2)}
    rope = stuff((150, 32, 38), 0.15, 0.3, seed=93)
    return [
        Box((-4.6, 0, -4.6), (4.6, 1.6, 4.6), band),
        Box((-4.2, 1.6, -4.2), (4.2, 6.4, 4.2), metal),
        Box((-4.4, 6.2, -4.4), (4.4, 7, 4.4), band),
        Box((-3.9, 7, -3.9), (3.9, 11, 3.9), over(metal, knobs)),
        Box((-3, 11, -3), (3, 12.4, 3), metal),
        Box((-1, 12.2, -1.6), (1, 14.4, 1.6), band),
        Box((-0.5, 13.6, -0.5), (0.5, 31, 0.5), rope),
    ]


def stele():
    """A stone for somebody who was never found; the name is written by the game."""
    grey = (104, 106, 108)
    stone = stuff(grey, 0.2, 0.08, 0.14, (66, 84, 58), seed=94)
    smooth = stuff((74, 76, 80), 0.1, 0.04, 0.05, seed=95)
    return [
        Box((-8, 0, -4), (8, 2.4, 4), stone),
        Box((-7, 2.2, -2), (7, 21, 2), stone),
        Box((-6, 20.6, -1.8), (6, 22.4, 1.8), stone),
        Box((-6, 4, -2.3), (6, 19.6, 2.3), smooth),
        Box((-1.6, 2.2, 2.4), (1.6, 3.6, 4.2), stuff((62, 48, 40), 0.15, seed=96)),
    ]


def heart():
    """What the roots of the burrow drink from."""
    flesh, bark = stuff((142, 24, 30), 0.3, 0.25, 0.2, seed=97), stuff((70, 52, 42), 0.2, 0.3, 0.1, seed=98)
    veins = lambda w, h: {
        (x, y): (222, 82, 60) for x in range(w) for y in range(h) if (x * 3 + y * 5) % 7 == 0
    }
    root = lambda x, z, turn: Box((x - 0.8, -8, z - 0.8), (x + 0.8, 9, z + 0.8), bark, ("z", turn, (x, 0, z)))
    return [
        Box((-4, 0, -3.4), (4, 7, 3.4), over(flesh, veins), fine=1.5),
        Box((-3, -2.4, -2.6), (3, 0.2, 2.6), flesh),
        Box((-3, 6.8, -2.4), (0.4, 9, 2.4), flesh),
        Box((1, 6.8, -1.6), (3.2, 10, 1.6), flesh),
        root(-4.4, 0, 22.5),
        root(4.4, 0, -22.5),
        root(-2, -3.6, -22.5),
        root(2, 3.6, 22.5),
    ]


def statue():
    """The skin of a guardian that is about to take the face of a player: the only ones with the shape of one."""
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


# ---------------------------------------------------------------------- the village, and who is looked after
def villager():
    """One of those who walk at night with a lantern. Under the hat there is nothing to recognise."""
    cloth = stuff((52, 50, 62), 0.12, 0.25, 0.12, MUD, 2, seed=101)
    fold = stuff((44, 42, 54), 0.12, 0.25, 0.1, seed=102)
    skin = stuff((206, 198, 184), 0.06, 0.04, 0.1, seed=103)
    straw = stuff((150, 126, 82), 0.2, 0.3, 0.1, seed=104)
    paper = stuff((255, 214, 142), 0.08, 0.02, 0.1, edge=0.2, seed=105)
    wood = stuff((60, 42, 32), 0.15, 0.2, seed=106)
    collar = lambda w, h: {
        (w // 2 + s * k, k): (150, 146, 140) for k in range(min(h, 6)) for s in ((1, -1) if k < 3 else (1,))
    }
    bones = {
        "torse": Bone(
            None,
            (0, 16, 0),
            [
                Box((-4.6, 16, -2.8), (4.6, 27, 2.8), over(fold, collar)),
                Box((-4.9, 0.6, -3.4), (4.9, 17, 3.4), cloth),
                Box((-5, 15, -3.2), (5, 18, 3.2), stuff((92, 38, 44), 0.15, 0.1, seed=107)),
            ],
        ),
        "tete": Bone(
            "torse",
            (0, 27, 0),
            [
                Box((-1.2, 26, -1.2), (1.2, 29, 1.2), skin),
                Box((-3.6, 28, -3.4), (3.6, 35.6, 3.4), skin),
                Box((-3.9, 30, -3.8), (3.9, 36, 0.4), hair),
                Box((-8, 34.2, -8), (8, 35.2, 8), straw),
                Box((-5.6, 35, -5.6), (5.6, 36.4, 5.6), straw),
                Box((-3, 36.2, -3), (3, 37.8, 3), straw),
            ],
        ),
        "bras_g": Bone(
            "torse",
            (5.2, 25, 0),
            [
                Box((4.5, 15, -2), (7.5, 26, 2), fold),
                Box((5.2, 13, -0.8), (6.8, 15.4, 0.8), skin),
                Box((5.7, 13.4, -2), (6.3, 14, 9), wood),
            ],
        ),
        "lampion": Bone(
            "bras_g",
            (6, 13.6, 8.4),
            [
                Box((5.8, 11.6, 8.2), (6.2, 13.6, 8.6), wood),
                Box((3.9, 5, 6.3), (8.1, 11, 10.5), paper),
                Box((4.4, 10.9, 6.8), (7.6, 11.7, 10), wood),
                Box((4.4, 4.4, 6.8), (7.6, 5.1, 10), wood),
            ],
            15,
        ),
        "bras_d": Bone(
            "torse",
            (-5.2, 25, 0),
            [Box((-7.5, 13, -2), (-4.5, 26, 2), fold), Box((-6.8, 10.6, -0.8), (-5.2, 13.4, 0.8), skin)],
        ),
    }
    walk = lambda s, c: {
        "torse": (3, 2 * s, 3 * s, 0, 0.5 * abs(s), 0),
        "tete": (10, -2 * s, -3 * s),
        "bras_g": (-38 + 3 * c, 0, 4),
        "lampion": (36 + 8 * c, 0, 7 * s),
        "bras_d": (5 * c, 0, -4),
    }
    still = lambda turn, lean: {
        "torse": (2, 0, 0),
        "tete": (4, turn, lean),
        "bras_g": (-38, 0, 4),
        "lampion": (36, 0, 0),
        "bras_d": (0, 0, -4),
    }
    return Creature(
        "villageois",
        bones,
        {
            "repos": Move([still(0, 0), still(0, 24), still(0, 24), still(0, -8)], 16),
            "marche": Move(cycle(4, walk), 34, step=True),
        },
        shadow=0.5,
    )


def patient():
    """Bandages where her face should be, and she knows when she is looked at."""
    gown = stuff((196, 208, 204), 0.08, 0.2, 0.1, (92, 40, 40), 3, seed=111)
    band = over(
        stuff((214, 206, 188), 0.1, 0.02, 0.1, seed=112),
        lambda w, h: {
            (x, y): (150, 140, 122) for x in range(w) for y in range(h) if (y * 2 + x // 3) % 5 == 0
        },
    )
    blood = lambda w, h: {
        (x, y): mix((132, 26, 30), (60, 10, 14), 0.2 * ((x + y) % 3))
        for x in range(w)
        for y in range(h)
        if abs(x - w * 0.32) + abs(y - h * 0.42) < 2.4
        or abs(x - w * 0.7) + abs(y - h * 0.42) < 1.8
        or abs(x - w * 0.32) < 0.8
        and y > h * 0.42
    }
    skin = stuff((188, 180, 168), 0.14, 0.12, 0.12, (70, 66, 84), seed=113)
    nail = stuff((58, 44, 42), 0.15, 0.2, seed=114)
    bones = {
        "torse": Bone(
            None,
            (0, 15, 0),
            [Box((-4.4, 14, -2.5), (4.4, 27, 2.5), gown), Box((-4.8, 7, -3), (4.8, 16, 3), gown)],
        ),
        "tete": Bone(
            "torse",
            (0, 27, 0),
            [
                Box((-1.2, 26, -1.2), (1.2, 29, 1.2), skin),
                Box((-3.8, 28, -3.6), (3.8, 36, 3.6), over(band, blood), fine=2),
                Box((3.5, 18, -1.6), (4.4, 34, 2.4), torn_hair(7)),
                Box((-4.4, 20, -1.6), (-3.5, 34, 2.4), torn_hair(6)),
                Box((-3.6, 19, -4.2), (3.6, 35, -3.4), torn_hair(8)),
                Box((-1.6, 28.6, 3.5), (1.6, 30.8, 3.9), void),
                Box((1.8, 24.5, 3.5), (2.6, 29.4, 3.8), band),
            ],
        ),
        **pair(
            "bras",
            "torse",
            (5, 26, 0),
            [Box((4.4, 15.6, -1.1), (6.4, 26.6, 1.1), skin), Box((4.3, 21.5, -1.5), (6.7, 26.8, 1.5), gown)],
        ),
        **pair(
            "avant",
            "bras_g",
            (5.4, 16, 0),
            [
                Box((4.6, 5, -0.9), (6.2, 16.4, 0.9), skin),
                Box((4.4, 8, -1.1), (6.4, 11.4, 1.1), band),
                *[
                    Box((4.5, 1.4, -1.1 + 0.8 * k), (5.1, 5.4, -0.6 + 0.8 * k), nail, fine=2)
                    for k in range(3)
                ],
            ],
        ),
        **pair(
            "jambe",
            None,
            (2.2, 14, 0),
            [Box((1.2, 0, -1.1), (3.4, 14, 1.1), skin), Box((1, 0, -1.2), (3.6, 1.2, 3), skin)],
        ),
    }
    stands = lambda turn, lean, d=0: {
        "torse": (4, 0, 3 + d),
        "tete": (12, turn, lean),
        **both("bras", -4, 0, 5),
        **both("avant", -8, 0, 0),
    }
    comes = lambda s, c: {
        "torse": (16, 4 * s, 4 * s, 0, 0.7 * abs(c), 0),
        "tete": (-10, -6 * s, 16 * s),
        **both("bras", -86 + 14 * s, 0, 14, -86 - 14 * s),
        **both("avant", -14 - 10 * c, 0, 0, -14 + 10 * c),
        **both("jambe", 46 * s, 0, 0, -46 * s),
    }
    return Creature(
        "patiente",
        bones,
        {
            "repos": Move([stands(0, 26), stands(0, 30, 1), stands(8, 34), stands(0, -22, -2)], 13),
            "marche": Move(cycle(4, comes), 40, step=True),
            "court": Move(cycle(4, comes), 60, step=True),
        },
        shadow=0.5,
    )


def framed(n):
    """A family on a wall: n of them, from the tallest to the smallest, and no face drawn."""
    wood, grey = stuff((62, 42, 30), 0.16, 0.2, seed=121), stuff((176, 164, 138), 0.06, 0.02, 0.1, seed=122)
    ink, pale = (54, 46, 44), (214, 204, 182)
    heights = (12, 10.6, 8.6, 7.4, 6)[:n]

    def family(w, h):
        out, step = {}, w / n
        for j, tall in enumerate(heights):
            mid, top = round(step * (j + 0.5) - 0.5), round(h - 1.35 * tall)
            for y in range(top, h - 1):
                wide = 1 if y < top + 4 else 2
                for x in range(mid - wide, mid + wide + 1):
                    if 0 <= x < w and y != top + 4:
                        head = top < y < top + 4 and x != mid - 2
                        out[x, y] = pale if head else mix(ink, (120, 90, 80), 0.16 * (j % 3))
        return out

    return [
        Box((-10, 0, 0), (10, 13.4, 0.8), over(grey, family), fine=1.6),
        Box((-10.8, -0.8, 0), (10.8, 0.2, 1.4), wood),
        Box((-10.8, 13.2, 0), (10.8, 14.2, 1.4), wood),
        Box((-10.8, 0, 0), (-9.8, 13.4, 1.4), wood),
        Box((9.8, 0, 0), (10.8, 13.4, 1.4), wood),
    ]


def bowl():
    """Rice, still warm, and two sticks laid across it."""
    red, rice = stuff((150, 38, 40), 0.12, 0.05, 0.2, seed=123), stuff((236, 230, 214), 0.1, seed=124)
    stick = stuff((74, 46, 32), 0.1, 0.1, seed=125)
    return [
        Box((-1.6, 0, -1.6), (1.6, 0.8, 1.6), red),
        Box((-2.8, 0.7, -2.8), (2.8, 3, 2.8), red),
        Box((-2.3, 2.8, -2.3), (2.3, 3.8, 2.3), rice),
        Box((-3.6, 3.7, -0.9), (3.8, 4.1, -0.5), stick),
        Box((-3.6, 3.7, 0.2), (3.8, 4.1, 0.6), stick),
    ]


def telephone():
    """The black one of all the houses of that time."""
    black = stuff((26, 25, 30), 0.12, 0.05, 0.1, edge=0.2, seed=126)
    dial = lambda w, h: {
        (x, y): (196, 188, 168)
        for x in range(w)
        for y in range(h)
        if 3 < (x - w / 2 + 0.5) ** 2 + (y - h / 2 + 0.5) ** 2 < 11
    }
    return [
        Box((-4.4, 0, -3.6), (4.4, 2.4, 3.6), black),
        Box((-3.6, 2.2, -3), (3.6, 4.6, 2.4), black),
        Box((-2.6, 2.4, 2.4), (2.6, 7.4, 3), over(black, dial), ("x", -22.5, (0, 2.4, 2.4)), fine=1.6),
        Box((-1.6, 4.5, -2), (1.6, 5.8, 0), black),
        Box((-6, 5.6, -2), (6, 7, 0), black),
        Box((-6.4, 4.4, -2.4), (-4, 6.6, 0.4), black),
        Box((4, 4.4, -2.4), (6.4, 6.6, 0.4), black),
    ]


XRAYS = {  # what is wrong with each patient, as the light shows it
    "main": """
      #  #
   #  #  #  #
   #  #  #  #  #
   #  #  #  #  #
 # #  #  #  # #
 #  # # # ## #
  # #########
   ##########
    ########
    #######
     #####
     ## ##
     ## ##
     ## ##""",
    "crane": """
    #######
   #########
  ###########
  ###########
  ###########
  ###########
  ###########
   ####+####
   ####+####
    #######
     # # #
    #######
    # # # #
     #####""",
    "coeurs": """
       ##
  ####.##.####
 #     ##     #
  ##++ ## ++##
 # +++ ## +++ #
  #++++##++++#
 #  ++ ## ++  #
  ##   ##   ##
 #     ##     #
  ##   ##   ##
       ##
      ####
     ##  ##
       ##""",
    "cle": """
       ##
   ### ## ###
  #    ##    #
   ### ## ###
  #    ##    #
   ##  ##  ##
    +++
   +   +
   +   +
    +++
     +
     ++
     +
     +++""",
    "colonne": """
       ##
       ##
      ####
       ##
     ####
   ###
  ##
   ####
      ####
         ##
       ####
      ##
      ####
       ##""",
    "dents": """
  ############
 ##############
 #            #
 # + + + + +  #
 # # # # # #  #
   # # # # #
  + + + + + +
  # # # # # #
 #            #
 # # # # # #  #
 # + + + + +  #
 ##############
  ############
    ########""",
}


def xray(art):
    """A sheet of film on a lamp."""
    frame, film = stuff((92, 98, 100), 0.12, 0.05, seed=127), stuff((26, 52, 66), 0.12, 0.05, seed=128)
    dots = {
        (x + 1, y + 1): c
        for (x, y), c in drawn(art, {"#": (196, 226, 232), "+": (255, 122, 96)}).items()
        if c
    }
    return [
        Box((-8, 0, 0), (8, 16, 0.8), over(film, dots)),
        Box((-9, -1, 0), (9, 0.2, 1.4), frame),
        Box((-9, 15.8, 0), (9, 17, 1.4), frame),
        Box((-9, 0, 0), (-7.9, 16, 1.4), frame),
        Box((7.9, 0, 0), (9, 16, 1.4), frame),
    ]


def paper_lantern(lit):
    """One for each of those who were lost: grey as long as nobody says their name."""
    paper = stuff((255, 206, 128) if lit else (118, 116, 120), 0.08, 0.04, 0.12, edge=0.2, seed=129)
    ribs = lambda w, h: {
        (x, y): (190, 120, 60) if lit else (78, 76, 82) for x in range(w) for y in range(1, h, 3)
    }
    sides = paper
    for face in ("front", "back", "left", "right"):
        sides = over(sides, ribs, face)
    wood = stuff((44, 32, 30), 0.15, 0.1, seed=130)
    return [
        Box((-3.4, 0, -3.4), (3.4, 1.2, 3.4), wood),
        Box((-4.4, 1, -4.4), (4.4, 12, 4.4), sides),
        Box((-3.4, 11.8, -3.4), (3.4, 13, 3.4), wood),
        Box((-0.5, 12.8, -0.5), (0.5, 15, 0.5), wood),
    ]


FIGURES = {  # name -> boxes, the middle of the model
    "poupee_0": (doll((120, 26, 38)), 8),
    "poupee_1": (doll((120, 26, 38), 1), 8),
    "poupee_2": (doll((120, 26, 38), 2), 8),
    "pendue_0": (doll((104, 96, 92), 1, rope=True), 8),
    "pendue_1": (doll((96, 40, 52), 2, rope=True), 8),
    "jizo": (jizo(), 8),
    "homme_debout": (traveller(False, False), 16),
    "femme_debout": (traveller(True, False), 16),
    "homme_assis": (traveller(False, True), 5),
    "femme_assise": (traveller(True, True), 5),
    "cloche": (bell(), 12),
    "stele": (stele(), 11),
    "coeur": (heart(), 0),
    **{f"photo_{n}": (framed(n), 7) for n in (2, 3, 4, 5)},
    **{f"radio_{k}": (xray(art), 8) for k, art in enumerate(XRAYS.values(), 1)},
    "bol": (bowl(), 0),
    "telephone": (telephone(), 0),
    "lampion_eteint": (paper_lantern(False), 6),
    "lampion_allume": (paper_lantern(True), 6),
}
CREATURES = {c.name: c for c in (counter(), girl(), inspector(), crawler(), hanako(), villager(), patient())}
STILL = [
    Creature(name, {"tout": Bone(None, (0, middle, 0), boxes)}, {"repos": Move([{}], 20)})
    for name, (boxes, middle) in FIGURES.items()
]


def files(light_file):
    """path -> picture or JSON, for the pack."""
    return sculpture.files([*CREATURES.values(), *STILL], light_file) | {
        "assets/minijeux/textures/entity/npc/statue.png": light_file(statue())
    }


def functions(NS):
    return sculpture.functions(CREATURES.values(), NS)


# ---------------------------------------------------------------------- in the game
def creature(name, size, tags, yaw=0, more=""):
    """The data of « summon item_display » for one that moves. Its bones go with whatever cleans the first tag."""
    return sculpture.nbt(CREATURES[name], size, tags, yaw, parts=tags[:1], more=more)


def figure(name, size, tags, yaw=0, more=""):
    """The same for one that only stands there."""
    middle = FIGURES[name][1] * size / 16
    quote = ",".join(f'"{t}"' for t in tags)
    return (
        f"{{Tags:[{quote}],Rotation:[{yaw}f,0f],teleport_duration:2,shadow_radius:{0.35 * size:.2f}f,{more}"
        f'item:{{id:"minecraft:paper",count:1,components:{{"minecraft:item_model":"minijeux:monstre/{name}_tout"}}}},'
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],"
        f"translation:[0f,{middle:g}f,0f],scale:[{size}f,{size}f,{size}f]}}}}"
    )


def asks(name, move):
    """The line that asks a creature (@s) for a pose; None lets it follow its own steps."""
    return f"scoreboard players set @s mj_mo_a {CREATURES[name].asked[move] if move else 0}"
