"""The elytra race: what it adds to the rules of a race (« race » in build.py), through the rings of vallee.py and
dragon.py.

Everybody wears wings that nothing breaks. The game itself flies the player: the only way to give them speed is an
enchantment, so the wings have one that pushes when a score asks for it. A ring gives nothing, a golden one speed,
a wind carries up to the height of the next ring and no further, wherever one looks. Who lands, falls in the water, misses a ring or crouches comes back to the last
ring, their wings still open when they were. What a ring does, and the flight, are those that plane.py simulates.
"""

import math

from outils.dessin.plane import (
    AHEAD,
    BACK,
    CALM,
    DEEP,
    HOLD,
    HOLE,
    LAUNCH,
    NEAR,
    PUSH,
    RISE,
    STILL,
    TALL,
    missed,
)
from outils.regles import manches

CROUCH = "predicate minijeux:el_accroupi"  # the key: who glides never has the pose
# What « mj_el_elan » asks for; from 30 on, a push upwards, from 40 on downwards: one value for each slope of the look
FORWARD, GOLD, AGAIN, WIND, OVER, NOTHING, UP, DOWN = 1, 2, 3, 4, 5, 6, 30, 40
# The push for who comes back to a ring
GATE = {None: AGAIN, "or": AGAIN, "vent": AGAIN, "cime": OVER, "puits": NOTHING}
SLOPES = ((-90, -64), (-64, -40), (-40, 40), (40, 64), (64, 90))
COLOURS = (0xFFB7D5, 0x8FE0FF, 0xFFD65C, 0xB9F28A, 0xC9A6FF, 0xFF8A7A, 0xF6F2FF, 0x5FE3C0)
FLAG = lambda **f: (
    'predicate {condition:"entity_properties",entity:"this",predicate:{flags:{'
    + ",".join(f"{k}:{'true' if v else 'false'}" for k, v in f.items())
    + "}}}"
)
SPARK = "dust{color:[1.0,0.84,0.36],scale:3.2}"
AIR = "dust{color:[0.55,0.93,1.0],scale:3.2}"


FOLDS = True  # who stops racing, to watch or to leave, folds their wings first (course.py)


def players(g):
    return f"@a[tag=mj_vivant_{g['id']},tag=!mj_arrive]"


def load(g):
    return [
        *(
            f"scoreboard objectives add {k} dummy"
            for k in (f"mj_el_{k}" for k in ("elan", "pret", "num", "haut", "vite", "la", "sol"))
        ),
        *manches.counters(g["id"], len(g["rings"])),
        f"scoreboard players set #plumes mj_n {len(COLOURS)}",
        "scoreboard players set #2 mj_n 2",
    ]


def ready(g):
    """At the start of a race: nobody at any ring yet, and one push for the first flight."""
    i = g["id"]
    return [
        f"scoreboard players set #{i}_num mj_n 0",
        f"execute as {players(g)} run function minijeux:{i}/numero",
        f"scoreboard players reset * mj_passe_{i}",
    ]


def tick(g):
    i, on = g["id"], players(g)
    t = f"score #{i}_t mj_n matches"
    return [
        f"execute if {t} 60 as {on} at @s run function minijeux:{i}/ailes",
        f"execute if {t} 61.. as {on} at @s run function minijeux:{i}/joueur",
        f"scoreboard players operation #el_pair mj_n = #{i}_t mj_n",
        "scoreboard players operation #el_pair mj_n %= #2 mj_n",
        f"scoreboard players operation #el_tour mj_n = #{i}_t mj_n",
        "scoreboard players operation #el_tour mj_n %= #5 mj_n",
        f"execute if score #el_tour mj_n matches 0 as {on} at @s run function minijeux:{i}/guide",
        *([f"function minijeux:{i}/orage"] if g.get("storm") else []),
    ]


