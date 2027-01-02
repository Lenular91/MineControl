"""What only the founder can wear: a title that shines, wings of a phoenix, and a coronation (ADR 0084).

Worn with the scores of the profile (profil.py), under a number of their own, far from those that achievements
unlock. The score ``mj_titre`` of titres.py says who the founder is: it is checked when one of them is chosen, and
every second after that. Choosing one again takes it off.

The wings are a model that their owner wears (ailes.py). The coronation: particles and sounds, a crown that
comes down on the winner and two dragons that climb around them, then leave for the sky (sacre.py). All the models
carry the tag ``mj_pr_sacre``: they go with the last tick of the effect, or within a second if its owner left.
"""

import math

from lobby import ailes, sacre
from rendu import pieces

OWN = 99  # the number of each, in mj_honneur, mj_trainee and mj_effet
TITLE, TRAIL, EFFECT = "Shogun de Hanami", "Ailes du phénix", "Le couronnement"
ART = (lambda: pieces.relief("lingot", 1), lambda: pieces.relief("aile", 1), lambda: pieces.image("icones/couronne"))
PLACES = ((4, 5), (4, 6), (4, 7))  # in the window of the rewards

SHINE = 3  # ticks of a picture of the title
STEP, STEPS = (
    2,
    59,
)  # ticks of a step of the coronation, and how many: less than the six seconds that end the shortest game
LENGTH = STEP * STEPS
LANDS = 40  # the step when the crown stops

LEAVES = 45  # the step when the dragons go back to the sky
SHOWN = "mj_pr_sacre"
ROOT = "@e[type=item_display,tag=mj_pr_racine]"
DRAGONS = (
    ("or", "mj_pr_dragon_or", 0),
    ("rose", "mj_pr_dragon_rose", math.pi),
)  # coat, tag, where they start
CLEAR = f"kill @e[type=item_display,tag={SHOWN}]"
MINE = "custom_data~{mj_ailes:1b}"
HELD = f"armor.head *[{MINE}]"
WINGS = (
    f'paper[item_model="minijeux:ailes",custom_name={{text:"{TRAIL}",italic:false,color:"gold"}},custom_data={{mj_ailes:1b}},'
    "enchantments={binding_curse:1},enchantment_glint_override=false,"
    'tooltip_display={hidden_components:["enchantments"]}]'
)
_shown = lambda name: (
    f'{{type:"minecraft:score",target:{{type:"minecraft:fixed",name:"#{name}"}},score:"mj_n"}}'
)
SHOW = (
    '{function:"minecraft:set_custom_model_data",floats:{mode:"replace_all",values:['
    + ",".join(map(_shown, ("pr_ouvre", "pr_tete", "pr_bat")))
    + "]}}"
)
RUNS = 26  # hundredths of a block in a tick: from there on they run
TURN, TICKS = 720, (48, 30, 18)  # a beat, and how long it takes at rest, walking and running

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


# ---------------------------------------------------------------------- the coronation
def _height(k):
    """Of the crown above the feet: it comes down fast, then slower, and floats."""
    left = max(0, 1 - k / LANDS)
    return 2.75 + 11 * left**2 + (0.06 * math.sin(0.5 * (k - LANDS)) if k > LANDS else 0)


def _flight(k):
    """How far the dragons have turned around the winner, and how high their heads are."""
    t, rest, away = k - 2, 26, LEAVES - 2
    turn = 0.4 * min(t, rest) + 0.27 * max(0, min(t, away) - rest) + 0.42 * max(0, t - away)
    # out of the ground, along their own path; then around the crown; then straight up
    high = 0.4 * sacre.SLOPE * min(t, rest) - 1 + 0.12 * math.sin(0.4 * max(0, t - rest))
    return turn, high + 0.12 * max(0, t - away) ** 2


def _degrees(angle):
    return (math.degrees(angle) + 180) % 360 - 180


