"""The sounds of Kamikakushi, made from nothing but arithmetic: nobody was recorded, nothing was borrowed.

The build only reads the files of the « sons » folder. To make them again, from the root of the project:

    uv run --no-project --with numpy --with scipy --with soundfile python tools/minigames/sons.py

In stereo, a sound is heard inside the head, whatever its place: for what only one player hears. In mono, it
comes from where it is played.
"""

from pathlib import Path

HOME = Path(__file__).parent / "sons"
RATE = 32000
LOOPS = (
    "route",
    "foret",
    "terrier",
    "poursuite",
    "bourg",
    "clinique",
    "arbre",
)  # long ones, read little by little by the game


def files():
    """path -> bytes or JSON, for the pack."""
    found = sorted(HOME.glob("*.ogg"))
    index = {
        f"kami.{f.stem}": {"sounds": [{"name": f"minijeux:kami/{f.stem}", "stream": f.stem in LOOPS}]}
        for f in found
    }
    return {f"assets/minijeux/sounds/kami/{f.name}": f.read_bytes() for f in found} | {
        "assets/minijeux/sounds.json": index,
        # Before 1.9 a blow had no sound of its own: only the cry of who is hit
        "assets/minecraft/sounds.json": {
            f"entity.player.attack.{name}": {"replace": True, "sounds": []}
            for name in ("strong", "weak", "nodamage", "knockback", "crit")
        }
        # The shots of the Bataille de peinture: the game plays it by itself, five times a second for each player
        | {"entity.snowball.throw": {"replace": True, "sounds": []}},
    }