def effects():
    """The pushes: requirement -> impulse. A look that rises or falls bends « up »: one push for each slope."""

    def push(ask, along, scale, much):
        return {
            "requirements": {
                "condition": "minecraft:entity_scores",
                "entity": "this",
                "scores": {"mj_el_elan": ask},
            },
            "effect": {
                "type": "minecraft:apply_impulse",
                "direction": along,
                "coordinate_scale": scale,
                "magnitude": round(much, 3),
            },
        }

    ahead, up, all_, flat, high = (
        [0.0, 0.0, 1.0],
        [0.0, 1.0, 0.0],
        [1.0] * 3,
        [1.0, 0.0, 1.0],
        [0.0, 1.0, 0.0],
    )
    out = [push(FORWARD, ahead, all_, LAUNCH), push(GOLD, ahead, all_, PUSH), push(AGAIN, ahead, all_, BACK)]
    out += [push(WIND, ahead, flat, AHEAD["vent"]), push(OVER, ahead, flat, AHEAD["cime"])]
    for k, (low, top) in enumerate(SLOPES):
        middle = math.radians((abs(low) + abs(top)) / 2 if low * top > 0 else 25)
        for ask, much in ((UP + k, RISE), (DOWN + k, -HOLD)):
            if abs(low + top) > 130:  # straight up or down: along the look
                out.append(push(ask, ahead, high, -math.copysign(1, low + top) * much / math.sin(middle)))
            else:
                out.append(push(ask, up, high, much / math.cos(middle)))
    return out


def carry(ring):
    """The wind of a ring: how high it carries, and how fast (for two ticks); none ends the wind before."""
    if not ring["lift"]:
        return ["scoreboard players set @s mj_el_haut 0"]
    high, fast = ring["lift"]
    return [
        f"scoreboard players set @s mj_el_haut {round(high * 100)}",
        f"scoreboard players set @s mj_el_vite {round(fast * 200)}",
        "scoreboard players set @s mj_el_la 99999",  # not measured yet: pushed at once
    ]


def shared(kit):
    """The enchantment of the wings, and what a kind of ring shows and does: the same on every map."""
    F = lambda name, *lines: kit.write(f"elytre/{name}", *lines)
    for kind in (None, "vent", *STILL):
        spark = AIR if kind else SPARK
        F(
            f"guide_{kind or 'or'}",
            *(
                "particle {} ^{:.2f} ^{:.2f} ^{:.2f} 0 0 0 0 1 force @s".format(spark, *c)
                for c in circle(kind)
            ),
        )
    F(
        "or",
        f"scoreboard players set @s mj_el_elan {GOLD}",
        "playsound entity.firework_rocket.launch master @s ~ ~ ~ 1 1.3",
        "particle firework ~ ~ ~ 0.6 0.6 0.6 0.1 25",
    )
    F("vent", f"scoreboard players set @s mj_el_elan {WIND}", *breeze("jump", 1.2))
    cost = {"base": 1, "per_level_above_first": 1}
    kit.data(
        "predicate/el_accroupi.json",
        {
            "condition": "minecraft:entity_properties",
            "entity": "this",
            "predicate": {"type_specific": {"type": "minecraft:player", "input": {"sneak": True}}},
        },
    )
    kit.data(
        "enchantment/elan.json",
        {
            "description": {"text": "Élan"},
            "supported_items": "minecraft:elytra",
            "weight": 1,
            "max_level": 1,
            "min_cost": cost,
            "max_cost": cost,
            "anvil_cost": 1,
            "slots": ["chest"],
            "effects": {"minecraft:tick": effects()},
        },
    )


def wings(colour):
    return (
        'elytra[custom_name={text:"Ailes de papier",color:"#ff9ecf",italic:false},unbreakable={},'
        'equippable={slot:"chest",asset_id:"minijeux:aile",swappable:false,equip_sound:"minecraft:item.armor.equip_elytra"},'
        f'dyed_color={colour},enchantments={{"minijeux:elan":1,"minecraft:binding_curse":1}},'
        "enchantment_glint_override=false,tooltip_display={hidden_components:[unbreakable,dyed_color,enchantments]}]"
    )


def circle(kind):
    """Points around the inside of a ring, from its middle: to its side, upwards, forwards."""
    for k in range(14):
        t = k * math.tau / 14
        side, up = (HOLE - 0.6) * math.cos(t), (HOLE - 0.6) * math.sin(t)
        yield {"cime": (side, -5.5, up), "puits": (side, k - 6, up)}.get(kind, (side, up, 0))


