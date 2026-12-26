"""Buildings, drawn in their own axes: a to the right, b away from the front, height 0 = the ground."""

import math

from kit import (
    AIR2,
    ASH,
    BLACK,
    BRICK,
    CHAIN,
    DARK,
    GILT,
    GLOW,
    HUNG,
    JADE,
    NIGHT,
    PAPER,
    PLASTER,
    RED,
    SPRUCE,
    TILE,
    WHITE,
    Mat,
    beam,
    fence,
    gabled,
    hipped,
    mix,
    strongbox,
)
from scene import Frame, hsh

MINKA = (0, 1, 2, 4, 6, 8, 10, 12, 14)  # a farmhouse roof, steep near the ridge
TEMPLE = (0, 0, 1, 2, 4, 6, 8, 10, 12, 14)
STONES = (
    (("andesite", None), 3),
    (("stone", None), 2.6),
    (("cobblestone", None), 2),
    (("tuff", "andesite"), 1.2),
    (("mossy_cobblestone", None), 1.2),
)
TATAMI = (("bamboo_mosaic", "birch_planks"), ("bamboo_planks", "birch_planks"))


def quarter(f):
    """The same place, turned by a quarter: to lay a ridge along the front."""
    return Frame(f.s, f.x, f.y, f.z, f.t + 1)


def post_at(a, b, ra, rb):
    corner = abs(a) == ra and abs(b) == rb
    return corner or abs(b) == rb and (a + ra) % 4 == 0 or abs(a) == ra and (b + rb) % 4 == 0


def clear(f, ra, rb, top, low=1):
    f.fill(-ra, low, -rb, ra, top, rb, *AIR2)


def house(f, ra, rb, h=4, tile=TILE, wall=PLASTER, kind="dark_oak", along=True, skirt=2, rise=MINKA, back=False,
          rooms=(), floor=TATAMI, post=None):  # fmt: skip
    """A raised house with a veranda, paper windows and a curved roof. ``along``: ridge parallel to the front."""
    clear(f, ra + 2, rb + 2, h + 9)
    for a in range(-ra - 1, ra + 2):
        for b in range(-rb - 1, rb + 2):
            rim = abs(a) > ra or abs(b) > rb
            f.put(a, 0, b, *BRICK.full)
            f.put(
                a,
                1,
                b,
                *(
                    SPRUCE.slab()
                    if rim
                    else floor[(a + b) % 2]
                    if abs(a) < ra and abs(b) < rb
                    else SPRUCE.full
                ),
            )
    top = h + 2
    for a in range(-ra, ra + 1):
        for b in range(-rb, rb + 1):
            if abs(a) < ra and abs(b) < rb:
                continue
            stand = post_at(a, b, ra, rb)
            axis = "x" if abs(b) == rb else "z"
            bay = (a + ra) // 4 if abs(b) == rb else (b + rb) // 4
            for y in range(2, top + 1):
                if stand:
                    f.put(a, y, b, *(post or beam("y", kind)))
                elif y == top:
                    f.put(a, y, b, *beam(axis, kind))
                elif y in (3, 4) and bay % 2 == 0 and h > 2:
                    f.put(a, y, b, *PAPER)
                else:
                    f.put(a, y, b, *(SPRUCE.full if y == 2 else wall))
    doors = [-rb, rb] if back else [-rb]
    for b in doors:
        for a in (0,) if ra % 4 == 2 else (0, 1):
            if post_at(a, b, ra, rb):
                continue
            for y in (2, 3):
                f.put(a, y, b, *AIR2)
            if h > 2:
                f.put(a, 4, b, *beam("x", kind))
    g = quarter(f) if along else f
    if along:
        ridge = gabled(g, rb + 2, ra + 2, top, rise, tile, wall, skirt)
    else:
        ridge = gabled(g, ra + 2, rb + 2, top, rise, tile, wall, skirt)
    for a in range(-ra + 1, ra):  # a tie beam that carries the lantern
        f.put(a, top, 0, *beam("x", kind))
    f.put(0, top - 1, 0, *HUNG)
    for a, b, block in rooms:
        f.put(a, 2, b, *block)
    for a in (-2, 2):  # lanterns of the porch
        if abs(a) < ra:
            f.put(a, top, -rb - 1, *beam("z", kind))
            f.put(a, top - 1, -rb - 1, *HUNG)
    return ridge