def make():
    """name -> samples, mono or stereo."""
    import numpy as np
    from scipy import signal

    r = np.random.default_rng(13)
    T = lambda s: np.arange(int(s * RATE)) / RATE
    white = lambda s: r.standard_normal(int(s * RATE))

    def band(x, low, high, order=2):
        return signal.sosfilt(signal.butter(order, (low, high), "band", fs=RATE, output="sos"), x)

    def under(x, high, order=2):
        return signal.sosfilt(signal.butter(order, high, "low", fs=RATE, output="sos"), x)

    def above(x, low, order=2):
        return signal.sosfilt(signal.butter(order, low, "high", fs=RATE, output="sos"), x)

    def curve(s, *points):
        """A line through (moment, value), moments from 0 to 1."""
        t = np.linspace(0, 1, int(s * RATE))
        return np.interp(t, [p[0] for p in points], [p[1] for p in points])

    def slow(s, hz):
        """A soft random line between -1 and 1 that turns « hz » times a second."""
        n = max(4, int(s * hz) + 3)
        y = np.interp(np.linspace(0, n - 1, int(s * RATE)), np.arange(n), r.uniform(-1, 1, n))
        return under(y, hz * 2, 1)

    phase = lambda f: 2 * np.pi * np.cumsum(f) / RATE
    saw = lambda f: signal.sawtooth(phase(f))

    def glottis(f, sharp=0.25):
        """The buzz of a throat: a train of short pulses."""
        p = (phase(f) / (2 * np.pi)) % 1
        return np.where(p < sharp, np.sin(np.pi * p / sharp) ** 2, 0) - sharp / 2

    def mouth(x, formants):
        """What a throat becomes in a mouth: (Hz, width, weight)."""
        return sum(w * band(x, max(40, f - b), min(RATE / 2 - 50, f + b), 1) for f, b, w in formants)

    def glide(x, steps, grain=0.03):
        """A mouth that moves: (moment, formants) from one to the next."""
        n, out = len(x), np.zeros(len(x))
        layers = [(at, mouth(x, f)) for at, f in steps]
        t = np.linspace(0, 1, n)
        for k, (at, y) in enumerate(layers):
            w = np.interp(t, [a for a, _ in layers], [float(j == k) for j in range(len(layers))])
            out += y * w
        return out

    def room(x, s=1.6, wet=0.35, dark=3500, pre=0.012):
        """A place around a sound; stereo in, stereo out."""
        if x.ndim == 2:
            return np.stack([room(x[:, k], s, wet, dark, pre) for k in (0, 1)], 1)
        t = T(s)
        echo = under(r.standard_normal(len(t)) * np.exp(-6.5 * t / s), dark)
        echo = np.concatenate([np.zeros(int(pre * RATE)), echo])
        echo /= np.sqrt(np.sum(echo**2))
        y = signal.fftconvolve(x, echo)
        dry = np.concatenate([x, np.zeros(len(y) - len(x))])
        return dry * (1 - wet) + y * wet * 1.4

    hard = lambda x, k: np.tanh(x / (np.max(np.abs(x)) + 1e-9) * k) / np.tanh(k)

    def pan(x, where):
        """where: -1 on the left, 1 on the right; a line as long as the sound."""
        a = (np.asarray(where) + 1) * np.pi / 4
        return np.stack([x * np.cos(a), x * np.sin(a)], 1)

    def lay(s, *parts):
        """(moment in seconds, sound, volume) on one tape."""
        wide = any(p[1].ndim == 2 for p in parts)
        n = max(int(s * RATE), *(int(at * RATE) + len(x) for at, x, _ in parts))
        out = np.zeros((n, 2) if wide else n)
        for at, x, vol in parts:
            if wide and x.ndim == 1:
                x = np.stack([x, x], 1)
            k = int(at * RATE)
            out[k : k + len(x)] += x * vol
        return out

    unit = lambda x: x / (np.max(np.abs(x)) + 1e-9)

    # ------------------------------------------------------------------ throats
    AH = ((950, 130, 1), (1500, 160, 0.8), (2900, 260, 0.7), (3900, 350, 0.5))
    EE = ((420, 90, 0.7), (2700, 250, 1), (3400, 300, 0.8), (4400, 400, 0.4))
    OO = ((450, 90, 1), (900, 120, 0.6), (2600, 200, 0.2))

    def scream(s, pitches, rough, noise, push, form=AH, end=None):
        """What makes a scream unbearable is its roughness: the loudness shakes 40 to 90 times a second."""
        f = curve(s, *pitches) * (1 + 0.025 * slow(s, 30) + 0.012 * np.sin(2 * np.pi * 7 * T(s)))
        x = glottis(f) + 0.5 * glottis(f * 1.013) + 0.35 * glottis(f * 0.503, 0.12)
        shake = 1 - rough * (
            0.5 + 0.5 * np.sin(phase(curve(s, (0, 45), (0.5, 88), (1, 38)) * (1 + 0.2 * slow(s, 12))))
        )
        x = glide(x, ((0, form), (1, end or form))) + noise * band(white(s), 1800, 7500)
        body = curve(s, (0, 0), (0.015, 1), (0.7, 0.95), (1, 0))
        return hard(x * shake, push) * body

    out = {}
    one = scream(1.5, ((0, 620), (0.08, 1250), (0.5, 1420), (0.8, 1100), (1, 520)), 0.75, 0.10, 3.2)
    out["cri1"] = room(one, 1.4, 0.25, 6000)
    low = scream(1.7, ((0, 300), (0.1, 520), (0.6, 430), (1, 120)), 0.9, 0.14, 5, AH, OO)
    high = scream(1.7, ((0, 900), (0.12, 1750), (0.55, 1500), (1, 420)), 0.7, 0.1, 3, EE, AH)
    out["cri2"] = room(0.8 * low + 0.65 * high, 1.8, 0.3, 5000)
    # a string that breaks, played backwards, then the throat
    t = T(0.9)
    metal = sum(np.sin(2 * np.pi * f * t * (1 + 0.05 * t)) * w for f, w in ((1170, 1), (1733, 0.9), (2411, 0.8), (3307, 0.7), (4129, 0.5), (5231, 0.4)))  # fmt: skip
    metal = hard(metal * np.exp(3.2 * (t - 0.9)) * (1 + 0.6 * slow(0.9, 60)), 2)
    out["cri3"] = lay(0, (0, metal, 0.7), (0.86, out["cri1"], 0.6), (0.86, scream(1.3, ((0, 1900), (0.2, 2300), (1, 800)), 0.8, 0.2, 4, EE), 0.7))  # fmt: skip
    # far away, somebody who is not coming back
    far = scream(2.4, ((0, 480), (0.2, 760), (0.7, 700), (1, 380)), 0.35, 0.03, 1.6)
    out["cri_loin"] = under(room(far, 3.5, 0.8, 1800), 2200)

    def laugh(base, beats, step):
        parts = []
        for k in range(beats):
            s = 0.13 + 0.02 * r.random()
            f = base * (1.12 - 0.045 * k) * curve(s, (0, 0.93), (0.3, 1.1), (1, 0.8))
            x = mouth(glottis(f, 0.35), ((1150, 180, 1), (1900, 220, 0.7), (3600, 350, 0.45)))
            x += 0.05 * band(white(s), 2500, 6500)
            parts.append((k * step * (1 + 0.1 * r.random()), unit(x * curve(s, (0, 0), (0.15, 1), (0.5, 0.7), (1, 0))), 1 - 0.07 * k))  # fmt: skip
        return lay(0, *parts)

    out["rire1"] = room(laugh(520, 6, 0.17), 2.0, 0.4, 4000)
    a = laugh(470, 9, 0.15)
    out["rire2"] = room(pan(a, np.linspace(-0.95, 0.95, len(a))), 1.4, 0.25, 4500)  # turns round the head
    n = laugh(300, 7, 0.21)
    out["rire3"] = room(
        hard(n + 0.7 * np.interp(np.arange(len(n)) * 0.5, np.arange(len(n)), n), 3), 2.4, 0.4, 2500
    )

    def sob(s, base):
        f = (
            base
            * curve(s, (0, 0.9), (0.25, 1.25), (0.6, 1.05), (1, 0.75))
            * (1 + 0.05 * np.sin(2 * np.pi * 9 * T(s)))
        )
        x = mouth(glottis(f, 0.4), ((700, 140, 1), (1300, 180, 0.6), (3300, 350, 0.3)))
        return unit((x + 0.04 * band(white(s), 1500, 5000)) * curve(s, (0, 0), (0.2, 1), (0.75, 0.5), (1, 0)))

    sniff = lambda s: unit(band(white(s), 1800, 5200) * curve(s, (0, 0), (0.7, 1), (1, 0)))
    out["pleurs1"] = room(lay(2.4, (0, sob(0.75, 430), 1), (0.85, sob(0.4, 400), 0.7), (1.3, sob(0.35, 385), 0.6), (1.85, sniff(0.3), 0.25)), 1.4, 0.3)  # fmt: skip
    out["pleurs2"] = room(lay(2.4, (0, sniff(0.25), 0.3), (0.4, sob(1.3, 380), 1), (1.75, sob(0.3, 360), 0.5)), 1.4, 0.3)  # fmt: skip

    def whisper(syllables, pace):
        """Breath through a mouth that speaks no language."""
        vowels = [AH, EE, OO, ((600, 110, 1), (1200, 150, 0.8), (2700, 250, 0.6)), ((550, 100, 0.8), (1900, 200, 1), (2700, 250, 0.7))]  # fmt: skip
        parts, at = [], 0.0
        for _ in range(syllables):
            s = pace * r.uniform(0.75, 1.4)
            u, v = r.integers(0, len(vowels), 2)
            x = glide(white(s), ((0, vowels[u]), (1, vowels[v]))) * curve(
                s, (0, 0.1), (0.25, 1), (0.7, 0.8), (1, 0.05)
            )
            parts.append((at, unit(x), r.uniform(0.6, 1)))
            if r.random() < 0.65:  # s, ch, t
                hiss = r.uniform(0.04, 0.11)
                c = (3000, 7500) if r.random() < 0.5 else (1900, 4500)
                parts.append(
                    (max(0, at - hiss * 0.5), unit(band(white(hiss), *c) * np.hanning(int(hiss * RATE))), 0.8)
                )
            at += s * r.uniform(0.85, 1.1) + (0.16 if r.random() < 0.2 else 0)
        return lay(0, *parts)

    for k, (count, pace) in enumerate(((9, 0.17), (6, 0.24), (13, 0.12)), 1):
        w = whisper(count, pace)
        where = (np.full(len(w), -0.92), np.full(len(w), 0.92), np.linspace(0.95, -0.95, len(w)))[k - 1]
        out[f"murmure{k}"] = room(pan(w, where), 0.35, 0.08, 6000)  # dry: a mouth on the ear
    crowd = [(r.uniform(0, 1.6), pan(w := whisper(int(r.integers(7, 14)), r.uniform(0.1, 0.2)), np.full(len(w), r.uniform(-1, 1))), r.uniform(0.35, 0.9)) for _ in range(14)]  # fmt: skip
    many = lay(4.2, *crowd)
    many *= curve(len(many) / RATE, (0, 0.15), (0.75, 1), (0.93, 1), (1, 0))[: len(many), None]
    out["foule"] = room(many, 1.0, 0.2, 5000)

    def breath(s, low, high, rattle):
        x = band(white(s), low, high) + 0.4 * band(white(s), 250, 700)
        crack = np.where(r.random(len(x)) < 0.004, r.standard_normal(len(x)), 0)
        return unit(x) * (1 - rattle) + unit(under(signal.lfilter([1], [1, -0.92], crack), 2500)) * rattle

    inn = breath(1.0, 900, 3600, 0.35) * curve(1.0, (0, 0), (0.6, 1), (0.95, 0.8), (1, 0))
    outw = breath(1.4, 450, 2200, 0.45) * curve(1.4, (0, 0), (0.15, 1), (1, 0))
    out["haleine"] = room(lay(0, (0, inn, 0.7), (1.12, outw, 1)), 0.4, 0.12)

    # ------------------------------------------------------------------ blows
    def drum(f0, f1, s, skin, soft=0.001):
        x = (
            np.minimum(1, T(s) / soft)
            * np.sin(phase(f1 + (f0 - f1) * np.exp(-T(s) * 22)))
            * np.exp(-T(s) * 5 / s)
        )
        return hard(x + skin * under(white(s), 1800) * np.exp(-T(s) * 70), 1.8)

    s = 2.4
    blow = hard(np.sin(phase(28 + 85 * np.exp(-T(s) * 7))) * np.exp(-T(s) * 2.2) * np.minimum(1, (s - T(s)) * 4) + 0.7 * under(white(s), 900) * np.exp(-T(s) * 14), 3)  # fmt: skip
    crash = sum(
        np.sin(2 * np.pi * f * T(s) + f) * np.exp(-T(s) * d)
        for f, d in ((311, 2), (467, 2.6), (743, 3), (1129, 4), (1747, 5))
    )
    out["choc"] = room(blow + 0.18 * crash, 2.6, 0.3, 2500)

    def strings(s, tones, tremble, grit):
        """Bows on strings a hair apart: no chord, only a wall."""
        x = np.zeros((int(s * RATE), 2))
        for k, f in enumerate(tones):
            line = f if isinstance(f, np.ndarray) else np.full(int(s * RATE), float(f))
            v = saw(line * (1 + 0.006 * slow(s, 6))) + 0.8 * saw(line * 1.009)
            v = band(v, 200, 6500) * (1 - tremble * (0.5 + 0.5 * np.sin(2 * np.pi * (11 + k) * T(s) + k)))
            x += pan(v, np.full(len(v), -0.8 + 1.6 * k / max(1, len(tones) - 1)))
        return hard(x + grit * white(s)[:, None] * 0.05, 1.6)

    s = 1.3
    stab = strings(s, (587, 622, 1245, 1319, 1865, 1976, 2637), 0.35, 1) * curve(s, (0, 0), (0.01, 1), (0.3, 0.55), (1, 0))[:, None]  # fmt: skip
    out["archet"] = room(lay(0, (0, stab, 0.8), (0, blow[: int(1.5 * RATE)], 0.55)), 1.6, 0.25, 6000)
    s = 3.6
    up = lambda f, g: f * (g / f) ** (np.linspace(0, 1, int(s * RATE)) ** 1.6)
    rise = strings(s, (up(196, 880), up(207, 1040), up(311, 1480), up(329, 1720), up(466, 2350)), 0.7, 2)
    rise += (0.35 * band(white(s), 700, 6000) * curve(s, (0, 0), (0.5, 0.2), (1, 1)))[:, None]
    out["montee"] = rise * (curve(s, (0, 0.02), (0.6, 0.35), (0.985, 1), (1, 0)) ** 1.2)[:, None]

    def crack(tone):
        s = 0.09
        return unit(band(white(s), tone * 0.7, tone * 1.5) * np.exp(-T(s) * 75) + 0.6 * np.sin(2 * np.pi * tone * 0.45 * T(s)) * np.exp(-T(s) * 60))  # fmt: skip

    beats = np.cumsum(r.uniform(0.02, 0.13, 17))
    out["os"] = room(
        lay(0, *[(b, crack(r.uniform(700, 2600)), r.uniform(0.4, 1)) for b in beats]), 0.8, 0.22, 4000
    )
    # who crawls: nails, cloth, and the clicks of a throat that listens
    drag = band(white(0.8), 300, 1700) * np.hanning(int(0.8 * RATE)) * (1 + 0.8 * slow(0.8, 40))
    clicks = [
        (0.75 + 0.052 * k * (1 + 0.012 * k), crack(1500 - 28 * k), 0.75 * (1 - k / 26)) for k in range(20)
    ]
    out["rampe"] = room(lay(0, (0, unit(drag), 0.6), (0.1, crack(500), 0.8), (0.42, crack(420), 0.7), *clicks), 1.0, 0.25, 3500)  # fmt: skip

    # ------------------------------------------------------------------ things
    speaker = lambda x: hard(band(x, 480, 2600, 3), 2.2)
    bell = lambda f, s: sum(
        np.sin(2 * np.pi * f * m * T(s)) * np.exp(-T(s) * (2.2 + m)) / m for m in (1, 2, 3.01)
    )
    tape = lay(2.6, (0, bell(659, 1.2), 1), (0.55, bell(523, 1.6), 1))
    tape = np.interp(np.arange(len(tape)) + 55 * np.sin(2 * np.pi * 3.1 * np.arange(len(tape)) / RATE), np.arange(len(tape)), tape)  # fmt: skip
    dust = np.where(r.random(len(tape)) < 0.0012, r.standard_normal(len(tape)) * 5, 0)
    out["annonce"] = room(
        speaker(unit(tape) + 0.05 * white(len(tape) / RATE)[: len(tape)] + 0.25 * dust), 1.2, 0.2
    )
    s = 1.6
    gate = (np.interp(np.arange(int(s * RATE)), np.arange(0, int(s * RATE), 900), r.random(len(range(0, int(s * RATE), 900)))) > 0.35)  # fmt: skip
    out["friture"] = speaker((white(s) + 0.6 * saw(np.full(int(s * RATE), 100.0))) * (0.25 + gate)) * curve(s, (0, 0), (0.02, 1), (0.9, 0.8), (1, 0))  # fmt: skip
    # « Kagome, kagome », in a box whose spring is dying
    from jeux.kamikakushi.regles import TUNE

    notes, at = [], 0.0
    for k, tone in enumerate(TUNE):
        if tone is not None:
            f = 523.25 * 2 ** ((tone - 12) / 12) * (1 + 0.006 * r.uniform(-1, 1)) * (1 - 0.0028 * k)
            s = 1.8
            pin = sum(np.sin(2 * np.pi * f * m * T(s)) * np.exp(-T(s) * d) * w for m, d, w in ((1, 3, 1), (2.76, 6, 0.4), (5.4, 11, 0.2)))  # fmt: skip
            notes.append((at, pin + 0.15 * np.pad(crack(3000), (0, len(pin) - int(0.09 * RATE))), 0.8))
        at += 0.36 * (1 + 0.0032 * k * k)
    out["boite"] = room(lay(0, *notes), 1.8, 0.3, 5000)

    # ------------------------------------------------------------------ what never stops
    def ring(x, s, fade=1.0):
        """The end melts into the start: one never hears where it begins."""
        n, f = int(s * RATE), int(fade * RATE)
        w = np.sqrt(np.linspace(0, 1, f))
        w = w[:, None] if x.ndim == 2 else w
        y = x[:n].copy()
        y[:f] = y[:f] * w + x[n : n + f] * w[::-1]
        return y

    both = lambda make_: np.stack([make_(), make_()], 1)
    s = 8.0
    roll = both(
        lambda: (
            under(white(s + 1), 130, 3) * 6 + band(white(s + 1), 180, 420) * 0.6 * (1 + 0.5 * slow(s + 1, 2))
        )
    )
    joint = lay(0, (0, drum(150, 70, 0.22, 0.5, 0.004), 1), (0.17, drum(130, 65, 0.22, 0.4, 0.004), 0.8))
    roll = unit(roll) * 0.8
    for k in range(8):  # the rails, one after the other
        a = int((k + 0.3) * RATE)
        roll[a : a + len(joint)] += joint[:, None] * 0.5
    out["route"] = ring(roll, s)
    s = 16.0
    wind = both(lambda: band(white(s + 2), 140, 520) * (1.1 + slow(s + 2, 0.4)) + 0.25 * band(white(s + 2), 900, 1500) * (1 + slow(s + 2, 0.7)) ** 2)  # fmt: skip
    hum = sum(np.sin(2 * np.pi * f * T(s + 2) + f) * (1 + 0.6 * slow(s + 2, 0.3)) for f in (41.2, 43.6, 61.7))
    moan = lay(s + 2, (4.5, under(out["cri_loin"], 900), 0.5), (12.0, np.interp(np.arange(int(3 * RATE)) * 0.7, np.arange(len(out["cri_loin"])), under(out["cri_loin"], 700)), 0.4))[: int((s + 2) * RATE)]  # fmt: skip
    out["foret"] = ring(unit(wind) * 0.55 + 0.12 * hum[:, None] + moan[:, None] * 0.35, s, 2.0)
    s = 14.0
    deep = both(lambda: under(white(s + 2), 90, 3) * 5 * (1.2 + slow(s + 2, 0.5)))
    stone = sum(
        np.sin(phase(np.full(int((s + 2) * RATE), f) * (1 + 0.01 * slow(s + 2, 0.5))))
        for f in (55, 58.3, 82.4, 87.3)
    )
    cave = unit(deep) * 0.7 + 0.09 * stone[:, None]
    for k in range(15):  # a heart in the walls
        for d, v in ((0, 0.55), (0.24, 0.35)):
            b = drum(62, 38, 0.3, 0, 0.03)
            a = int((k * 1.0 + d) * RATE)
            cave[a : a + len(b)] += (b * v)[:, None]
    for _ in range(9):  # earth that falls
        c = pan(crack(r.uniform(900, 2400)), r.uniform(-0.9, 0.9)) * 0.18
        a = int(r.uniform(0, s) * RATE)
        cave[a : a + len(c)] += c
    out["terrier"] = ring(cave, s, 1.0)
    # taiko, and bows that never agree: 8 seconds, 150 beats a minute
    s = 8.0
    base = strings(s, (98, 104, 147, 155.6, 311, 329.6), 0.85, 1) * 0.33
    hits = np.zeros(int(s * RATE) + RATE)
    for k in range(80):
        a = int(k * 0.1 * RATE)
        if k % 4 == 0 or k % 16 in (6, 7, 11, 14) or k > 71:
            b = drum(120, 52, 0.5, 0.9) if k % 4 == 0 else drum(190, 90, 0.25, 1.1) * 0.6
            hits[a : a + len(b)] += b * (0.9 if k % 16 == 0 else 0.65)
    hits[:RATE] += hits[int(s * RATE) :]
    chase = base + hits[: int(s * RATE), None]
    for k in range(4):
        n = stab[: int(0.35 * RATE)] * np.linspace(1, 0, int(0.35 * RATE))[:, None]
        a = int((k * 1.6 + 1.2) * RATE)
        chase[a : a + len(n)] += n * 0.4
    out["poursuite"] = chase
    # ------------------------------------------------------------------ the village, and after
    s = 2.6  # an old telephone: two gongs and a hammer, then what is left of them
    gongs = sum(
        np.sin(2 * np.pi * f * T(s)) * w for f, w in ((1180, 1), (1487, 0.9), (2790, 0.5), (3560, 0.4))
    )
    hammer = 0.35 + 0.65 * np.abs(signal.sawtooth(2 * np.pi * 21 * T(s))) ** 2
    held = np.where(T(s) < 0.95, 1.0, np.exp(-(T(s) - 0.95) * 5))
    out["telephone"] = room(hard(gongs * np.where(T(s) < 0.95, hammer, 0.6) * held, 1.6), 0.9, 0.18, 5000)
    knock = drum(210, 120, 0.16, 1.5) + 0.5 * np.pad(crack(900), (0, int(0.16 * RATE) - int(0.09 * RATE)))
    out["frappe"] = room(lay(1.5, (0, knock, 0.8), (0.34, knock, 0.9), (0.66, knock, 1)), 0.7, 0.2, 2600)
    # those who walk: a drum for each step of all of them, small bells, and a flute without breath
    s = 6.0
    step = lay(s, *[(1.5 * k, drum(95, 48, 0.7, 0.4, 0.004), 0.9) for k in range(4)], *[(1.5 * k + 0.75, drum(150, 90, 0.3, 0.8), 0.35) for k in range(4)])  # fmt: skip
    small = lay(s, *[(0.3 * k + 0.02 * r.uniform(), unit(bell(2093 * r.choice((1, 1.059, 1.5)), 0.5)), 0.16 * r.uniform(0.4, 1)) for k in range(18)])  # fmt: skip
    tune = np.repeat([392, 415.3, 392, 311.1, 293.7, 311.1], int(RATE))[: int(s * RATE)].astype(float)
    flute = np.sin(phase(under(tune, 6, 1) * (1 + 0.008 * np.sin(2 * np.pi * 5 * T(s))))) + 0.35 * band(
        white(s), 500, 1600
    )
    march = step[: int(s * RATE)] + small[: int(s * RATE)] + 0.16 * unit(flute) * (0.6 + 0.4 * slow(s, 1))
    out["cortege"] = room(march, 1.6, 0.3, 3200)
    # a village where everything still turns: a wind chime, insects, a wireless in some kitchen
    s = 14.0
    air = both(lambda: band(white(s + 2), 160, 600) * (1 + 0.8 * slow(s + 2, 0.3)))
    night = unit(air) * 0.35
    cricket = np.sin(2 * np.pi * 4300 * T(s + 2)) * (np.sin(2 * np.pi * 31 * T(s + 2)) > 0.2) * np.clip(slow(s + 2, 0.8) * 3, 0, 1)  # fmt: skip
    night += pan(under(cricket, 6000) * 0.05, 0.6 * np.ones(len(cricket)))
    for f, a in ((1568, 1.2), (1976, 1.7), (2349, 5.9), (1568, 6.3), (1760, 10.4), (2349, 10.7)):
        n, k = pan(bell(f, 2.2) * 0.12, -0.5), int(a * RATE)
        night[k : k + len(n)] += n
    song = np.interp(np.arange(int(5 * RATE)) * 0.8, np.arange(len(out["boite"])), out["boite"])
    k = int(7 * RATE)
    night[k : k + len(song)] += pan(speaker(unit(song)) * np.hanning(len(song)) * 0.16, 0.8)
    out["bourg"] = ring(night, s, 1.5)
    # a lamp that hums, water that drips, and something on wheels far down a corridor
    s = 12.0
    hums = sum(np.sin(2 * np.pi * 100 * m * T(s + 2)) / m**1.4 for m in (1, 2, 3, 5, 8)) * (
        1 + 0.25 * slow(s + 2, 3)
    )
    ward = unit(both(lambda: under(white(s + 2), 160, 2))) * 0.5 + 0.12 * unit(hums)[:, None]
    for a in np.cumsum(r.uniform(0.9, 2.3, 8)):
        d = 0.25
        n = pan(
            np.sin(phase(900 + 700 * np.exp(-T(d) * 40))) * np.exp(-T(d) * 26) * 0.3, r.uniform(-0.8, 0.8)
        )
        n, k = room(n, 0.9, 0.5), int(a * RATE)
        ward[k : k + len(n)] += n[: len(ward) - k]
    squeak = (
        np.sin(phase(1900 + 260 * np.sin(2 * np.pi * 1.1 * T(4))))
        * (0.5 + 0.5 * np.sin(2 * np.pi * 1.1 * T(4))) ** 6
    )
    k = int(6 * RATE)
    ward[k : k + int(4 * RATE)] += pan(
        squeak * np.hanning(int(4 * RATE)) * 0.05, np.linspace(-0.9, 0.9, int(4 * RATE))
    )
    out["clinique"] = ring(ward, s, 1.5)
    # leaves, paper that turns in the wind, and a choir with its mouths closed
    s = 14.0
    leaves = unit(both(lambda: band(white(s + 2), 900, 4200) * (1 + slow(s + 2, 0.5)) ** 2)) * 0.28
    choir = sum(np.sin(phase(np.full(int((s + 2) * RATE), f) * (1 + 0.004 * slow(s + 2, 4)))) * (1 + 0.7 * slow(s + 2, 0.25)) for f in (130.8, 155.6, 196, 207.7, 261.6))  # fmt: skip
    crownwind = (
        leaves
        + 0.2 * unit(under(choir, 700))[:, None]
        + 0.4 * unit(both(lambda: under(white(s + 2), 120, 2)))
    )
    for a in np.cumsum(r.uniform(0.5, 1.6, 12)):
        n = pan(band(white(0.12), 1500, 5000) * np.hanning(int(0.12 * RATE)), r.uniform(-0.9, 0.9)) * 0.14
        k = int(a * RATE)
        crownwind[k : k + len(n)] += n[: len(crownwind) - k]
    out["arbre"] = ring(crownwind, s, 1.5)
    # ------------------------------------------------------------------ the impostor (imposteur.py)
    tone = lambda f, s, fade=5.0: np.sin(phase(np.full(int(s * RATE), float(f)))) * np.exp(-fade * T(s) / s)
    pluck = lambda f, s=1.1: (tone(f, s, 6) + 0.5 * tone(2.01 * f, s, 9) + 0.22 * tone(3.02 * f, s, 13)) * np.minimum(1, T(s) * 400)  # fmt: skip
    swell = lambda f, s: hard(saw(np.full(int(s * RATE), float(f))) + saw(np.full(int(s * RATE), f * 1.007)), 1.5) * curve(s, (0, 0), (0.7, 1), (1, 0))  # fmt: skip
    # who one is: a koto that opens, or a low drum under a blade
    out["im_innocent"] = room(lay(2.4, *[(0.11 * k, pluck(f, 1.6), 0.6) for k, f in enumerate((293.7, 349.2, 440, 587.3, 698.5, 880))], (0, drum(90, 46, 0.8, 0.4, 0.004), 0.8)), 1.8, 0.35)  # fmt: skip
    edge = band(white(0.9), 3000, 9000) * curve(0.9, (0, 0), (0.06, 1), (1, 0)) + 0.5 * tone(3140, 0.9, 5) + 0.4 * tone(4410, 0.9, 6)  # fmt: skip
    out["im_imposteur"] = room(lay(2.8, (0, drum(80, 34, 1.4, 0.5, 0.004), 1), (0.45, drum(80, 34, 1.4, 0.5, 0.004), 1), (0.5, under(swell(55, 1.9), 700), 0.55), (0.9, unit(edge), 0.4)), 2, 0.35, 2600)  # fmt: skip
    # a blow: the blade, then the mask that breaks
    snap = band(white(0.35), 900, 5200) * np.exp(-T(0.35) * 26)
    out["im_coup"] = room(lay(1.4, (0, unit(edge), 0.8), (0.13, unit(snap), 1), (0.14, drum(120, 38, 0.8, 0.6, 0.003), 1), (0.24, unit(snap[: int(0.2 * RATE)]), 0.5)), 1.2, 0.25)  # fmt: skip
    # a body: three blows of a wooden clapper, faster and faster, over a chord that grates
    clap = unit(band(white(0.12), 700, 2600) * np.exp(-T(0.12) * 60) + 0.8 * np.sin(2 * np.pi * 1180 * T(0.12)) * np.exp(-T(0.12) * 45))  # fmt: skip
    grate = under(sum(saw(np.full(int(1.7 * RATE), f)) for f in (98, 103.8, 146.8, 155.6)), 1500) * curve(1.7, (0, 1), (0.3, 0.8), (1, 0))  # fmt: skip
    out["im_corps"] = room(lay(2.6, *[(a, clap, 1) for a in (0, 0.3, 0.5, 0.63, 0.72)], (0.78, unit(grate), 0.7), (0.78, drum(85, 36, 1.4, 0.5, 0.004), 1)), 1.8, 0.3)  # fmt: skip
    # the great bell of a temple calls the council
    out["im_gong"] = room(sum(tone(f, 3.6, k) * w for f, k, w in ((110, 4, 1), (219, 5, 0.7), (331, 6, 0.5), (468, 8, 0.35), (623, 10, 0.25), (884, 14, 0.18))) + 0.5 * np.pad(drum(140, 70, 0.4, 0.5, 0.003), (0, int(3.6 * RATE) - int(0.4 * RATE)))[: int(3.6 * RATE)], 2, 0.3)  # fmt: skip
    # the alarm: two notes, one second and a half, played again and again
    horn = lambda f, s: under(hard(saw(np.full(int(s * RATE), float(f))) + 0.6 * saw(np.full(int(s * RATE), f * 1.5)), 2), 1900) * curve(s, (0, 0), (0.05, 1), (0.85, 0.9), (1, 0))  # fmt: skip
    out["im_alarme"] = room(lay(1.5, (0, unit(horn(311, 0.55)), 0.9), (0.6, unit(horn(233, 0.7)), 0.9)), 0.7, 0.18)  # fmt: skip
    out["im_tache"] = room(lay(0.9, *[(0.075 * k, pluck(f, 0.8), 0.7) for k, f in enumerate((587.3, 880, 1174.7))]), 0.9, 0.25)  # fmt: skip
    slide = band(white(0.42), 300, 1900) * curve(0.42, (0, 0), (0.2, 1), (0.85, 0.7), (1, 0)) * (1 + 0.6 * np.sin(2 * np.pi * 34 * T(0.42)))  # fmt: skip
    out["im_passage"] = room(lay(0.75, (0, unit(slide), 0.8), (0.4, clap, 0.7)), 0.7, 0.2)
    out["im_vote"] = room(lay(0.4, (0, clap, 0.9), (0.05, pluck(880, 0.35), 0.35)), 0.5, 0.2)
    # somebody leaves for the moon: a wind that rises, a flute that goes with it
    s = 4.2
    rise = band(white(s), 400, 2600) * curve(s, (0, 0), (0.6, 0.8), (1, 0)) * (1 + 0.4 * slow(s, 2))
    pipe = np.sin(phase(curve(s, (0, 440), (0.35, 440), (0.5, 587), (0.75, 698), (1, 1174)) * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * T(s))))) * curve(s, (0, 0), (0.1, 0.7), (0.8, 0.8), (1, 0))  # fmt: skip
    out["im_exil"] = room(lay(s, (0, unit(rise), 0.6), (0, pipe, 0.5)), 2, 0.4)
    low, high = (
        signal.butter(2, f, kind, fs=RATE, output="sos") for f, kind in ((22, "high"), (14000, "low"))
    )
    return {k: signal.sosfilt(high, signal.sosfilt(low, v, axis=0), axis=0) for k, v in out.items()}