def breeze(sound, high):
    return [f"playsound entity.breeze.{sound} master @s ~ ~ ~ 1 {high}", "particle gust ~ ~ ~ 1 1 1 0 4"]


def rules(g, F, *, dim, SC, SNBT, bar, clock, miss):
    i, rings, n = g["id"], g["rings"], len(g["rings"])
    call = lambda name: f"function minijeux:{i}/{name}"
    title = lambda big, small, colour, stay=30: [
        f"title @s times 2 {stay} 8",
        "title @s subtitle " + SNBT(small),
        "title @s title " + SNBT({"text": SC(big), "color": colour, "bold": True}),
    ]
    here = lambda k: f"execute if score #g mj_n matches {k} "
    slopes = lambda ask: [
        f"execute if entity @s[x_rotation={low}..{top}] run scoreboard players set @s mj_el_elan {ask + s}"
        for s, (low, top) in enumerate(SLOPES)
    ]
    F(
        "numero",
        f"scoreboard players add #{i}_num mj_n 1",
        f"scoreboard players operation @s mj_el_num = #{i}_num mj_n",
        "scoreboard players operation @s mj_el_num %= #plumes mj_n",
        "scoreboard players set @s mj_el_elan 0",
        "scoreboard players set @s mj_el_haut 0",
        "scoreboard players set @s mj_el_pret 1",
    )
    F(
        "ailes",
        *(
            f"execute if score @s mj_el_num matches {k} run item replace entity @s armor.chest with {wings(c)}"
            for k, c in enumerate(COLOURS)
        ),
        "effect give @s resistance infinite 4 true",
        "effect give @s fire_resistance infinite 0 true",
        "playsound item.armor.equip_elytra master @s ~ ~ ~ 1 1",
        "tellraw @s "
        + SNBT(
            [
                "",
                {"text": "◆ ", "color": "#ff9ecf"},
                {"text": "Élance-toi, puis appuie sur ", "color": "gray"},
                {"keybind": "key.jump", "color": "#ffd65c"},
                {"text": " dans le vide pour ouvrir tes ailes.", "color": "gray"},
            ]
        ),
    )
    x, half = g["x"], g["half"]
    F(
        "joueur",
        "scoreboard players set @s mj_el_elan 0",  # a push lasts one tick
        f"execute if entity @s[y=-64,dy={g['low'] + 64}] run return run {call('retour')}",
        f"execute unless {FLAG(is_fall_flying=True)} run return run {call('ferme')}",
        # crouching holds them at the ring they came back to
        f"execute if score @s mj_el_pret matches 1.. if {CROUCH} run return 0",
        f"execute if score @s mj_el_pret matches 1.. run {call('ouvre')}",
        f"execute if {CROUCH} run return run {call('retour')}",
        f"execute unless entity @s[x={x - half - 12},y=-64,z={-half - 12},dx={2 * half + 24},dy=500,dz={2 * half + 24}]"
        f" run return run {call('retour')}",
        "execute if score #el_pair mj_n matches 0 if score @s mj_el_haut matches 1.. if score @s mj_el_elan"
        f" matches 0 run {call('porte')}",
        "scoreboard players operation #g mj_n = @s mj_etape",
        f"scoreboard players operation #g mj_n %= #portes_{i} mj_n",
        *(here(k) + f"run return run {call(f'vers_{k}')}" for k in range(n)),
    )
    F(  # wings closed: on the terrace before the first flight, waiting in the air, or down
        "ferme",
        f"execute if score @s mj_etape matches 0 if score @s mj_el_pret matches 1.. unless entity"
        f" @s[y=-64,dy={g['terrace'] - 6 + 64}] run return 0",
        *(f"execute if block ~ ~ ~ {wet} run return run {call('retour')}" for wet in ("water", "lava")),
        # a teleport leaves them "on the ground" until their game has answered it: one second for that, or a slow
        # connection would be brought back at each tick and never open its wings again
        f"execute unless {FLAG(is_on_ground=True)} run scoreboard players set @s mj_el_sol 0",
        f"execute if {FLAG(is_on_ground=True)} run scoreboard players add @s mj_el_sol 1",
        f"execute if {FLAG(is_on_ground=True)} if score @s mj_el_pret matches 1.. if score @s mj_el_sol matches ..19"
        " run return 0",
        f"execute if {FLAG(is_on_ground=True)} run return run {call('retour')}",
    )
    F(
        "ouvre",
        "effect clear @s slow_falling",
        "scoreboard players operation @s mj_el_elan = @s mj_el_pret",
        "scoreboard players set @s mj_el_pret 0",
        "playsound item.elytra.flying master @s ~ ~ ~ 0.3 1.6",
    )
    F(  # carried by a wind: up to the height of the next ring, never faster than it says, and kept from going higher
        "porte",
        "execute store result score #y mj_n run data get entity @s Pos[1] 100",
        "scoreboard players operation #vy mj_n = #y mj_n",
        "scoreboard players operation #vy mj_n -= @s mj_el_la",
        "scoreboard players operation @s mj_el_la = #y mj_n",
        f"execute if score #y mj_n >= @s mj_el_haut run return run {call('retient')}",
        "execute if score #vy mj_n >= @s mj_el_vite run return 0",
        *slopes(UP),
        "particle gust ~ ~ ~ 0.6 0.4 0.6 0 1",
    )
    F(
        "retient",
        f"execute unless score #vy mj_n matches {round(CALM * 200)}.. run return 0",
        *slopes(DOWN),
    )
    F(  # to the middle of the shaft, away from its walls; a teleport to a place written in full stops them
        "fige",
        f"data modify storage {manches.HOLD} p.y set from entity @s Pos[1]",
        f"{call('fixe')} with storage {manches.HOLD} p",
    )
    F("fixe", "$tp @s $(x) $(y) $(z)")
    # ------------------------------------------------------------------ each ring
    for k, r in enumerate(rings):
        kind = r["kind"]
        at = lambda c: "positioned {:.2f} {:.2f} {:.2f}".format(*c)
        near = DEEP if kind == "puits" else NEAR
        off = missed(r)
        # the body is measured at its feet, the ring at the eyes of who flies: nearly the same, lying down
        F(
            f"vers_{k}",
            f"execute {at((r['x'], r['y'], r['z']))} if entity @s[distance=..{near:.1f}] run return run {call(f'passe_{k}')}",
            *(
                [
                    f"execute if entity @s[y={off[0][1] - TALL:.0f},dy={2 * TALL}] positioned {off[0][0]:.2f} ~ {off[0][2]:.2f}"
                    f" if entity @s[distance=..{off[1]}] run return run {call('manque')}"
                ]
                if off
                else []
            ),
        )
        F(
            f"passe_{k}",
            *carry(r),
            *(
                [
                    f"data modify storage {manches.HOLD} p set value {{x: {r['x']:.2f}d, z: {r['z']:.2f}d}}",
                    call("fige"),
                ]
                if kind in STILL
                else []
            ),
            # in a shaft one looks anywhere: turned to the way out, for the push goes where one looks
            *([f"rotate @s {r['yaw']:.1f} -10"] if kind == "cime" else []),
            *(
                {
                    None: [],
                    "or": ["function minijeux:elytre/or"],
                    "vent": ["function minijeux:elytre/vent"],
                    "cime": [f"scoreboard players set @s mj_el_elan {OVER}", *breeze("jump", 1.2)],
                    "puits": breeze("wind_burst", 0.8),
                }[kind]
            ),
            call("passe"),
        )
        F(
            f"retour_{k}",
            f"tp @s {r['x']:.2f} {r['y'] - 0.5:.2f} {r['z']:.2f} {r['yaw']:.1f} 0",
            *(carry(r) if r["lift"] else []),
            f"scoreboard players set @s mj_el_pret {GATE[kind]}",
        )
    F(
        "guide",
        "scoreboard players operation #g mj_n = @s mj_etape",
        f"scoreboard players operation #g mj_n %= #portes_{i} mj_n",
        *(
            here(k)
            + "positioned {:.2f} {:.2f} {:.2f} rotated {:.1f} 0 run return run ".format(
                r["x"], r["y"], r["z"], r["yaw"]
            )
            + f"function minijeux:elytre/guide_{'or' if r['kind'] in (None, 'or') else r['kind']}"
            for k, r in enumerate(rings)
        ),
    )
    F(
        "manque",
        *title("anneau manqué !", {"text": "tu repars au précédent", "color": "white"}, "#ff7a7a", 22),
        call("retour"),
    )
    sx, sy, sz, *turn = g["starts"][0]
    F(
        "retour",
        miss,
        "scoreboard players set @s mj_el_haut 0",
        "scoreboard players set @s mj_el_sol 0",
        "effect give @s slow_falling 30 0 true",
        "playsound entity.breeze.slide master @s ~ ~ ~ 0.8 1.2",
        f"execute unless {FLAG(is_fall_flying=True)} run "
        + "title @s actionbar "
        + SNBT(
            [
                {"text": "Appuie sur ", "color": "white"},
                {"keybind": "key.jump", "color": "#ffd65c"},
                {"text": " pour rouvrir tes ailes", "color": "white"},
            ]
        ),
        "execute if score @s mj_etape matches 0 run return run " + call("retour_depart"),
        "scoreboard players operation #g mj_n = @s mj_etape",
        "scoreboard players remove #g mj_n 1",
        f"scoreboard players operation #g mj_n %= #portes_{i} mj_n",
        *(here(k) + f"run return run {call(f'retour_{k}')}" for k in range(n)),
    )
    F(
        "retour_depart",
        f"tp @s {sx + 0.5} {sy} {sz + 0.5} {turn[0]} 0",
        "scoreboard players set @s mj_el_pret 1",
    )
    F(
        "range",
        "item replace entity @s armor.chest with air",
        *(f"effect clear @s {e}" for e in ("resistance", "fire_resistance", "slow_falling")),
    )
    F(
        "sort",
        call("range"),
        *(
            f"scoreboard players reset @s mj_el_{k}"
            for k in ("elan", "pret", "num", "haut", "vite", "la", "sol")
        ),
    )
    if g.get("storm"):  # far from everybody, over the water: a flash and a rumble
        F(
            "orage",
            "execute store result score #el_foudre mj_n run random value 1..260",
            *(
                f"execute if score #el_foudre mj_n matches {k} in {dim} run summon lightning_bolt {a} {b} {c}"
                for k, (a, b, c) in enumerate(g["storm"], 1)
            ),
        )
    manches.laps_of(g, F, n, SC=SC, SNBT=SNBT, bar=bar, clock=clock)