def storehouse(f, ra=3, rb=4, h=6, tile=TILE):
    """A kura: thick white walls on a dark lattice foot, one small door."""
    clear(f, ra + 1, rb + 1, h + 8)
    for a in range(-ra, ra + 1):
        for b in range(-rb, rb + 1):
            f.put(a, 0, b, *BRICK.full)
            f.put(a, 1, b, *SPRUCE.full)
            if abs(a) == ra or abs(b) == rb:
                for y in range(1, h + 1):
                    dark = y < 4 and (a + b + y) % 2
                    f.put(
                        a,
                        y,
                        b,
                        *(
                            BRICK.full
                            if y == 1
                            else ("gray_terracotta", None)
                            if dark
                            else PLASTER
                            if y < 4
                            else WHITE
                        ),
                    )
    for y in (2, 3):
        f.put(0, y, -rb, *AIR2)
    f.put(0, 1, -rb - 1, *BRICK.stairs("south"))
    f.put(
        0,
        5,
        -rb,
        "spruce_trapdoor[facing=north,half=bottom,open=true]",
        "oak_trapdoor[facing=north,half=bottom,open=true]",
    )
    for a in range(-ra + 1, ra):
        f.put(a, h - 1, 0, *beam("x"))
    f.put(0, h - 2, 0, *HUNG)
    gabled(f, ra + 1, rb + 1, h, (0, 1, 2, 4, 6), tile, WHITE, 0)


def stall(f, cloth="red"):
    """A market stall with a striped awning."""
    for a in (-2, 2):
        for b in (-1, 1):
            for y in range(1, 4):
                f.put(a, y, b, *fence("spruce"))
    for a in range(-2, 3):
        if abs(a) < 2:
            f.put(a, 1, -1, *SPRUCE.slab(True))
        for b in range(-2, 2):
            f.put(a, 4 if abs(b) < 2 else 3, b, f"{cloth}_wool" if a % 2 else "white_wool")
    f.put(0, 3, 0, *HUNG)


# --------------------------------------------------------------------------------- the monuments
def shrine(f, ra=3, rb=3, h=4, tile=TILE, post=RED, chest_at=True, wall=PLASTER):
    """A small shrine on a stone platform, red posts, steps in front. Returns the place of its chest."""
    clear(f, ra + 4, rb + 4, h + 11)
    for a in range(-ra - 2, ra + 3):
        for b in range(-rb - 2, rb + 3):
            m = max(abs(a) - ra, abs(b) - rb)
            f.put(a, 0, b, *BRICK.full)
            f.put(a, 1, b, *(ASH.full if m == 2 else BRICK.full if m == 1 else SPRUCE.full))
            if m <= 0:
                f.put(a, 2, b, *SPRUCE.full)
            elif m == 1:
                f.put(a, 2, b, *SPRUCE.slab())
    for a in range(-1, 2):
        f.put(a, 1, -rb - 3, *BRICK.stairs("south"))
        f.put(a, 2, -rb - 2, *BRICK.stairs("south"))
    top = h + 3
    for a in range(-ra, ra + 1):
        for b in range(-rb, rb + 1):
            if abs(a) == ra or abs(b) == rb:
                corner = abs(a) == ra and abs(b) == rb
                front = b == -rb
                for y in range(3, top + 1):
                    if corner:
                        f.put(a, y, b, *post)
                    elif y == top:
                        f.put(a, y, b, *beam("x" if abs(b) == rb else "z"))
                    elif front:
                        f.put(a, y, b, *(AIR2 if abs(a) < 2 else fence("dark_oak") if y < 5 else PAPER))
                    else:
                        f.put(a, y, b, *(SPRUCE.full if y == 3 else wall))
    for a in (-ra - 1, ra + 1):  # the rail of the veranda
        for b in range(-rb - 1, rb + 2):
            f.put(a, 3, b, *fence("dark_oak"))
    hipped(f, ra + 3, rb + 3, top, TEMPLE, tile)
    peak = max(y for y in range(top, top + 14) if f.get(0, y, 0))
    f.put(0, peak, 0, *BLACK)
    f.put(0, peak + 1, 0, "polished_blackstone_wall", "nether_brick_fence")
    for a in range(-ra + 1, ra):
        f.put(a, top, 0, *beam("x"))
    f.put(0, top - 1, 0, *HUNG)
    f.put(0, 3, rb - 1, *BLACK)
    for a in (-1, 1):
        f.put(a, 3, rb - 1, *NIGHT.slab())
        f.put(a * (ra - 1), 3, rb - 1, *GLOW)
    return (0, 4, rb - 1) if chest_at else None


