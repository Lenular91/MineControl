"""The paper theatre of Pictionary: one painter on the stage, and everybody in front of a giant canvas."""

from outils.dessin.bruit import hsh
from outils.dessin.decor import GARDEN, bamboos, gate, haze, isle, lamp
from outils.dessin.formes import box
from outils.dessin.pagoda import RED
from outils.dessin.theatres import (
    BEAM,
    EYE,
    SIT,
    UP,
    H,
    W,
    Y,
    amphitheatre,
    finish,
    garden,
    grove,
    hides,
    pond,
    seen_only,
    stage,
    sweets,
    terraces,
    view,
)


def bicycle(B, x, z, y):
    """The bicycle of the teller, his box of sweets and his small theatre on the rack."""
    for c in (x, x + 5):
        for a, k, b in ((-1, 0, 1), (1, 0, 1), (0, -1, 1), (0, 1, 1)):
            B[c + a, y + 2 + k, z] = "polished_blackstone"
        B[c, y + 2, z] = "iron_block"
    for a in range(1, 5):
        B[x + a, y + 3 + (a > 2), z] = "red_wool"
    B[x + 5, y + 4, z] = B[x + 5, y + 5, z] = "iron_bars"
    B[x + 4, y + 6, z] = B[x + 5, y + 6, z] = "polished_blackstone_slab"
    B[x, y + 4, z] = B[x - 1, y + 4, z] = B[x + 1, y + 4, z] = "barrel[facing=up]"
    for a in (-1, 0, 1):
        B[x + a, y + 7, z] = BEAM
        for k in (5, 6):
            B[x + a, y + k, z] = "white_wool" if a == 0 else BEAM


def kamishibai(g):
    """Pictionary: the blocks; fills ``g`` with what the rules need."""
    B, z = {}, -42
    ground = isle(
        B,
        [(0, -18, 62), (-48, -34, 40), (48, -34, 40), (0, 22, 46)],
        Y,
        20,
        21,
        GARDEN,
        hill=amphitheatre(z),
    )
    pond(B, ground, z)
    stage(B, z, True)
    seats = terraces(B, z)
    # where the one who draws stands: a drum tower at the edge of the lake, right in front of the canvas
    deck = Y + UP
    cz = z + 51
    for x in range(-3, 3):
        for c in range(cz - 1, cz + 2):
            rim = x in (-3, 2) or c != cz
            B[x, deck, c] = BEAM if rim else "bamboo_mosaic"
            if x in (-3, 2) and c != cz:
                box(B, x, ground[x, c] + 1, c, x, deck - 1, c, RED)
            elif rim and (deck - 4) - ground[x, c] > 3:
                B[x, deck - 5, c] = BEAM
            for k in range(1, 4) if rim else ():
                B[x, deck + k, c] = "barrier"
    for x in (-3, 2):
        B[x, deck - 1, cz] = "lantern[hanging=true]"
    painter = (0.0, deck + 1, cz + 0.5)
    assert cz + 0.5 == z + SIT
    corner = (-W // 2, Y + 2, z)
    free = view([painter], *corner) | view(seats, *corner, step=2)
    grove(
        B,
        ground,
        (
            (-62, -8, "cerisier", "geant"),
            (62, -10, "cerisier", "geant"),
            (-46, 6, "erable", "ancien"),
            (45, 8, "saule", "ancien"),
            (-34, 22, "cerisier", "geant"),
            (34, 24, "cerisier", "geant"),
            (-33, 44, "erable", "grand"),
            (32, 45, "cerisier", "grand"),
            (-12, 54, "cerisier", "ancien"),
            (13, 55, "erable", "grand"),
            (-74, -48, "erable", "grand"),
            (74, -50, "cerisier", "grand"),
            (-40, -64, "cerisier", "grand"),
            (40, -65, "cerisier", "ancien"),
            (0, -70, "erable", "ancien"),
        ),
        free,
    )
    for k, (x, c) in enumerate(((-54, -14), (52, -16), (-44, -3), (43, -2), (-30, 33), (29, 34))):
        if (x, c) in ground:
            sweets(B, x, c, max(ground[x + a, c + b] for a in range(-3, 4) for b in (-1, 0, 1)), k)
    bicycle(B, -52, -26, max(ground[x, -26] for x in range(-54, -45)))
    for x, c in (
        *((-50, -20), (49, -20), (-56, -30), (56, -30), (-28, 4), (27, 4), (-12, 6), (11, 6)),
        *((-40, 16), (39, 17), (-28, 26), (27, 27), (-28, 40), (27, 41), (-66, -20), (66, -22)),
    ):
        if (x, c) in ground:
            lamp(B, x, c, ground[x, c])
    gate(B, 0, ground[0, 36] + 1, 36, 6, 11)
    bamboos(B, [(x, c) for (x, c) in ground if c < -54 and hsh(x, c, 95) < 0.35 and ground[x, c] == Y], Y, 95)
    garden(B, ground, z)
    for k, (x, y, c) in enumerate(((-68, 84, 6), (68, 86, 10), (0, 80, 62), (-30, 82, -80), (40, 83, -78))):
        haze(B, x, y, c, 16, 5, 940 + k)
    assert not hides(B, (painter[0], painter[1] + EYE, painter[2]), *corner)
    for x, y, c in seats:
        assert len(hides(B, (x, y + EYE, c), *corner, step=2)) <= W * H // 4 // 10, (x, c)
    B = seen_only("kamishibai", B)
    cx = g["x"]
    g["canvas"] = [(corner[0] + cx, *corner[1:], -1)]
    g["painters"] = [(painter[0] + cx, *painter[1:], 180)]
    return finish(B, g, seats, [painter])
