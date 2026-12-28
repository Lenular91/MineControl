"""What only the founder can wear: a title that shines, wings of a phoenix, and a coronation (ADR 0084).

Worn with the scores of the profile (profil.py), under a number of their own, far from those that achievements
unlock. The score ``mj_titre`` of titres.py says who the founder is: it is checked when one of them is chosen, and
every second after that. Choosing one again takes it off.

Particles and sounds, and a crown made of ``block_display``: a root (``mj_pr_racine``) that follows the winner, and
its pieces (``mj_pr_or``). It goes with the last tick of the effect, or within a second if its owner left.
"""

import math

OWN = 99  # the number of each, in mj_honneur, mj_trainee and mj_effet
TITLE, TRAIL, EFFECT = "Shogun de Hanami", "Ailes du phénix", "Le couronnement"
ICONS = ("golden_helmet", "feather", "gold_block")
PLACES = ((5, 5), (5, 6), (5, 7))  # in the window of the rewards

SHINE = 3  # ticks of a picture of the title
BEAT, BEATS = 3, 16  # ticks of a picture of the wings, and how many
STEP, STEPS = 2, 59  # the same for the coronation: less than the six seconds that end the shortest game
LENGTH = STEP * STEPS
LANDS = 40  # the step when the crown stops

ROOT = "@e[type=item_display,tag=mj_pr_racine]"
PIECES = "@e[type=block_display,tag=mj_pr_or]"
CLEAR = (f"kill {PIECES}", f"kill {ROOT}")

mix = lambda a, b, t: tuple(p + (q - p) * t for p, q in zip(a, b, strict=True))
IVORY, GOLD, AMBER, CHERRY = (1.0, 0.95, 0.72), (1.0, 0.76, 0.25), (1.0, 0.5, 0.14), (1.0, 0.42, 0.66)


def dust(col, scale):
    return f"dust{{color:[{','.join(f'{c:.2f}' for c in col)}],scale:{scale:g}}}"


# ---------------------------------------------------------------------- the title
def shine():
    """The pictures of the title: gold, with cherry pink at both ends, and a light that runs over it."""
    last, out = len(TITLE) - 1, []
    for at in range(-3, last + 9):  # past the end: it rests a little
        letters = []
        for k, c in enumerate(TITLE):
            edge = abs(2 * k / last - 1) ** 2
            light = max(0, 1 - abs(k - at) / 3)
            # it breathes while the light is away, so that two pictures are never the same
            calm = 0.12 * (1 + math.sin(math.tau * (at + 3) / (last + 12)))
            col = mix(mix(mix(GOLD, CHERRY, 0.8 * edge), AMBER, calm), (1, 1, 1), light)
            letters.append({"text": c, "color": "#" + "".join(f"{round(255 * v):02x}" for v in col)})
        out.append(["", *letters])
    return out


# ---------------------------------------------------------------------- the trail
def wing(t):
    """One wing, open to the left of its owner. t: 0 to 1, where the beat is.
    -> (left, up, behind, colour, size)."""
    beat = math.sin(math.tau * t)
    fold, lift = math.radians(24 + 13 * beat), 0.16 * beat
    out = []

    def dot(u, v, col, size):  # u along the wing, v above the shoulder
        out.append((u * math.cos(fold), 1.3 + v + lift * u, 0.24 + u * math.sin(fold), col, size))

    arm = lambda s: (0.12 + 1.5 * s, 0.95 * math.sin(math.pi * 0.62 * s))  # up, then out
    for k in range(9):
        dot(*arm(k / 8), IVORY, 0.8)
    for k in range(7):  # feathers, the longest at the end of the arm
        s = 0.22 + 0.78 * k / 6
        x, y = arm(s)
        long, angle = 0.55 + 0.95 * s, math.radians(-96 + 62 * s**1.5)
        for j in range(1, 5):
            r = long * (j + 0.2) / 4.2
            col = mix(GOLD, AMBER, j / 2) if j < 3 else mix(AMBER, CHERRY, (j - 2) / 2)
            dot(x + r * math.cos(angle), y + r * math.sin(angle), col, 0.8 - 0.05 * j)
    return out


def wings(k):
    """As the founder, turned like them but level."""
    L = [
        f"particle {dust(col, size)} ^{side * x:.2f} ^{y:.2f} ^{-z:.2f} 0 0 0 0 1"
        for x, y, z, col, size in wing(k / BEATS)
        for side in (1, -1)
    ]
    if k % 4 == 0:  # embers fall from them
        side = 1 if k % 8 else -1
        L.append(f"particle flame ^{side * 1.1:g} ^1.5 ^-0.7 0.25 0.3 0.25 0.005 1")
    return L


