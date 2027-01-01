"""The faces of Kamikakushi that fill the screen: heads in relief, lit from below, drawn point by point.

The build only reads the pictures of the « visages » folder. To make them again, from the root of the project:

    uv run --no-project --with numpy --with scipy --with pillow python tools/minigames/visages.py
"""

from pathlib import Path

HOME = Path(__file__).parent / "visages"
W, H = 320, 180
# what is shown one after the other, and for how many ticks each
SERIES = {
    "prise": (("vide", 6), ("couture", 4), ("gueule", 5), ("gueule2", 5), ("gueule", 4), ("gueule2", 10)),
    "fille": (("fille", 5), ("fille_crie", 3), ("fille_crie2", 3), ("fille_crie", 3)),
    "pendu": (("pendu", 4), ("pendu2", 3), ("pendu", 2), ("pendu2", 4)),
    "controleur": (("controleur", 7), ("controleur2", 3), ("controleur", 2), ("controleur2", 6)),
    "terrier": (("terrier", 4), ("terrier2", 3), ("terrier", 2), ("terrier2", 5)),
    "ombre": (("ombre", 5),),
}
for _who in ("controleur", "terrier"):  # when one is caught, it lasts
    _twice = SERIES[_who] + SERIES[_who][1:]
    SERIES[f"{_who}_prise"] = (*_twice, (_twice[-1][0], 34 - sum(t for _, t in _twice)))


def files():
    """path -> bytes, for the pack."""
    return {
        f"assets/minijeux/textures/misc/kami_{f.stem}.png": f.read_bytes() for f in sorted(HOME.glob("*.png"))
    }


