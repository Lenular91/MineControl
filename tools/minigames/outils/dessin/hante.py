"""Bones, dead trees and a red moon, for the places where one should be afraid."""

from outils.dessin.pavillon import WATER
from outils.dessin.bruit import hsh
import math
from outils.dessin.bruit import noise
from outils.dessin.bruit import pick
import random


def repaint(B, colours):
    """Every block whose name is in ``colours`` becomes another one in the same state, or goes away."""
    for k, b in list(B.items()):
        name, bracket, state = b.partition("[")
        if name in colours:
            if colours[name] is None:
                del B[k]
            else:
                B[k] = colours[name] + bracket + state


def bone(x, y, z):
    return pick(
        noise(x + y + 100, z - y + 100, 4, 61) * 0.5 + hsh(x + y * 5, z - y, 62) * 0.5,
        ("calcite", 0.25),
        ("bone_block", 0.6),
        ("diorite", 0.15),
    )


def limb(B, points, r0, r1, inside=None):
    """A bone along ``points``, thick at its ends."""
    n = sum(max(1, round(math.dist(a, b) * 2)) for a, b in zip(points, points[1:], strict=False))
    k = 0
    for a, b in zip(points, points[1:], strict=False):
        steps = max(1, round(math.dist(a, b) * 2))
        for i in range(steps + 1):
            t = i / steps
            p = [a[j] + (b[j] - a[j]) * t for j in range(3)]
            r = r0 + (r1 - r0) * (k + i) / n
            q = math.ceil(r)
            for u in range(-q, q + 1):
                for v in range(-q, q + 1):
                    for w in range(-q, q + 1):
                        if u * u + v * v + w * w <= r * r + 0.3:
                            c = (round(p[0]) + u, round(p[1]) + v, round(p[2]) + w)
                            if inside is None or inside(*c):
                                B[c] = bone(*c)
        k += steps


def hand(B, x, z, s):
    """A hand as tall as a house, reaching out of the water, a lantern hanging from a finger."""
    limb(B, [(x, WATER - 1, z), (x + s, WATER + 6, z - 1)], 1.8, 1.6)
    palm = (x + s, WATER + 8, z - 1)
    for a in range(-3, 4):
        for k in range(0, 5):
            for c in (0, 1):
                p = (palm[0] + a, palm[1] + k, palm[2] - c)
                if abs(a) < 3 or k > 1:
                    B[p] = bone(*p)
    for i, a in enumerate((-3, -1, 1, 3)):
        long = (7, 9, 10, 8)[i]
        base = (palm[0] + a, palm[1] + 4, palm[2])
        limb(B, [base, (base[0] + a * 0.4, base[1] + long * 0.6, base[2] - 1), (base[0] + a * 0.5, base[1] + long, base[2] - 5)], 0.8, 0.5)  # fmt: skip
    limb(B, [(palm[0] - s * 3, palm[1], palm[2]), (palm[0] - s * 6, palm[1] + 4, palm[2] - 3)], 0.9, 0.6)
    tip = (palm[0], palm[1] + 14, palm[2] - 5)
    limb(B, [(palm[0], palm[1] + 14, palm[2] - 5), (palm[0] + 1, palm[1] + 13, palm[2] - 4)], 0.5, 0.5)
    for k in (1, 2):
        B[tip[0], tip[1] - k, tip[2]] = "iron_chain"
    B[tip[0], tip[1] - 3, tip[2]] = "soul_lantern[hanging=true]"


def dead(B, x, y, z, h, s=0):
    """A tree that died long ago."""
    rnd = random.Random(x * 91 + z * 17 + s)
    wood = "pale_oak_wood"
    px, pz = float(x), float(z)
    lean = rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25)
    for k in range(1, h + 1):
        B[round(px), y + k, round(pz)] = wood
        if k < 3:
            B[round(px) + 1, y + k, round(pz)] = wood
        px, pz = px + lean[0], pz + lean[1]
        if k > h * 0.4 and rnd.random() < 0.6:
            t, long = rnd.uniform(0, math.tau), rnd.randint(2, 4)
            for i in range(1, long + 1):
                c = (round(px + math.cos(t) * i), y + k + i // 2, round(pz + math.sin(t) * i))
                B.setdefault(c, wood)
            if rnd.random() < 0.6:
                B.setdefault((c[0], c[1] - 1, c[2]), rnd.choice(("pale_hanging_moss[tip=true]", "cobweb")))


def moon(B, y):
    """A red moon behind the skull, lit from the front."""
    cz, r = -60, 17
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            d = math.hypot(a, b)
            if d <= r + 0.3:
                spot = noise(a + 60, b + 60, 5, 79)
                B[a, y + b, cz] = (
                    "red_concrete" if spot < 0.55 else "red_terracotta" if spot < 0.7 else "nether_wart_block"
                )
                if (a + b) % 4 == 0 and a % 4 == 0:
                    B[a, y + b, cz + 1] = "light[level=15]"


BLACK = {
    "lantern": "soul_lantern",
    "cherry_planks": "dark_oak_planks",
    "bamboo_mosaic": "crimson_planks",
    "pink_stained_glass": "red_stained_glass",
    "moss_block": "pale_moss_block",
    "grass_block": "podzol",
    "dirt": "coarse_dirt",
    "ochre_froglight": "shroomlight",
}

OLD = {
    "calcite": "stripped_pale_oak_wood",
    "stripped_mangrove_log": "dark_oak_log",
    "bamboo_mosaic": "spruce_planks",
    "stripped_bamboo_block": "stripped_spruce_wood",
    "white_stained_glass": "gray_stained_glass",
    "red_wall_banner": None,
}
