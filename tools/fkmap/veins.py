"""Ores hidden in the rock, as in any world, for those who dig. None of them touches a cave: the visible ones are
counted by ``Hollows.ores``. Every garden gets exactly as many of each."""

import numpy as np

from grid import PETAL, N, R

# ore: (blocks for 256 columns, blocks in a vein, lowest and highest y)
HIDDEN = {
    "coal_ore": (125, 14, 5, 62),
    "iron_ore": (80, 8, 4, 60),
    "gold_ore": (12, 7, 4, 32),
    "redstone_ore": (25, 7, 3, 18),
    "lapis_ore": (5, 6, 4, 32),
    "diamond_ore": (4.5, 6, 3, 17),
    "emerald_ore": (1.2, 2, 5, 40),
}
SIZE = 128  # the pattern repeats: it packs well


def pattern(ore, seed):
    """Blobs of an ore in a box that repeats sideways."""
    amount, size, low, high = HIDDEN[ore]
    rng = np.random.default_rng(seed)
    box = np.zeros((high + 6, SIZE, SIZE), bool)
    want = amount * SIZE * SIZE / 256
    ball = 0
    r = (size * 0.75 / np.pi) ** (1 / 3)
    while ball < want:
        y, z, x = rng.integers(low, high), *rng.integers(0, SIZE, 2)
        a = rng.random() * np.pi
        for t in np.linspace(-1, 1, 5):  # a short bent sausage, like the game
            cz, cx, cy = z + np.sin(a) * t * r * 1.3, x + np.cos(a) * t * r * 1.3, y + t * rng.random()
            m = int(np.ceil(r))
            for dy in range(-m, m + 1):
                for dz in range(-m, m + 1):
                    for dx in range(-m, m + 1):
                        if dx * dx + dy * dy + dz * dz <= r * r * 0.72 + 0.1:
                            q = int(cy) + dy, int(cz + dz) % SIZE, int(cx + dx) % SIZE
                            if low <= q[0] <= high and not box[q]:
                                box[q] = True
                                ball += 1
    return box


class Veins:
    def __init__(self, ground):
        s = ground.s
        a, p = s.a, s.p
        names = np.array([n.split("[")[0] for n, _ in p.pairs])
        rock = np.isin(names, ("stone", "andesite", "diorite", "granite"))
        empty = ~np.isin(
            names, ("stone", "andesite", "diorite", "granite", "dirt", "bedrock", "sandstone", "sand")
        )
        empty |= np.char.endswith(names, "_ore")
        zone = np.where(R < 100, 5, PETAL)
        tile = np.arange(N) % SIZE
        near = [self.around(empty[a[y]]) for y in range(3)]
        picks = {ore: [] for ore in HIDDEN}
        boxes = {ore: pattern(ore, 800 + i) for i, ore in enumerate(HIDDEN)}
        for y in range(2, 66):
            near.append(self.around(empty[a[y + 1]]))
            shut = near[-1] | near[-2] | near[-3]
            free = rock[a[y]] & ~shut
            for ore, box in boxes.items():
                if y < box.shape[0]:
                    zz, xx = np.nonzero(free & box[y][np.ix_(tile, tile)])
                    if len(zz):
                        picks[ore].append(np.stack([np.full(len(zz), y), zz, xx, zone[zz, xx]]))
                        free[zz, xx] = False
        self.count = {}
        rng = np.random.default_rng(899)
        for ore, parts in picks.items():
            y, z, x, g = np.concatenate(parts, 1)
            least = min(int((g == k).sum()) for k in range(5))
            for k in range(6):
                here = np.nonzero(g == k)[0]
                if k < 5:  # the same number for each garden
                    here = np.sort(rng.choice(here, least, replace=False))
                a[y[here], z[here], x[here]] = p(ore)
                self.count[ore, k] = len(here)

    @staticmethod
    def around(m):
        out = m.copy()
        for axis in (0, 1):
            for d in (1, -1):
                out |= np.roll(m, d, axis)
        return out
