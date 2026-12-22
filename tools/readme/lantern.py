"""The paper lantern of MineControl's logo, in pixels, and the blocky letters written on it."""

import numpy as np

from art import Art

# The "M" is the one of the logo (frontend/src/assets/favicon.svg).
LETTERS = {
    "M": "X....X/XX..XX/XXXXXX/X.XX.X/X....X/X....X",
    "I": "XXXX/.XX./.XX./.XX./.XX./XXXX",
    "N": "X....X/XX...X/XXX..X/X.XX.X/X..XXX/X...XX",
    "E": "XXXXX/X..../XXXX./X..../X..../XXXXX",
    "C": ".XXXX/X..../X..../X..../X..../.XXXX",
    "O": ".XXXX./X....X/X....X/X....X/X....X/.XXXX.",
    "T": "XXXXXX/..XX../..XX../..XX../..XX../..XX..",
    "R": "XXXXX./X....X/XXXXX./X..X../X...X./X....X",
    "L": "X..../X..../X..../X..../X..../XXXXX",
}


def letter(sign: str, cell: int, cx: float, cy: float) -> str:
    """The path of a letter made of square cells, centered on (cx, cy)."""
    rows = LETTERS[sign].split("/")
    x0, y0 = cx - len(rows[0]) * cell / 2, cy - len(rows) * cell / 2
    out = []
    for j, row in enumerate(rows):
        i = 0
        while i < len(row):
            run = len(row[i:]) - len(row[i:].lstrip("X"))
            if run:
                out.append(f"M{x0 + i * cell:g} {y0 + j * cell:g}h{run * cell}v{cell}h{-run * cell}z")
            i += run or 1
    return "".join(out)


def lantern(lit: bool, half: int, tall: int, rim: int, cap: int, tassel: bool = False) -> Art:
    """``half``: half width of the paper, ``tall``: its height, ``rim`` and ``cap``: the wood."""
    top = 3 + cap
    bottom = top + tall - 1
    art = Art(half * 2 + 1, bottom + cap + (7 if tassel else 0))
    mid = half
    t = (art.y - (top + bottom) / 2) / ((bottom - top) / 2)
    edge = np.round(half * (1 - (1 - rim / half) * np.abs(np.clip(t, -1, 1)) ** 2.7))
    dx = (art.x - mid) / np.maximum(edge, 1)
    body = (np.abs(art.x - mid) <= edge) & (art.y >= top) & (art.y <= bottom)
    level = 1 - np.sqrt(np.clip(dx**2 * 0.92 + t**2 * 0.55, 0, 2))
    if lit:
        paper = ["d8527f", "f07fa4", "ff9cbc", "ffb7c3", "ffd3cb", "ffe7cf", "fff4d6", "fffbea"]
        art.ramp(level * 1.12 + 0.05, paper, body, between=2)
        ring, shade = "d8527f", 0.42
        wood, thread = ("8d6399", "7a5386", "5f3d6c"), ("ffc76f", "e58f55")
    else:
        art.ramp(level * 1.1 + 0.05, ["3a234c", "452b58", "523466", "5f3f74", "6b4a80"], body)
        ring, shade = "2a183b", 0.50
        wood, thread = ("5d4169", "4c3060", "38224a"), ("7a5386", "5f3d6c")
    bend = np.round(half / 8 * (1 - dx**2))
    for row in range(top - 1, bottom + 3, 5):  # the bamboo rings
        art.tint(body & (art.y == row + bend), ring, shade)
    for y0, y1 in ((top - cap, top - 1), (bottom, bottom + cap - 1)):
        art.rect(mid - rim, y0, mid + rim, y1, wood[1])
        art.rect(mid - rim, y1, mid + rim, y1, wood[2])
    art.rect(mid - rim, top - cap, mid + rim, top - cap, wood[0])
    handle = max(2, rim // 3)
    art.rect(mid - handle, 0, mid + handle, 0, wood[1])
    for side in (-handle - 1, handle + 1):
        art.rect(mid + side, 1, mid + side, 2, wood[1])
    if tassel:
        y = bottom + cap
        art.rect(mid, y, mid, y + 1, thread[1])
        art.rect(mid - 1, y + 2, mid + 1, y + 5, thread[1])
        art.rect(mid - 1, y + 2, mid + 1, y + 2, thread[0])
        art.rect(mid, y + 3, mid, y + 6, thread[0])
    return art


def halo() -> str:
    """The light around a lit lantern, for a circle filled with ``url(#halo)``."""
    return (
        '<radialGradient id="halo"><stop offset="0" stop-color="#ffd08a" stop-opacity=".62"/>'
        '<stop offset=".45" stop-color="#ff8fa0" stop-opacity=".22"/>'
        '<stop offset="1" stop-color="#ff8fa0" stop-opacity="0"/></radialGradient>'
    )