def lotus(k):
    """A flower that opens under each step; k: its two shapes, one after the other."""
    turn = math.pi / 8 * k
    L = [f"particle {dust(IVORY, 0.9)} ~ ~0.06 ~ 0.05 0 0.05 0 2"]
    for a in range(8):
        x, z = math.cos(turn + math.tau * a / 8), math.sin(turn + math.tau * a / 8)
        L += [
            f"particle {dust(col, size)} ~{r * x:.2f} ~0.06 ~{r * z:.2f} 0 0 0 0 1"
            for r, col, size in ((0.28, GOLD, 0.8), (0.5, CHERRY, 1.0))
        ]
    return [*L, "particle cherry_leaves ~ ~0.7 ~ 0.4 0.4 0.4 0 2"]


# ---------------------------------------------------------------------- the crown
def crown():
    """« summon » of the root and its pieces: (block, size, distance to the middle, height, angle, tilt)."""
    R, pieces = 1.05, []
    for k in range(12):
        a = math.tau * k / 12
        wide = 2 * R * math.tan(math.pi / 12) + 0.03
        pieces += [
            ("gold_block", (wide, 0.42, 0.14), R, 0.21, a, 0),
            ("raw_gold_block", (wide + 0.05, 0.12, 0.24), R, 0.04, a, 0),
        ]
        tall = k % 2 == 0
        pieces.append(("gold_block", (0.2, 0.78 if tall else 0.42, 0.1), R, 0.75 if tall else 0.58, a, 0))
        if tall:  # a jewel on the band and one on the point
            pieces += [
                ("redstone_block", (0.2, 0.2, 0.08), R + 0.08, 0.24, a, 45),
                ("pink_concrete" if k % 4 else "diamond_block", (0.24, 0.24, 0.24), R, 1.26, a, 45),
            ]
    row = lambda values: "[" + ",".join(f"{v:.3f}f" for v in values) + "]"
    riders = []
    for block, size, far, high, a, tilt in pieces:
        # turned around the crown, then on itself like a diamond
        ha, ht = a / 2, math.radians(tilt) / 2
        q = (
            math.sin(ha) * math.sin(ht),
            math.sin(ha) * math.cos(ht),
            math.cos(ha) * math.sin(ht),
            math.cos(ha) * math.cos(ht),
        )
        half = _spin(q, tuple(s / 2 for s in size))
        middle = (far * math.sin(a), high, far * math.cos(a))
        riders.append(
            '{id:"minecraft:block_display",Tags:["mj_pr_or"],teleport_duration:3,brightness:{sky:15,block:15},'
            f'block_state:{{Name:"minecraft:{block}"}},transformation:{{left_rotation:{row(q)},'
            f"right_rotation:[0f,0f,0f,1f],translation:{row(m - h for m, h in zip(middle, half))},"
            f"scale:{row(size)}}}}}"
        )
    return (
        f"summon item_display ~ ~{_height(0):.2f} ~ "
        f'{{Tags:["mj_pr_racine"],teleport_duration:3,Passengers:[{",".join(riders)}]}}'
    )


def _spin(q, v):
    """v turned by the quaternion q."""
    x, y, z, w = q
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    t = tuple(2 * c for c in cross((x, y, z), v))
    return tuple(p + w * a + b for p, a, b in zip(v, t, cross((x, y, z), t)))


def _height(k):
    """Of the crown above the feet: it comes down fast, then slower, and floats."""
    left = max(0, 1 - k / LANDS)
    return 2.75 + 11 * left**2 + (0.06 * math.sin(0.5 * (k - LANDS)) if k > LANDS else 0)