def face(
    seed,
    size=1.0,
    at=(0, 0),
    tilt=0.0,
    mouth=(0, 0),  # half width, half height of the hole
    jaw=0.0,  # how far down it hangs
    smile=0.0,
    eyes="noirs",  # noirs, blancs, rien
    seam=False,
    teeth=0,
    hair="longs",
    cap=False,
    light=(0.15, -0.95, 0.42),
    gain=1.0,
    tint=(1.0, 0.98, 0.93),
    blur=0,
    flip=False,
    skin=0.78,
):
    import numpy as np
    from scipy import ndimage

    r = np.random.default_rng(seed)
    K = 2  # drawn larger, then reduced
    yy, xx = np.mgrid[0 : H * K, 0 : W * K].astype(float)
    x, y = (xx / K - W / 2 - at[0]) / (62 * size), (yy / K - H / 2 - at[1]) / (62 * size)
    if flip:
        y = -y
    c, s = np.cos(tilt), np.sin(tilt)
    x, y = c * x + s * y, -s * x + c * y  # one unit: half of the width of a head
    bump = lambda a, b, p, q, k=2: np.exp(-(np.abs((x - a) / p) ** k + np.abs((y - b) / q) ** k))
    two = lambda a, b, p, q, k=2: bump(a, b, p, q, k) + bump(-a, b, p, q, k)
    low = y - 0.15
    long_ = 1.32 + jaw * 0.55
    wide = np.where(low > 0, 1 - 0.3 * (np.clip(low, 0, 3) / long_) ** 1.6 * 1.1, 1.0)
    d = np.sqrt((x / np.maximum(wide, 0.2)) ** 2 + (low / np.where(low > 0, long_, 1.45)) ** 2)
    z = np.sqrt(np.clip(1 - d**2.4, 0, 1)) * 1.05
    my = 0.78 + jaw * 0.35
    if eyes != "rien" or not seam:
        z += 0.16 * two(0.38, -0.34, 0.36, 0.13)  # brows
        z -= 0.34 * two(0.38, -0.08, 0.27, 0.2)  # sockets
        z += 0.3 * bump(0, 0.12, 0.13, 0.38) + 0.13 * bump(0, 0.36, 0.2, 0.12)  # nose
        z -= 0.1 * two(0.1, 0.44, 0.06, 0.05)
        z += 0.13 * two(0.55, 0.3, 0.26, 0.2)  # cheekbones
        z -= 0.2 * two(0.62, 0.68, 0.2, 0.34)  # hollow cheeks
        z += 0.1 * bump(0, my + 0.36, 0.25, 0.12)
    else:
        z -= 0.1 * two(0.38, -0.05, 0.34, 0.24)
        z += 0.07 * bump(0, 0.15, 0.16, 0.5)
    n = lambda k: ndimage.gaussian_filter(r.standard_normal(x.shape), k)
    unit = lambda q: q / (np.abs(q).max() + 1e-9)
    z += 0.05 * unit(n(9 * K)) + 0.02 * unit(n(3 * K)) + 0.012 * unit(n(1.0 * K))
    # the mouth: a hole, its lips, sometimes from ear to ear
    a, b = mouth
    hole = np.zeros_like(x)
    if seam:
        half = np.maximum(a, 0.012) * np.clip(1 - ((y - 0.1) / 1.15) ** 2, 0, 1) ** 0.6
        away = (np.abs(x + 0.03 * np.sin(y * 9)) - half) / 0.05
        hole = 1 / (1 + np.exp(np.clip(away * 3, -40, 40)))
        z -= 0.12 * np.exp(-(np.clip(away, 0, 9) ** 2) * 0.3)
        inner = np.clip(1 - np.abs(x) / np.maximum(half, 1e-3), 0, 1)
    elif a:
        cy = y - my + smile * (x / a) ** 2 * 0.35
        e = np.sqrt((x / a) ** 2 + (cy / b) ** 2)
        away = (e - 1) * min(a, b) / 0.05
        hole = 1 / (1 + np.exp(np.clip(away * 3, -40, 40)))
        z += 0.07 * np.exp(-((away - 1.4) ** 2) * 0.35)
        inner = np.clip(1 - e, 0, 1)
    gy, gx = np.gradient(z, 1 / (62 * size * K))
    nz = 1 / np.sqrt(gx**2 + gy**2 + 1)
    l = np.array(light) / np.linalg.norm(light)
    ly = -l[1] if flip else l[1]
    lit = np.clip((-gx * l[0] + gy * ly) * nz + l[2] * nz, 0, 1)
    shine = np.clip(lit, 0, 1) ** 14
    spots = unit(n(5 * K)) * 0.10 + unit(n(1.4 * K)) * 0.07
    veins = np.clip(1 - np.abs(unit(n(4 * K))) * 26, 0, 1) * 0.16
    v = (skin + spots - veins) * (0.05 + 1.0 * lit) + 0.10 * shine
    v *= np.clip((1 - d) * 7, 0, 1) ** 0.6
    img = np.stack([v * t for t in tint], -1)
    if eyes != "rien":
        for s_ in (-1, 1):
            q = np.sqrt(
                ((x - s_ * 0.38) / 0.225) ** 2 + ((y + 0.07) / (0.15 if eyes == "noirs" else 0.13)) ** 2
            )
            ball = np.clip((1.12 - q) * 7, 0, 1)[..., None]
            around = np.clip((1.75 - q) * 1.6, 0, 1)[..., None]
            img = img * (1 - around * 0.72) + np.array([0.05, 0.012, 0.012]) * around * 0.3
            if eyes == "noirs":
                eye = np.array([0.012, 0.01, 0.014]) * np.ones_like(img)
            else:
                white = 0.62 * np.sqrt(np.clip(1 - q**2, 0, 1)) + 0.08
                red = np.clip(1 - np.abs(unit(n(2 * K))) * 14, 0, 1) * np.clip(q, 0, 1) * 0.5
                eye = np.stack([white, white * (1 - red) * 0.95, white * (1 - red) * 0.86], -1)
                dot = np.sqrt((x - s_ * 0.38 + s_ * 0.03) ** 2 + (y + 0.075) ** 2)
                eye *= np.clip((dot - 0.028) * 60, 0, 1)[..., None]
            spark = np.exp(-(((x - s_ * 0.38 - 0.05) / 0.026) ** 2 + ((y + 0.0) / 0.022) ** 2)) * 0.9
            img = img * (1 - ball) + eye * ball + (spark * ball[..., 0])[..., None]
            tears = np.exp(-(((x - s_ * (0.36 + 0.03 * np.sin(y * 11))) / 0.028) ** 2)) * np.clip((y - 0.05) * 9, 0, 1) * np.clip((1.05 - y) * 2, 0, 1)  # fmt: skip
            img *= (1 - 0.75 * tears * (eyes == "noirs"))[..., None]
    if a or seam:
        throat = np.stack(
            [0.16 * (1 - inner) ** 2 + 0.01, 0.02 * (1 - inner) ** 2, 0.022 * (1 - inner) ** 2], -1
        )
        if teeth:
            tooth = np.zeros_like(x)
            for k in range(teeth):
                for side in (-1, 1):
                    p = (k + 0.5) / teeth * 2 - 1 + r.uniform(-0.02, 0.02)
                    size_ = r.uniform(0.7, 1.25)
                    if seam:  # on both sides of the slit, up to the forehead
                        ty = 0.1 + p * 1.0
                        edge = max(a, 0.01) * max(0, 1 - ((ty - 0.1) / 1.15) ** 2) ** 0.6
                        long_t = edge * 0.75 * size_
                        u = (edge - side * x) / max(long_t, 1e-3)
                        w_ = np.abs(y - ty) / (1.0 / teeth * 0.95)
                    else:
                        tx = p * a * 0.94
                        rim = b * np.sqrt(max(0, 1 - (tx / a) ** 2))
                        mid = my - smile * (tx / a) ** 2 * 0.35
                        long_t = rim * (0.62 if b < 0.3 else 0.36) * size_
                        u = (rim - side * (y - mid)) / max(long_t, 1e-3)
                        w_ = np.abs(x - tx) / (a / teeth * 0.95)
                    one = (
                        np.clip((1 - u - 0.0) * 6, 0, 1)
                        * (u > -0.4)
                        * np.clip((1.02 - 0.75 * np.clip(u, 0, 1) - w_) * 7, 0, 1)
                    )
                    tooth = np.maximum(tooth, one * (0.55 + 0.35 * np.clip(1 - w_, 0, 1)) * r.uniform(0.7, 1))
            stain = 1 + 0.5 * unit(n(1.5 * K))
            throat = throat * (1 - np.clip(tooth, 0, 1)[..., None]) + tooth[..., None] * np.stack([0.72 * stain, 0.62 * stain, 0.42 * stain], -1)  # fmt: skip
        img = img * (1 - hole[..., None]) + throat * hole[..., None]
        if seam and a < 0.03:  # stitches
            for k in range(13):
                ty = -0.95 + k * 0.165
                line = np.exp(-(((y - ty - 0.12 * x) / 0.014) ** 2)) * (np.abs(x) < 0.1)
                img *= (1 - 0.85 * line)[..., None]
    if hair:
        fall = {"longs": 9.0, "courts": 0.85, "rares": 9.0}[hair]
        count = {"longs": 300, "courts": 260, "rares": 70}[hair]
        veil = np.zeros_like(x)
        for _ in range(count):
            side = r.choice((-1, 1))
            root = r.uniform(-0.9, 0.9)
            end = side * (r.uniform(0.84, 1.4) if r.random() < 0.94 else r.uniform(0.1, 0.8))
            top = -1.45 + 0.3 * abs(root)
            path = root * 0.7 + (end - root * 0.7) * np.clip((y - top) / r.uniform(0.5, 0.9), 0, 1) ** 0.55
            path = path + 0.05 * np.sin(y * r.uniform(1, 5) + r.uniform(0, 6))
            thick = r.uniform(0.006, 0.022)
            strand = np.exp(-(((x - path) / thick) ** 2)) * (y > top) * (y < fall + r.uniform(-0.05, 0.05))
            veil = np.maximum(veil, strand)
        if hair == "courts":  # a fringe cut straight
            veil = np.maximum(veil, np.clip((1.12 - np.abs(x)) * 9, 0, 1) * np.clip((-0.42 - y + 0.02 * np.sin(x * 60)) * 25, 0, 1) * np.clip((d < 1.15) * 1.0, 0, 1))  # fmt: skip
        gloss = (np.clip(unit(n(1 * K)), 0, 1) * 0.07 + 0.01) * np.exp(-3 * np.clip(d - 0.9, 0, 9))
        img = img * (1 - veil[..., None]) + (gloss * veil)[..., None] * np.array([0.8, 0.8, 1.0])
    if cap:
        peak = np.clip((-0.36 - y + 0.13 * x**2) * 14, 0, 1) * (np.abs(x) < 1.22)
        img *= (1 - np.clip((-0.02 - y) * 3.5, 0, 0.85) * (np.abs(x) < 1.2))[..., None]
        cloth = 0.035 + 0.05 * np.clip(lit, 0, 1) * 0 + 0.02 * unit(n(1 * K))
        rim = np.exp(-(((y + 0.37 - 0.13 * x**2) / 0.022) ** 2)) * (np.abs(x) < 1.2) * 0.3
        badge = np.exp(-(((x) / 0.12) ** 4 + ((y + 0.86) / 0.1) ** 4)) * 0.45
        img = img * (1 - peak[..., None]) + ((cloth + badge)[..., None] * np.array([1, 0.85, 0.5])) * peak[..., None] + rim[..., None] * 0.6  # fmt: skip
    img = np.clip(img * gain, 0, 1)
    if blur:
        img = 0.5 * img + 0.5 * ndimage.uniform_filter1d(img, blur * K, axis=1)
    img = img.reshape(H, K, W, K, 3).mean((1, 3))
    v = (
        np.hypot((np.arange(W) - W / 2) / W, 0)[None] ** 2
        + (np.hypot((np.arange(H) - H / 2) / H, 0)[:, None]) ** 2
    )
    img *= np.clip(1.25 - 1.7 * v, 0, 1)[..., None]
    if size > 0.9:  # the colours come apart on the sides
        img[..., 0] = np.roll(img[..., 0], 2, 1)
        img[..., 2] = np.roll(img[..., 2], -2, 1)
    img = np.clip(img, 0, 1) ** 0.72
    img += r.normal(0, 0.016, img.shape[:2])[..., None]
    img *= (1 - 0.10 * (np.arange(H) % 3 == 0))[:, None, None]
    return np.clip(img * 255, 0, 255).astype("uint8")