def hokora(f, spot):
    """A tiny shrine that shelters a chest."""
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            f.put(a, 1, b, *(ASH.slab() if b < 0 else ASH.full))
    for a in (-1, 1):
        for h in (2, 3):
            f.put(a, h, 1, *RED)
            f.put(a, h, 0, *fence("dark_oak"))
    f.put(0, 2, 1, *SPRUCE.full)
    f.put(0, 3, 1, *SPRUCE.full)
    for a in range(-2, 3):
        for b in range(-1, 3):
            core = abs(a) < 2 and b in (0, 1)
            f.put(a, 4, b, *(TILE.full if core else TILE.slab()))
            if core:
                f.put(a, 5, b, *(BLACK if a == 0 else TILE.slab()))
    f.put(0, 3, 0, *AIR2)
    strongbox(f, 0, 2, 0, spot)


def golden(f):
    """The golden pavilion: three floors that shine over a pond. Returns the place of its chest, upstairs."""
    gold, frame = ("yellow_concrete", "yellow_terracotta"), ("honeycomb_block", "yellow_terracotta")
    leaf = Mat("yellow_concrete", "yellow_terracotta", "bamboo", "birch")
    clear(f, 8, 8, 27)
    for a in range(-6, 7):
        for b in range(-6, 7):
            f.put(a, 0, b, *BRICK.full)
            f.put(a, 1, b, *(ASH.full if max(abs(a), abs(b)) == 6 else SPRUCE.full))
    floors = []
    h0 = 1
    for floor, (r, high) in enumerate(((4, 5), (4, 6), (2, 6))):
        floors.append(h0)
        if floor:  # the floor, its balcony
            for a in range(-r - 1, r + 2):
                for b in range(-r - 1, r + 2):
                    f.put(a, h0, b, *SPRUCE.full)
                    if max(abs(a), abs(b)) == r + 1:
                        f.put(a, h0 + 1, b, "bamboo_fence", "birch_fence")
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if max(abs(a), abs(b)) < r:
                    continue
                side = a if abs(b) == r else b
                post = abs(side) == r or r == 4 and abs(side) == 2
                for y in range(1, high):
                    if post:
                        block = frame if floor else beam("y")
                    elif y == high - 1:
                        block = leaf.full if floor else beam("x" if abs(b) == r else "z")
                    else:
                        block = PAPER if y in (2, 3) else gold if floor else PLASTER
                    f.put(a, h0 + y, b, *block)
        for a in (0,) if r == 2 else (0, 1, -1):  # doors
            for y in (1, 2) if r == 2 else (1, 2, 3):
                f.put(a, h0 + y, -r, *AIR2)
                if floor and (a == 0 and r == 2 or a == -1 and y < 3):
                    f.put(a, h0 + y, r, *AIR2)
        base = h0 + high - 1
        last = floor == 2
        hipped(f, r + 3, r + 3, base, (0, 0, 1, 2, 4, 6), JADE if last else TILE, inner=(0, 0) if last else (r, r),
               under=(leaf, leaf) if floor else (DARK, SPRUCE))  # fmt: skip
        f.put(0, base, 0, *beam("x"))
        h0 = base + 1
        if not last:
            f.fill(-r + 1, h0, -r + 1, r - 1, h0, r - 1, *SPRUCE.full)
    peak = max(y for y in range(h0, h0 + 8) if f.get(0, y, 0))
    for y in range(1, 4):
        f.put(0, peak + y, 0, *(GILT if y < 3 else ("lightning_rod[facing=up]", "yellow_terracotta")))
    _, h1, h2 = floors
    for y in range(2, h1 + 1):  # ladders: against the back wall, then on a post
        f.put(1, y, 3, "ladder[facing=north]")
    for y in range(h1 + 1, h2 + 1):
        f.put(-1, y, 2, *SPRUCE.full)
        f.put(-1, y, 1, "ladder[facing=north]")
    for y, r in ((2, 3), (h1 + 1, 3), (h2 + 1, 1)):
        f.put(-r, y, -r, *GLOW)
    return (1, h2 + 1, 1)