# ---------------------------------------------------------------------- the coronation
def coronation(k):
    """Its lines at a step: a seal of gold on the ground, two dragons that climb, the crown, then the sky."""
    near = lambda what, volume, pitch: f"playsound {what} master @a[distance=..48] ~ ~ ~ {volume:g} {pitch:g}"
    around = lambda r, a: (r * math.cos(a), r * math.sin(a))
    L = []
    if k == 0:
        L += [*CLEAR, crown(), near("block.bell.resonate", 1.6, 0.7), near("block.bell.use", 1.6, 0.5)]
    else:
        turn = f"{(9 * k) % 360} 0"
        L += [
            f"execute as {ROOT} run tp @s ~ ~{_height(k):.2f} ~ {turn}",
            f"execute as {ROOT} on passengers run rotate @s {turn}",
        ]
    # the seal: a circle that closes, then a flower inside it
    if k < LANDS:
        for a in range(6):
            x, z = around(3.6, math.tau * (a + (k % 10) / 10) / 6)
            L.append(f"particle {dust(GOLD, 1.5)} ~{x:.2f} ~0.1 ~{z:.2f} 0.03 0 0.03 0 2")
        a = math.tau * k / LANDS
        for side in range(4):
            b = a + math.tau * side / 4
            x, z = around(3.2 * abs(math.cos(2.5 * b)), b)
            L.append(f"particle {dust(CHERRY, 1.3)} ~{x:.2f} ~0.1 ~{z:.2f} 0.03 0 0.03 0 2")
    # two dragons, one of gold and one of cherry blossom, their bodies behind their heads
    if 3 <= k < LANDS + 4:
        for side, col in ((0, GOLD), (math.pi, CHERRY)):
            for behind in range(7):
                t = max(0, k - 3 - 0.55 * behind)
                x, z = around(2.5 - 0.02 * t, 0.42 * t + side)
                y, size = 0.3 + 0.17 * t + 0.12 * math.sin(1.4 * t), 2.6 - 0.27 * behind
                L.append(
                    f"particle {dust(mix(col, IVORY, 0.5 if behind == 0 else 0), size)}"
                    f" ~{x:.2f} ~{y:.2f} ~{z:.2f} 0.07 0.07 0.07 0 {8 - behind}"
                )
                if behind == 0:
                    L.append(f"particle flame ~{x:.2f} ~{y:.2f} ~{z:.2f} 0.08 0.08 0.08 0.02 2")
    if k == 4:
        L += [near("entity.ender_dragon.growl", 0.7, 1.4), near("entity.ender_dragon.flap", 1, 0.7)]
    # a koto, on a scale of Japan, that climbs with them
    notes = (0, 1, 5, 7, 8, 12, 13, 17)
    if k < LANDS and k % 5 == 2:
        L.append(near("block.note_block.guitar", 1.4, round(2 ** ((notes[k // 5] - 10) / 12), 3)))
    if k == LANDS:  # it stops over the head
        L += [
            near("ui.toast.challenge_complete", 1.2, 1),
            near("block.bell.use", 1.6, 0.8),
            near("entity.lightning_bolt.thunder", 0.5, 1.5),
            "particle totem_of_undying ~ ~3.2 ~ 0.4 0.3 0.4 0.55 150",
            "particle firework ~ ~3.2 ~ 0 0 0 0.3 120",
        ]
    if LANDS <= k < LANDS + 10:  # eight columns of light
        for a in range(8):
            x, z = around(3.6, math.tau * a / 8)
            high = 0.7 * (k - LANDS + 1)
            L.append(f"particle {dust(IVORY, 1.6)} ~{x:.2f} ~{high:.2f} ~{z:.2f} 0.04 0.35 0.04 0 6")
            L.append(f"particle end_rod ~{x:.2f} ~{high:.2f} ~{z:.2f} 0.02 0.2 0.02 0.01 1")
    if k >= LANDS:
        L.append("particle cherry_leaves ~ ~6 ~ 4 0.8 4 0 16")
        x, z = around(1.15, 0.6 * k)
        L.append(f"particle {dust(IVORY, 1)} ~{x:.2f} ~{_height(k) + 1.25:.2f} ~{z:.2f} 0.05 0.05 0.05 0 3")
    sky = ((5, 8, 2), (-5, 9, 3), (3, 10, -5), (-4, 8, -4), (0, 12, 0))
    for n, (x, y, z) in enumerate(sky):
        at, start = f"~{x} ~{y} ~{z}", LANDS + 1 + 3 * n
        if k == start:
            L.append(near("entity.firework_rocket.launch", 1, 1))
        if k == start + 3:
            L += [
                f"particle firework {at} 0 0 0 0.26 110",
                f"particle {dust(GOLD, 2)} {at} 1.5 1.5 1.5 0 50",
                f"particle {dust(CHERRY, 2)} {at} 1.1 1.1 1.1 0 40",
                near("entity.firework_rocket.large_blast", 1.4, 1),
            ]
        if k == start + 6 and k < STEPS:
            L.append(near("entity.firework_rocket.twinkle", 1, 1))
    if k == STEPS - 1:
        L += [
            f"particle {dust(GOLD, 1.6)} ~ ~3.3 ~ 0.6 0.4 0.6 0 120",
            near("block.amethyst_block.chime", 1.4, 0.8),
            *CLEAR,
        ]
    return L


# ---------------------------------------------------------------------- the functions
def write(F, call, say, SNBT, moving):
    """F, call, say: those of the profile. -> the lines of its « seconde » and of the tick."""
    grey = lambda text: {"text": text, "color": "gray"}
    gold = lambda text: {"text": text, "color": "#ffd166", "bold": True}
    mine = "execute unless score @s mj_titre matches 1 run return run " + say(
        grey("Cette récompense est réservée au fondateur du serveur.")
    )
    glow = "playsound block.amethyst_block.chime master @s ~ ~ ~ 1 1.2"
    F(
        f"titre_{OWN}",
        mine,
        f"execute if score @s mj_honneur matches {OWN} run return run {call('titre_avant')}",
        "scoreboard players add @s mj_honneur 0",  # who has none yet has no score
        "scoreboard players operation @s mj_pr_avant = @s mj_honneur",
        f"scoreboard players set @s mj_honneur {OWN}",
        call("nom"),
        say(grey("Ton titre : "), gold(TITLE)),
        "playsound ui.toast.challenge_complete master @s ~ ~ ~ 0.7 1.2",
    )
    F(
        "titre_avant",
        "scoreboard players operation @s mj_honneur = @s mj_pr_avant",
        call("nom"),
        say(grey("Tu reprends ton titre d'avant.")),
    )
    for kind, score, words, off in (
        ("trainee", "mj_trainee", TRAIL, "Plus de traînée."),
        ("fete", "mj_effet", EFFECT, "Plus d'effet de victoire."),
    ):
        F(
            f"choisit_{kind}_{OWN}",
            mine,
            f"execute store success score #pr_a mj_n if score @s {score} matches {OWN}",
            f"scoreboard players set @s {score} {OWN}",
            f"execute if score #pr_a mj_n matches 1 run scoreboard players set @s {score} 0",
            "execute if score #pr_a mj_n matches 1 run return run " + say(grey(off)),
            say(grey("Ta traînée : " if kind == "trainee" else "Ton effet de victoire : "), gold(words)),
            glow,
            *([call("fete")] if kind == "fete" else []),
        )
    F(
        "destitue",
        f"execute if score @s mj_honneur matches {OWN} run scoreboard players operation @s mj_honneur = @s mj_pr_avant",
        f"execute if score @s mj_trainee matches {OWN} run scoreboard players set @s mj_trainee 0",
        f"execute if score @s mj_effet matches {OWN} run scoreboard players set @s mj_effet 0",
        call("nom"),
    )

    pictures = shine()
    for k, text in enumerate(pictures):
        F(f"eclat_{k}", "scoreboard players display numberformat @s mj_nom fixed " + SNBT(text))
    clock = lambda every, count: [
        "execute store result score #pr_h mj_n run time query gametime",
        f"scoreboard players set #pr_b mj_n {every * count}",
        "scoreboard players operation #pr_h mj_n %= #pr_b mj_n",
    ]
    F(
        "eclat",
        *clock(SHINE, len(pictures)),
        *[
            f"execute if score #pr_h mj_n matches {SHINE * k} run return run {call(f'eclat_{k}')}"
            for k in range(len(pictures))
        ],
    )
    for k in range(BEATS):
        F(f"aile_{k}", *wings(k))
    for k in (0, 1):
        F(f"lotus_{k}", *lotus(k))
    F(
        "ailes",  # seen at rest too, unlike the other trails
        *clock(BEAT, BEATS),
        *[
            f"execute if score #pr_h mj_n matches {at} if {moving} if predicate"
            f' {{condition:"entity_properties",entity:"this",predicate:{{flags:{{is_on_ground:true}}}}}}'
            f" run {call(f'lotus_{at // 6 % 2}')}"
            for at in range(0, BEAT * BEATS, 6)
        ],
        *[
            # at rest, one picture out of two is enough: each dot is a message to every player around
            f"execute if score #pr_h mj_n matches {BEAT * k} {f'if {moving} ' if k % 2 else ''}rotated ~ 0"
            f" run return run {call(f'aile_{k}')}"
            for k in range(BEATS)
        ],
    )
    for k in range(STEPS):
        F(f"sacre_{k}", *coronation(k))
    F(
        "sacre",
        *[
            f"execute if score @s mj_pr_fete matches {LENGTH - 1 - STEP * k} run return run {call(f'sacre_{k}')}"
            for k in range(STEPS)
        ],
    )
    return dict(
        second=[
            *[
                f"execute as @a[scores={{{score}={OWN}}}] unless score @s mj_titre matches 1 run {call('destitue')}"
                for score in ("mj_honneur", "mj_trainee", "mj_effet")
            ],
            *[
                f"execute unless entity @a[scores={{mj_effet={OWN},mj_pr_fete=1..}}] run {line}"
                for line in CLEAR
            ],
        ],
        tick=[f"execute as @a[scores={{mj_honneur={OWN}}}] run {call('eclat')}"],
    )