def coronation(k, call):
    """Its lines at a step: a seal of gold on the ground, two dragons that climb, the crown, then the sky."""
    near = lambda what, volume, pitch: f"playsound {what} master @a[distance=..48] ~ ~ ~ {volume:g} {pitch:g}"
    around = lambda r, a: (r * math.cos(a), r * math.sin(a))
    L = []
    if k == 0:
        L += [
            CLEAR,
            f"summon item_display ~ ~{_height(0):.2f} ~ " + sacre.crown_nbt(SHOWN, "mj_pr_racine"),
            near("block.bell.resonate", 1.6, 0.7),
            near("block.bell.use", 1.6, 0.5),
        ]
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
    # two dragons, one of gold and one of cherry blossom, that come out of the seal
    if k >= 2:
        turn, high = _flight(k)
        for coat, tag, side in DRAGONS:
            yaw = f"{_degrees(turn + side):.1f}"
            if k == 2:
                L.append(f"summon item_display ~ ~{high:.2f} ~ " + sacre.dragon_nbt(coat, SHOWN, tag, yaw))
            else:
                L += [
                    f"execute as @e[type=item_display,tag={SHOWN},tag={tag}] run tp @s ~ ~{high:.2f} ~ {yaw} 0",
                    f"execute as @e[type=item_display,tag={SHOWN},tag={tag}] on passengers run rotate @s {yaw} 0",
                ]
            x, z = around(sacre.FAR, turn + side)  # its breath
            if high > 0:
                breath = dust(GOLD, 1.4) if coat == "or" else "cherry_leaves"
                L.append(
                    f"particle {breath} ~{x:.2f} ~{high:.2f} ~{z:.2f} 0.25 0.25 0.25 0 {3 if coat == 'or' else 1}"
                )
            if k > LEAVES:
                L.append(f"particle end_rod ~{x:.2f} ~{high - 1:.2f} ~{z:.2f} 0.1 0.6 0.1 0.01 4")
        L.append(f"execute as @e[type=item_display,tag=mj_pr_dragon] run {call(f'onde_{k % sacre.FRAMES}')}")
    if k in (3, LEAVES):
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
            f"particle firework ~ ~{_flight(k)[1]:.1f} ~ 0.6 0.6 0.6 0.35 160",
            CLEAR,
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
    F(
        "ailes",  # as the founder, in the lobby: a model worn on the head, that the game draws on their back (ailes.py)
        "tag @s add mj_pr_ailes",
        "tag @s add mj_pr_vole",
        f"execute unless items entity @s armor.head * run item replace entity @s armor.head with {WINGS}",
        f"execute unless items entity @s {HELD} run return 0",
        # as the creatures do (sculpture.py): at rest 0, walking 1, running or in the air 2
        *[
            line
            for axis, k in (("x", 0), ("z", 2))
            for line in (
                f"execute store result score #pr_n mj_n run data get entity @s Pos[{k}] 100",
                f"scoreboard players operation #pr_{axis}d mj_n = #pr_n mj_n",
                f"scoreboard players operation #pr_{axis}d mj_n -= #pr_{axis} mj_n",
                f"execute if score #pr_{axis}d mj_n matches ..-1 run scoreboard players operation #pr_{axis}d mj_n *= #-1 mj_n",
                f"scoreboard players operation #pr_{axis} mj_n = #pr_n mj_n",
            )
        ],
        "scoreboard players operation #pr_xd mj_n > #pr_zd mj_n",
        "execute if score #pr_marche mj_n matches 1.. run scoreboard players remove #pr_marche mj_n 1",
        "execute if score #pr_xd mj_n matches 1.. run scoreboard players set #pr_marche mj_n 6",
        "scoreboard players set #pr_a mj_n 0",
        "execute if score #pr_marche mj_n matches 1.. run scoreboard players set #pr_a mj_n 1",
        f"execute if score #pr_xd mj_n matches {RUNS}.. run scoreboard players set #pr_a mj_n 2",
        'execute unless predicate {condition:"entity_properties",entity:"this",predicate:{flags:{is_on_ground:true}}}'
        " run scoreboard players set #pr_a mj_n 2",
        # the moment of the beat: faster when they move
        *[
            f"execute if score #pr_a mj_n matches {k} run scoreboard players add #pr_t mj_n {TURN // ticks}"
            for k, ticks in enumerate(TICKS)
        ],
        f"execute if score #pr_t mj_n matches {TURN}.. run scoreboard players remove #pr_t mj_n {TURN}",
        "scoreboard players operation #pr_bat mj_n = #pr_t mj_n",
        f"scoreboard players set #pr_b mj_n {TURN // ailes.BEATS}",
        "scoreboard players operation #pr_bat mj_n /= #pr_b mj_n",
        # they open and close little by little
        f"scoreboard players set #pr_b mj_n {(ailes.OPENS - 1) // 2}",
        "scoreboard players operation #pr_a mj_n *= #pr_b mj_n",
        "scoreboard players operation #pr_b mj_n = #pr_ouvre mj_n",
        "execute if score #pr_b mj_n < #pr_a mj_n run scoreboard players add #pr_ouvre mj_n 1",
        "execute if score #pr_b mj_n > #pr_a mj_n run scoreboard players remove #pr_ouvre mj_n 1",
        # where the head looks, that they do not follow
        "execute store result score #pr_tete mj_n run data get entity @s Rotation[1]",
        f"scoreboard players add #pr_tete mj_n {90 + ailes.LOOK // 2}",
        f"scoreboard players set #pr_b mj_n {ailes.LOOK}",
        "scoreboard players operation #pr_tete mj_n /= #pr_b mj_n",
        f"item modify entity @s armor.head {SHOW}",
        *clock(2, 3),
        f"execute if score #pr_h mj_n matches 0 if {moving} run particle"
        " tinted_leaves{color:[1.0,0.72,0.2,1.0]} ~ ~1 ~ 0.6 0.5 0.6 0 1",
        f"execute if score #pr_h mj_n matches 3 if {moving} run particle cherry_leaves ~ ~1 ~ 0.6 0.5 0.6 0 1",
    )
    F(
        "replie",
        "tag @s remove mj_pr_ailes",
        f"execute if items entity @s {HELD} run item replace entity @s armor.head with air",
    )
    for k in range(STEPS):
        F(f"sacre_{k}", *coronation(k, call))
    for k in range(sacre.FRAMES):
        F(f"onde_{k}", *sacre.sways(k))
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
            f"execute unless entity @a[scores={{mj_effet={OWN},mj_pr_fete=1..}}] run {CLEAR}",
            # thrown away, or put in a pocket
            f"clear @a[tag=!mj_pr_ailes] *[{MINE}]",
            f"execute as @e[type=item] if items entity @s contents *[{MINE}] run kill @s",
            "kill @e[type=item_display,tag=mj_pr_aile]",  # they were entities until revision 39
        ],
        tick=[
            f"execute as @a[scores={{mj_honneur={OWN}}}] run {call('eclat')}",
            # after the trails: those who do not wear them any more
            f"execute as @a[tag=mj_pr_ailes,tag=!mj_pr_vole] run {call('replie')}",
            "tag @a remove mj_pr_vole",
        ],
        load=[
            f"scoreboard players set #{name} mj_n 0"
            for name in ("pr_t", "pr_ouvre", "pr_marche", "pr_x", "pr_z")
        ],
    )
