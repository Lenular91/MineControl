"""A small canvas for pixel art, and what the README pictures share: blossom, wood, light."""

import base64
import io

import numpy as np
from PIL import Image

type Mask = np.ndarray
type Point = tuple[float, float]

INK = "35102f"  # writing on a lantern
NIGHT = "1b0e24"
PAPER = "fff1cf"
RIM = "7f5789"


def rgb(value: str) -> tuple[int, int, int]:
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def mix(a: str, b: str, share: float) -> str:
    return "".join(f"{round(x + (y - x) * share):02x}" for x, y in zip(rgb(a), rgb(b), strict=True))


class Art:
    """Flat colors on a grid, transparent where nothing is painted."""

    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        self.px = np.zeros((height, width, 4), np.uint8)
        self.y, self.x = np.mgrid[0:height, 0:width]

    def paint(self, mask: Mask, color: str) -> None:
        self.px[mask] = (*rgb(color), 255)

    def rect(self, x0: float, y0: float, x1: float, y1: float, color: str) -> None:
        """Both ends included."""
        x0, y0, x1, y1 = round(x0), round(y0), round(x1), round(y1)
        if x1 >= 0 and y1 >= 0:
            self.px[max(y0, 0) : y1 + 1, max(x0, 0) : x1 + 1] = (*rgb(color), 255)

    def dot(self, x: float, y: float, color: str) -> None:
        self.rect(x, y, x, y, color)

    def ramp(self, level: np.ndarray, colors: list[str], mask: Mask | None = None, between: int = 1) -> None:
        """Turns a 0..1 level into flat steps of the given colors."""
        keys = np.array([rgb(c) for c in colors], float)
        count = (len(colors) - 1) * between + 1
        at = np.linspace(0, len(colors) - 1, count)
        low = np.minimum(at.astype(int), len(colors) - 2)
        table = np.round(keys[low] + (keys[low + 1] - keys[low]) * (at - low)[:, None]).astype(np.uint8)
        index = np.clip(np.floor(np.clip(level, 0, 0.9999) * count), 0, count - 1).astype(int)
        mask = np.ones((self.h, self.w), bool) if mask is None else mask
        self.px[mask, :3] = table[index][mask]
        self.px[mask, 3] = 255

    def tint(self, mask: Mask, color: str, share: float | np.ndarray) -> None:
        """Mixes a color into what is already painted."""
        share = np.broadcast_to(np.asarray(share, float), mask.shape)[mask][:, None]
        mixed = self.px[mask, :3] * (1 - share) + np.array(rgb(color), float) * share
        self.px[mask, :3] = np.round(mixed).astype(np.uint8)

    def light(self, x: float, y: float, rings: list[tuple[float, float]], color: str) -> None:
        """A stepped halo over what is already painted: (radius, share) pairs."""
        far = np.hypot(self.x - x, self.y - y)
        for radius, share in rings:
            self.tint((far < radius) & (self.px[..., 3] > 0), color, share)

    def noise(self, cell: float, seed: int) -> np.ndarray:
        """Smooth noise, 0..1."""
        grid = np.random.default_rng(seed).random((int(self.h // cell) + 3, int(self.w // cell) + 3))
        y, x = self.y / cell, self.x / cell
        y0, x0 = y.astype(int), x.astype(int)
        fy, fx = y - y0, x - x0
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        top = grid[y0, x0] * (1 - fx) + grid[y0, x0 + 1] * fx
        low = grid[y0 + 1, x0] * (1 - fx) + grid[y0 + 1, x0 + 1] * fx
        return top * (1 - fy) + low * fy

    def flipped(self) -> "Art":
        other = Art(self.w, self.h)
        other.px = self.px[:, ::-1].copy()
        return other

    def uri(self) -> str:
        """The picture as a data address: a palette PNG when 256 colors are enough."""
        image = Image.fromarray(self.px, "RGBA")
        colors = image.getcolors(256)
        if colors is not None:
            method = Image.Quantize.FASTOCTREE
            image = image.quantize(max(2, len(colors)), method, dither=Image.Dither.NONE)
        out = io.BytesIO()
        image.save(out, "PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


BLOSSOM = ["8c3666", "bd4f82", "e274a1", "f897ba", "ffb9d1", "ffd9e6"]


def canopy(
    art: Art,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    seed: int,
    count: int,
    colors: list[str] = BLOSSOM,
    toward: Point = (0.0, -1.0),
    size: Point = (4.2, 7.6),
) -> Mask:
    """Blossom: many small clusters. ``toward`` points to the light."""
    r = np.random.default_rng(seed)
    light = np.full((art.h, art.w), -9.0)
    mask = np.zeros((art.h, art.w), bool)
    for _ in range(count):
        angle, far = r.uniform(0, 2 * np.pi), np.sqrt(r.uniform(0, 1))
        x, y = cx + rx * far * np.cos(angle), cy + ry * far * np.sin(angle)
        radius = r.uniform(*size)
        dx, dy = (art.x - x) / radius, (art.y - y) / (radius * 0.84)
        inside = dx * dx + dy * dy <= 1
        value = 0.52 + 0.42 * (toward[0] * dx + toward[1] * dy)
        value += 0.20 * (toward[0] * (x - cx) / rx + toward[1] * (y - cy) / ry)
        light = np.where(inside, value, light)
        mask |= inside
    coarse = np.random.default_rng(seed + 1).random((art.h // 2 + 1, art.w // 2 + 1))
    coarse = coarse.repeat(2, 0).repeat(2, 1)[: art.h, : art.w]
    fine = np.random.default_rng(seed + 2).random((art.h, art.w))
    art.ramp(np.clip(light + (coarse - 0.5) * 0.34 + (fine - 0.5) * 0.15, 0, 1), colors, mask)
    art.paint(mask & ~np.roll(mask, -1, 0), colors[0])
    return mask


def branch(
    art: Art, points: list[Point], start: float, end: float, side: int = 1, young: bool = True
) -> None:
    """A trunk or a branch along a curve through the points, thinner and thinner, lit on one side."""
    color, lit = ("3a1d33", "7a4a5c") if young else ("1c0d24", "5b3047")
    path = np.array(points, float)
    steps = np.linspace(0, len(points) - 1, 60 * len(points))
    low = np.minimum(steps.astype(int), len(points) - 2)
    t = (steps - low)[:, None]
    p0, p1 = path[np.maximum(low - 1, 0)], path[low]
    p2, p3 = path[low + 1], path[np.minimum(low + 2, len(points) - 1)]
    curve = 0.5 * (
        2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2 + (3 * p1 - p0 - 3 * p2 + p3) * t**3
    )
    halves = np.linspace(start, end, len(curve))
    for (x, y), half in zip(curve, halves, strict=True):
        art.rect(x - half, y - half * 0.6, x + half, y + half * 0.6, color)
    for (x, y), half in zip(curve, halves, strict=True):
        if half >= 1:
            art.dot(x + side * half, y, lit)


def stars(art: Art, count: int, seed: int, low: int, clear: Mask) -> None:
    r = np.random.default_rng(seed)
    for _ in range(count):
        x, y = int(r.integers(0, art.w)), int(r.integers(0, low))
        if clear[y, x]:
            art.dot(x, y, str(r.choice(["fff1dc", "d9b3e6", "8f6fbc", "6d549c", "ffd3e2"])))


def petals(art: Art, count: int, seed: int, low: int) -> None:
    r = np.random.default_rng(seed)
    for _ in range(count):
        x, y = int(r.integers(0, art.w)), int(r.integers(4, low))
        art.rect(x, y, x + int(r.integers(0, 2)), y, str(r.choice(["ffd9e6", "ffb9d1", "f897ba"])))