ART = {
    "vide": dict(seed=3, size=0.95, eyes="rien", seam=True, mouth=(0.01, 0)),
    "couture": dict(seed=4, size=1.35, eyes="rien", seam=True, mouth=(0.2, 0), teeth=11, tilt=0.06),
    "gueule": dict(
        seed=5, size=1.9, eyes="rien", seam=True, mouth=(0.55, 0), teeth=12, blur=5, tint=(1, 0.86, 0.8)
    ),
    "gueule2": dict(
        seed=6,
        size=2.35,
        at=(8, 6),
        eyes="rien",
        seam=True,
        mouth=(0.68, 0),
        teeth=12,
        tilt=-0.12,
        blur=9,
        tint=(1, 0.74, 0.68),
    ),  # fmt: skip
    "fille": dict(
        seed=7, size=1.2, at=(0, -8), mouth=(0.5, 0.1), smile=0.9, teeth=11, hair="courts", gain=1.15
    ),
    "fille_crie": dict(
        seed=8, size=1.55, at=(0, -40), mouth=(0.42, 0.62), jaw=1.1, teeth=9, hair="courts", blur=5
    ),
    "fille_crie2": dict(
        seed=9,
        size=1.95,
        at=(-10, -62),
        mouth=(0.46, 0.68),
        jaw=1.2,
        teeth=9,
        hair="courts",
        tilt=0.14,
        blur=9,
        tint=(1, 0.8, 0.76),
    ),  # fmt: skip
    "pendu": dict(
        seed=10,
        size=1.3,
        at=(0, 34),
        eyes="blancs",
        mouth=(0.3, 0.3),
        jaw=0.5,
        teeth=8,
        flip=True,
        hair="longs",
    ),  # fmt: skip
    "pendu2": dict(
        seed=11,
        size=1.7,
        at=(6, 58),
        eyes="blancs",
        mouth=(0.4, 0.55),
        jaw=0.9,
        teeth=8,
        flip=True,
        hair="longs",
        tilt=0.1,
        blur=7,
    ),  # fmt: skip
    "controleur": dict(
        seed=12,
        size=1.2,
        at=(0, 0),
        eyes="noirs",
        mouth=(0.62, 0.13),
        smile=0.9,
        teeth=13,
        hair=None,
        cap=True,
    ),  # fmt: skip
    "controleur2": dict(
        seed=13,
        size=1.7,
        at=(4, -26),
        eyes="noirs",
        mouth=(0.6, 0.5),
        smile=0.5,
        jaw=0.7,
        teeth=12,
        hair=None,
        cap=True,
        tilt=-0.08,
        blur=7,
    ),  # fmt: skip
    "terrier": dict(
        seed=14,
        size=1.45,
        at=(0, -22),
        eyes="rien",
        mouth=(0.55, 0.42),
        jaw=0.6,
        teeth=14,
        hair="rares",
        skin=0.6,
        tint=(1, 0.93, 0.84),
    ),  # fmt: skip
    "terrier2": dict(
        seed=15,
        size=2.1,
        at=(-6, -60),
        eyes="rien",
        mouth=(0.6, 0.62),
        jaw=0.9,
        teeth=14,
        hair="rares",
        skin=0.6,
        tilt=0.12,
        blur=9,
        tint=(1, 0.8, 0.7),
    ),  # fmt: skip
    "ombre": dict(
        seed=16,
        size=1.05,
        at=(0, -6),
        eyes="blancs",
        mouth=(0.55, 0.1),
        smile=0.9,
        teeth=11,
        hair="longs",
        gain=0.16,
        light=(0.5, -0.8, 0.2),
    ),  # fmt: skip
}


def draw(name):
    from PIL import Image

    im = Image.fromarray(face(**ART[name])).quantize(
        64, method=Image.Quantize.MAXCOVERAGE, kmeans=3, dither=0
    )
    im.save(HOME / f"{name}.png", optimize=True)
    return name, (HOME / f"{name}.png").stat().st_size


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    HOME.mkdir(exist_ok=True)
    with ProcessPoolExecutor(6) as pool:
        for line in pool.map(draw, ART):
            print(*line)
