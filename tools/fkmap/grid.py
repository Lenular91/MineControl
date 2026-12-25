"""The drawing grid, smooth noise that looks the same in the five gardens, and distances.

The island is a cherry blossom: five petals, 72 degrees apart. Three frames are used:

- world: x to the east, z to the south, the great cherry tree at (0, 0);
- petal k: u goes from the centre to the tip of the petal, v to its right when looking outwards;
- bay k: the same between petal k and petal k + 1.
"""

import itertools
import math
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

N = 1024  # blocks on a side
HALF = N // 2
H = 192  # drawn height
SEA = 62  # highest block of water in the sea
TURN = 2 * math.pi / 5

AXIS = np.arange(-HALF, HALF, dtype=np.float32)
X, Z = np.meshgrid(AXIS, AXIS)  # arrays are [z][x]
R = np.hypot(X, Z)
PHI = np.arctan2(X, -Z)  # clockwise from the north


def frame(offset):
    """Which petal (offset 0) or bay (offset 0.5) each column belongs to, and its u, v there."""
    turn = PHI / TURN - offset
    k = np.round(turn)
    theta = (turn - k) * TURN
    return (k.astype(int) % 5), R * np.cos(theta), R * np.sin(theta)


PETAL, U, V = frame(0.0)
BAY, BU, BV = frame(0.5)


def world(k, u, v):
    """From the frame of petal k to the world. Use k + 0.5 for a bay."""
    a = k * TURN
    return u * math.sin(a) + v * math.cos(a), -u * math.cos(a) + v * math.sin(a)


def cell(k, u, v):
    x, z = world(k, u, v)
    return round(x), round(z)