# ---------------------------------------------------------------------- the wings, for the pack
def feathers():
    """Folded paper and feathers, nearly white: each player's colour goes over it. The layout of the game, twice as
    large: the front and the back of a wing, 20 by 40 pixels, then its edges."""
    from PIL import Image

    im = Image.new("RGBA", (128, 64), (0, 0, 0, 0))
    px = im.load()

    def wing(x0, y0, mirror):
        for y in range(40):
            for x in range(20):
                u = 19 - x if mirror else x  # 0: along the back, 19: the leading edge
                end = 39 - round(((19 - u) / 19) ** 1.6 * 9) - (0, 1, 3, 1)[(u // 1) % 4]
                if y > end:
                    continue
                row = (y + (u % 6) // 2) // 6
                light = 250 - 9 * row + (8 if (y + (u % 6) // 2) % 6 < 2 else 0)
                if u % 6 == 0 and y > 8:
                    light -= 34  # between two feathers
                if (y + (u % 6) // 2) % 6 == 5:
                    light -= 22  # under a row
                if u > 17 or y < 2:
                    light = 255  # the bone
                light = max(120, min(255, light))
                px[x0 + x, y0 + y] = (light, light, min(255, light + 4), 255)

    wing(48, 4, False)
    wing(72, 4, True)
    for x0, w, y0, h in ((44, 4, 4, 38), (68, 4, 4, 34), (48, 20, 0, 4), (68, 20, 0, 4)):  # edges
        for x in range(x0, x0 + w):
            for y in range(y0, y0 + h):
                px[x, y] = (238, 238, 244, 255)
    return im


def files(picture):
    return {
        "assets/minijeux/textures/entity/equipment/wings/aile.png": picture(feathers()),
        "assets/minijeux/equipment/aile.json": {
            "layers": {"wings": [{"texture": "minijeux:aile", "dyeable": {"color_when_undyed": 0xFFB7D5}}]}
        },
    }