# --------------------------------------------------------------------------------------- pagoda
def pagoda(f, sizes=(8, 7, 6, 5, 4), pitch=7, tile=TILE, red=RED, wall=WHITE):
    """A five-storey pagoda, open inside: a ladder goes from floor to floor. Returns the place of its chest."""
    r0 = sizes[0]
    clear(f, r0 + 4, r0 + 4, 60)
    for a in range(-r0 - 4, r0 + 5):  # its platform
        for b in range(-r0 - 4, r0 + 5):
            m = max(abs(a), abs(b)) - r0
            f.put(a, 0, b, *BRICK.full)
            if m <= 3:
                f.put(a, 1, b, *(ASH.full if m == 3 else BRICK.full))
            if m <= 1:
                f.put(a, 2, b, *(SPRUCE.full))
    for a in range(-2, 3):
        for side in (-1, 1):
            f.put(a, 1, side * (r0 + 4), *BRICK.stairs("south" if side < 0 else "north"))
            f.put(a, 2, side * (r0 + 2), *SPRUCE.stairs("south" if side < 0 else "north"))
    y0 = 2
    for i, r in enumerate(sizes):
        w = r - 1  # the wall stands one block behind the posts
        posts = {-r, r, *(p for p in range(-r + 3, r - 2, 3))} if r > 4 else {-r, r, 0}
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                m = max(abs(a), abs(b))
                if i:
                    f.put(a, y0, b, *(SPRUCE.full if m <= r else AIR2))
                side = a if abs(b) == m else b
                if m == r:
                    for y in range(1, pitch - 1):
                        if side in posts:
                            f.put(a, y0 + y, b, *red)
                        elif y == 1 and abs(side) > 1:
                            f.put(a, y0 + y, b, *fence("dark_oak"))
                        elif y == pitch - 2:
                            f.put(a, y0 + y, b, *beam("x" if abs(b) == r else "z"))
                        else:
                            f.put(a, y0 + y, b, *AIR2)
                elif m == w:
                    for y in range(1, pitch - 1):
                        corner = abs(a) == w and abs(b) == w
                        door = abs(side) < 2 and y < 4 and (abs(b) == w)
                        window = y in (2, 3) and abs(side) in (3, 4) and not corner
                        f.put(
                            a,
                            y0 + y,
                            b,
                            *(
                                AIR2
                                if door
                                else beam("y")
                                if corner
                                else PAPER
                                if window
                                else beam("x" if abs(b) == w else "z")
                                if y in (1, pitch - 2)
                                else wall
                            ),
                        )
                else:
                    for y in range(1, pitch):
                        f.put(a, y0 + y, b, *AIR2)
        base = y0 + pitch - 2
        last = i == len(sizes) - 1
        rise = (0, 0, 1, 2, 4, 6, 8, 11) if last else (0, 0, 1, 2, 3)
        nxt = 0 if last else sizes[i + 1]
        hipped(f, r + 3, r + 3, base, rise, tile, inner=(nxt, nxt))
        if last:
            for a in range(-w + 1, w):
                f.put(a, base, 0, *beam("x"))
            f.put(0, base - 1, 0, *HUNG)
        else:  # from the next floor
            f.put(0, base, 0, *CHAIN)
            f.put(0, base - 1, 0, *HUNG)
        for a in (w - 1, -w + 1):
            for b in (w - 1, -w + 1):
                f.put(a, y0 + 1, b, *GLOW)
        y0 = base + 1
    # the ladder climbs behind, on a post, through each floor
    top_floor = 2 + (pitch - 1) * (len(sizes) - 1)
    for y in range(3, top_floor + 2):
        f.put(2, y, 2, *beam("y"))
        f.put(2, y, 1, "ladder[facing=north]")
    f.put(2, top_floor + 1, 2, *AIR2)
    f.put(2, top_floor + 1, 1, *AIR2)
    peak = max(y for y in range(y0, y0 + 12) if f.get(0, y, 0))
    f.put(0, peak, 0, *BLACK)
    for y in range(1, 9):  # the finial with its rings
        f.put(0, peak + y, 0, *(BLACK if y == 1 else ("lightning_rod[facing=up]", "nether_brick_fence")))
        if y in (3, 5, 7):
            f.put(0, peak + y, 0, *GILT)
    return (-1, top_floor + 1, -1)