def smooth(t, low=0.0, high=1.0):
    t = np.clip((t - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def bump(t, centre, width):
    return np.exp(-(((t - centre) / width) ** 2))


def field(size, seed, n=N):
    """Periodic noise, mean 0 and variance 1; ``size`` is about the width of a feature."""
    rng = np.random.default_rng(seed)
    f = np.fft.rfft2(rng.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.rfftfreq(n)[None, :]
    f *= np.exp(-((fx * fx + fy * fy) * (size * 2.2) ** 2))
    out = np.fft.irfft2(f, (n, n)).astype(np.float32)
    return (out - out.mean()) / out.std()


def volume(size, seed, n=128):
    """The same in three dimensions."""
    rng = np.random.default_rng(seed)
    f = np.fft.rfftn(rng.standard_normal((n, n, n)))
    a = np.fft.fftfreq(n)
    b = np.fft.rfftfreq(n)
    d = a[:, None, None] ** 2 + a[None, :, None] ** 2 + b[None, None, :] ** 2
    out = np.fft.irfftn(f * np.exp(-d * (size * 2.2) ** 2), (n, n, n)).astype(np.float32)
    return (out - out.mean()) / out.std()


def sample(f, x, z):
    """Bilinear reading of a periodic field."""
    n = f.shape[0]
    x0, z0 = np.floor(x), np.floor(z)
    a, b = x - x0, z - z0
    i, j = x0.astype(int) % n, z0.astype(int) % n
    i1, j1 = (i + 1) % n, (j + 1) % n
    return (f[j, i] * (1 - a) + f[j, i1] * a) * (1 - b) + (f[j1, i] * (1 - a) + f[j1, i1] * a) * b


_TURNS = [(math.cos(k * TURN), math.sin(k * TURN)) for k in range(5)]
_POOL = ThreadPoolExecutor(5)
CACHE = os.environ.get("FKMAP_CACHE")  # a folder that spares computing the same noise again


def fair(size, seed):
    """Noise unchanged by a fifth of a turn: every garden gets the same relief."""
    kept = Path(CACHE, f"fair-{size}-{seed}.npy") if CACHE else None
    if kept and kept.is_file():
        return np.load(kept)
    f = field(size, seed)
    parts = _POOL.map(lambda t: sample(f, t[0] * X - t[1] * Z + 311, t[1] * X + t[0] * Z + 97), _TURNS)
    total = (sum(parts) / math.sqrt(5)).astype(np.float32)
    if kept:
        np.save(kept, total)
    return total


def rank_of(f):
    """Turn smooth noise into values spread evenly between 0 and 1."""
    order = np.sort(f.ravel()[:: max(1, f.size // 200000)])
    return np.clip(np.searchsorted(order, f) / len(order), 0, 0.9999).astype(np.float32)


def curve(points, n=7):
    """A smooth line through (a, b, height) points."""
    p = [np.array(q, float) for q in points]
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = p[i - 1 : i + 3]
            out.append(
                0.5
                * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3)
            )
    return [*out, p[-2]]


def along(line, a, b, reach=None):
    """Distance to a line, and its height at the nearest point. Beyond ``reach`` the distance is only "far"."""
    if reach is not None:
        p = np.array([q[:2] for q in line], np.float32)
        (a0, b0), (a1, b1) = p.min(0) - reach, p.max(0) + reach
        here = (a > a0) & (a < a1) & (b > b0) & (b < b1)
        best, level = np.full(a.shape, 1e9, np.float32), np.zeros(a.shape, np.float32)
        best[here], level[here] = along(line, a[here], b[here])
        return best, level
    best = np.full(a.shape, 1e9, np.float32)
    level = np.zeros(a.shape, np.float32)
    for p, q in itertools.pairwise(line):
        da, db = q[0] - p[0], q[1] - p[1]
        n = da * da + db * db or 1e-9
        t = np.clip(((a - p[0]) * da + (b - p[1]) * db) / n, 0, 1)
        d = np.hypot(a - p[0] - t * da, b - p[1] - t * db)
        near = d < best
        best = np.where(near, d, best)
        level = np.where(near, p[2] + (q[2] - p[2]) * t, level)
    return best, level


def speck(seed, shape=(N, N)):
    """Independent values between 0 and 1."""
    return np.random.default_rng(seed).random(shape, dtype=np.float32)


def shifted(a, dz, dx, fill):
    out = np.full_like(a, fill)
    h, w = a.shape
    out[max(0, dz) : h + min(0, dz), max(0, dx) : w + min(0, dx)] = a[
        max(0, -dz) : h + min(0, -dz), max(0, -dx) : w + min(0, -dx)
    ]
    return out


def distance(mask):
    """Distance from every column to the nearest one of the mask (jump flooding)."""
    h, w = mask.shape
    zz, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    far = 1 << 14
    sx, sz = np.where(mask, xx, -far), np.where(mask, zz, -far)
    best = np.where(mask, 0, 2**30).astype(np.int64)
    step = max(h, w) // 2
    steps = []
    while step:
        steps.append(step)
        step //= 2
    for step in [*steps, 2, 1]:
        for dz in (-step, 0, step):
            for dx in (-step, 0, step):
                if dz == 0 == dx:
                    continue
                nx, nz = shifted(sx, dz, dx, -far), shifted(sz, dz, dx, -far)
                d = (nx - xx).astype(np.int64) ** 2 + (nz - zz).astype(np.int64) ** 2
                closer = d < best
                best = np.where(closer, d, best)
                sx, sz = np.where(closer, nx, sx), np.where(closer, nz, sz)
    return np.sqrt(best).astype(np.float32)


def blur(a, radius):
    """Gaussian-like smoothing of a map (three box passes)."""
    a = a.astype(np.float32)
    for axis in (0, 1):
        for _ in range(3):
            pad = [(radius + 1, radius), (0, 0)] if axis == 0 else [(0, 0), (radius + 1, radius)]
            c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
            n = a.shape[axis]
            hi = np.take(c, np.arange(2 * radius + 1, 2 * radius + 1 + n), axis=axis)
            lo = np.take(c, np.arange(0, n), axis=axis)
            a = ((hi - lo) / (2 * radius + 1)).astype(np.float32)
    return a


def gentle(height, steps=1.0, passes=60, within=None):
    """Lower what stands out until no neighbour differs by more than ``steps``. Nothing crosses the rock around ``within``."""
    h = height.copy()
    for _ in range(passes):
        low = h
        for dz, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            low = np.minimum(low, shifted(h, dz, dx, 1e9) + steps)
        if within is not None:
            low = np.where(within, low, h)
        if np.array_equal(low, h):
            break
        h = low
    return h