PUSH = {
    "cri1": 2.6,
    "cri2": 2.6,
    "cri3": 2.6,
    "archet": 2.4,
    "choc": 1.8,
    "os": 1.8,
    "rire3": 1.6,
}  # louder, not higher
LEVEL = {
    "cri1": 0.8,
    "cri2": 0.75,
    "cri3": 0.75,
    "friture": 0.6,
    "foret": 0.5,
    "route": 0.6,
    "terrier": 0.7,
    "boite": 0.6,
    "cri_loin": 0.6,
    "annonce": 0.6,
    "bourg": 0.5,
    "clinique": 0.5,
    "arbre": 0.5,
    "telephone": 0.6,
}


SOFT = {
    "bourg": 0.95,
    "clinique": 0.95,
    "arbre": 0.96,
}  # what is behind everything else can be packed tighter


def write(*wanted):
    """All of them, or only those named on the command line: a file that is not written again does not change."""
    import numpy as np
    import soundfile

    HOME.mkdir(exist_ok=True)
    total = 0
    for name, x in make().items():
        if wanted and name not in wanted:
            continue
        x = x / np.max(np.abs(x))
        if name in PUSH:
            x = np.tanh(x * PUSH[name]) / np.tanh(PUSH[name])
        x *= LEVEL.get(name, 0.93)
        if name not in LOOPS:
            n = int(0.03 * RATE)  # no click at the end
            tail = np.linspace(1, 0, n)
            x[-n:] = x[-n:] * (tail[:, None] if x.ndim == 2 else tail)
        path = HOME / f"{name}.ogg"
        with soundfile.SoundFile(
            path,
            "w",
            RATE,
            1 if x.ndim == 1 else 2,
            format="OGG",
            subtype="VORBIS",
            compression_level=SOFT.get(name, 0.75),
        ) as f:
            for k in range(0, len(x), 4096):  # one long write is too much for the encoder
                f.write(x[k : k + 4096])
        total += path.stat().st_size
        loud = 20 * np.log10(np.sqrt(np.mean(x**2)) + 1e-9)
        print(f"{name:10} {len(x) / RATE:5.1f} s {path.stat().st_size:7} bytes {loud:6.1f} dB")
    print("total", total)


if __name__ == "__main__":
    import sys

    write(*sys.argv[1:])