# --------------------------------------------------------------------------------------- castle
def ashlar(x, y, z):
    """Great stones, each a few blocks wide."""
    return mix(hsh((x + z + y // 2 * 3) // 2, y // 2, 81) * 0.7 + hsh(x + y * 3, z - y, 82) * 0.3, *STONES)


def castle(f, ruin=True):
    """A keep on its stone mound, three storeys, one corner fallen. Returns the place of its chest."""
    clear(f, 15, 15, 44)
    slope = (6, 5, 4, 3, 2, 2, 1, 1, 0)  # how far the base goes out
    for y, o in enumerate(slope):
        r = 9 + o
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                corner = abs(a) >= r - 1 - y % 2 and abs(b) >= r - 1 - y % 2
                f.put(a, y - 2, b, *(ASH.full if corner and max(abs(a), abs(b)) == r else ashlar(a, y, b)))
    deck = len(slope) - 3
    for i in range(deck + 1):  # the stairs in front
        for a in range(-2, 3):
            b = -9 - (deck - i) - 1
            for y in range(-1, i):
                f.put(a, y, b, *ashlar(a, y, b))
            f.put(a, i, b, *BRICK.stairs("south"))
            for y in range(i + 1, i + 5):
                f.put(a, y, b, *AIR2)
    y0 = deck
    for n, (r, h) in enumerate(((8, 6), (6, 5), (4, 5))):
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                m = max(abs(a), abs(b))
                f.put(a, y0, b, *SPRUCE.full)
                if m != r:
                    for y in range(1, h):
                        f.put(a, y0 + y, b, *AIR2)
                    continue
                side = a if abs(b) == r else b
                for y in range(1, h + 1):
                    stand = abs(side) in (r, r - 4)
                    slit = y == 3 and side % 3 == 0 and not stand
                    f.put(
                        a,
                        y0 + y,
                        b,
                        *(
                            beam("y")
                            if stand
                            else beam("x" if abs(b) == r else "z")
                            if y == h
                            else SPRUCE.full
                            if y < 3
                            else fence("dark_oak")
                            if slit
                            else WHITE
                        ),
                    )
        for a in range(-1, 2):
            for y in (1, 2, 3):
                if n == 0:
                    f.put(a, y0 + y, -r, *AIR2)
        base = y0 + h
        last = n == 2
        nxt = (6, 4, 0)[n]
        if last:
            gabled(f, r + 2, r + 2, base, (0, 1, 2, 4, 6, 8), TILE, WHITE, 2, end=("yellow_terracotta", None))
        else:
            hipped(f, r + 2, r + 2, base, (0, 0, 1, 2, 3), TILE, inner=(nxt, nxt), lamps=n == 0)
        if last:
            for a in range(-r + 1, r):
                f.put(a, base - 1, 0, *beam("x"))
            f.put(0, base - 2, 0, *HUNG)
        else:  # from the next floor
            f.put(0, base - 1, 0, *CHAIN)
            f.put(0, base - 2, 0, *HUNG)
        corners = ((r - 1, r - 1), (-r + 1, r - 1), (-r + 1, -r + 1))
        for a, b in (*corners, *(((r - 1, 0), (1 - r, 0), (0, r - 1)) if n == 0 else ())):
            f.put(a, y0 + 1, b, *GLOW)
        y0 = base
    top = deck + 6 + 5
    for y in range(deck + 1, top + 1):
        f.put(2, y, 2, *beam("y"))
        f.put(2, y, 1, "ladder[facing=north]")
    f.put(2, top + 1, 1, *AIR2)
    if ruin:
        for a in range(-13, 14):
            for b in range(-13, 14):
                for y in range(deck + 1, deck + 32):
                    d = math.dist((a, y, b), (11, deck + 15, -8))
                    if (
                        d < 9.5 + 2.5 * hsh(a // 2, y // 2, b // 2, 83)
                        and (a, b) != (2, 1)
                        and (a, b) != (2, 2)
                    ):
                        f.put(a, y, b, *AIR2)
        for i in range(60):  # what fell from it
            a, b = 9 + round(8 * hsh(i, 84)), -12 + round(10 * hsh(i, 85))
            for y in range(deck + 8, -4, -1):
                if f.get(a, y, b):
                    f.put(
                        a,
                        y + 1,
                        b,
                        *mix(
                            hsh(i, 86),
                            (("stone_bricks", None), 2),
                            (TILE.full, 2),
                            (("cobblestone", None), 2),
                            (WHITE, 1),
                            (SPRUCE.full, 1),
                        ),
                    )
                    break
    return (-1, top + 1, 2)


# ----------------------------------------------------------------------------------------- ship
def ship(f):
    """A trading junk, its two sails up. Height 0: the water. Returns the place of its chest."""
    long = 15
    for b in range(-long, long + 1):
        u = abs(b) / long
        w = 4.4 * (1 - u**2.6) + (b > 9) * 1.0
        keel = -2 + round(3.6 * max(0, u - 0.4) ** 1.5 * 2.4)
        rail = 2 + round(5 * max(0, u - 0.5) ** 1.4 * (2.4 if b > 0 else 1.5))
        for y in range(keel, rail + 1):
            v = min(1, 0.45 + 0.55 * (y - keel) / max(1, rail - keel - 1))
            n = round(w * v)
            for a in range(-n, n + 1):
                skin = abs(a) == n or y == keel
                f.put(
                    a,
                    y,
                    b,
                    *(
                        (RED if y == rail else DARK.full if y % 2 else SPRUCE.full)
                        if skin
                        else SPRUCE.full
                        if y == min(rail - 1, 1)
                        else AIR2
                    ),
                )
    for b, high in ((-4, 19), (6, 15)):
        for y in range(2, high + 1):
            f.put(0, y, b, *beam("y"))
        for y in range(5, high - 1):
            half = 5 if b < 0 else 4
            for a in range(-half, half + 1):
                swell = round(
                    1.8 * math.cos(a / half * 1.3) * math.sin((y - 4) / (high - 5) * math.pi) ** 0.7
                )
                lath = (y - 5) % 4 == 0
                f.put(
                    a,
                    y,
                    b - 1 - swell,
                    *(
                        (("spruce_planks", None))
                        if lath
                        else ("red_wool", None)
                        if math.hypot(a, y - (high + 4) / 2) < 2.4
                        else ("white_wool", None)
                    ),
                )
                if lath and a == 0:  # the yard that ties the sail to its mast
                    for c in range(1, swell + 1):
                        f.put(0, y, b - c, *beam("z"))
    for a in range(-3, 4):  # the cabin at the stern
        for b in range(9, 13):
            for y in range(3, 7):
                if (abs(a) == 3 or b in (9, 12)) and f.get(a, 2, b):
                    f.put(
                        a,
                        y,
                        b,
                        *(
                            RED
                            if abs(a) == 3 and b in (9, 12)
                            else PAPER
                            if y == 4
                            else PLASTER
                            if y < 6
                            else beam("x")
                        ),
                    )
    for y in (3, 4):
        f.put(0, y, 9, *AIR2)
    for a in range(-4, 5):
        for b in range(8, 14):
            f.put(a, 7, b, *TILE.slab())
            if abs(a) < 3 and 8 < b < 13:
                f.put(a, 7, b, *TILE.full)
                if abs(a) < 2:
                    f.put(a, 8, b, *TILE.slab())
    f.put(0, 6, 11, *HUNG)
    for a, b in ((3, -8), (-3, -8), (3, 2), (-3, 2)):
        for y in range(8, 0, -1):
            if f.get(a, y, b):
                f.put(a, y + 1, b, *GLOW)
                break
    return (0, 2, 11)
