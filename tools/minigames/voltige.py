"""The elytra race: what it adds to the rules of a race (« race » in build.py), through the rings of vallee.py and
dragon.py.

Everybody wears wings that nothing breaks. The game itself flies the player: the only way to give them speed is an
enchantment, so the wings have one that pushes when a score asks for it. A ring gives nothing, a golden one speed,
a wind lifts, a shaft throws up. Who lands, falls in the water, misses a ring or crouches comes back to the last
ring, their wings still open when they were. What a ring does, and the flight, are those that plane.py simulates.
"""

import math

import bateaux
from plane import BACK, BOUND, DEEP, HOLE, LAUNCH, LIFT, NEAR, PUSH, RISE, STILL, TOP, missed

CROUCH = "predicate minijeux:el_accroupi"  # the key: who glides never has the pose
GATE = {
    None: 2,
    "or": 2,
    "puits": 4,
    "vent": 6,
    "cime": 5,
}  # the push for who comes back to a ring; 1: the stage
# What « mj_el_elan » asks for; from 30 on, one value for each slope of the look
FORWARD, GOLD, AGAIN, WIND, SHAFT, OVER, REBOUND = 1, 2, 3, 30, 40, 50, 60
SLOPES = ((-90, -64), (-64, -40), (-40, 40), (40, 64), (64, 90))
COLOURS = (0xFFB7D5, 0x8FE0FF, 0xFFD65C, 0xB9F28A, 0xC9A6FF, 0xFF8A7A, 0xF6F2FF, 0x5FE3C0)
FLAG = lambda **f: (
    'predicate {condition:"entity_properties",entity:"this",predicate:{flags:{'
    + ",".join(f"{k}:{'true' if v else 'false'}" for k, v in f.items())
    + "}}}"
)
SPARK = "dust{color:[1.0,0.84,0.36],scale:3.2}"
AIR = "dust{color:[0.55,0.93,1.0],scale:3.2}"


def players(g):
    return f"@a[tag=mj_vivant_{g['id']},tag=!mj_arrive]"


def load(g):
    return [
        *(
            f"scoreboard objectives add {k} dummy"
            for k in ("mj_ba_rang", "mj_el_elan", "mj_el_pret", "mj_el_num")
        ),
        f"scoreboard players set #portes_{g['id']} mj_n {len(g['rings'])}",
        f"scoreboard players set #plumes mj_n {len(COLOURS)}",
    ]


def ready(g):
    """At the start of a race: nobody at any ring yet, and one push for the first flight."""
    i = g["id"]
    return [
        f"scoreboard players set #{i}_num mj_n 0",
        f"execute as {players(g)} run function minijeux:{i}/numero",
        *(f"scoreboard players set #{i}_{k} mj_n 0" for k in range(1, g["laps"] * len(g["rings"]))),
    ]


def tick(g):
    i, on = g["id"], players(g)
    t = f"score #{i}_t mj_n matches"
    return [
        f"execute if {t} 60 as {on} at @s run function minijeux:{i}/ailes",
        f"execute if {t} 61.. as {on} at @s run function minijeux:{i}/joueur",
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
    for first, (along, lift) in ((WIND, LIFT), (SHAFT, (0, RISE)), (OVER, TOP), (REBOUND, BOUND)):
        for k, (low, top) in enumerate(SLOPES):
            middle = math.radians((abs(low) + abs(top)) / 2 if low * top > 0 else 25)
            if abs(low + top) > 130:  # straight up or down: along the look
                out.append(push(first + k, ahead, high, -math.copysign(lift / math.sin(middle), low + top)))
            else:
                out.append(push(first + k, up, high, lift / math.cos(middle)))
            if along:
                out.append(push(first + k, ahead, flat, along))
    return out


def shared(kit):
    """The enchantment of the wings, the same on every map."""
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


def circle(ring):
    """Points around the inside of a ring, in blocks of the map."""
    a = math.radians(ring["yaw"])
    for k in range(14):
        t = k * math.tau / 14
        side, up = (HOLE - 0.6) * math.cos(t), (HOLE - 0.6) * math.sin(t)
        if ring["kind"] == "cime":
            yield ring["x"] + side, ring["y"] - 5.5, ring["z"] + up
        elif ring["kind"] == "puits":
            yield ring["x"] + side, ring["y"] - 6 + k, ring["z"] + up
        else:
            yield ring["x"] + side * math.cos(a), ring["y"] + up, ring["z"] + side * math.sin(a)


def rules(g, F, *, dim, SC, SNBT, bar, clock, miss):
    i, rings, n = g["id"], g["rings"], len(g["rings"])
    call = lambda name: f"function minijeux:{i}/{name}"
    title = lambda big, small, colour, stay=30: [
        f"title @s times 2 {stay} 8",
        "title @s subtitle " + SNBT(small),
        "title @s title " + SNBT({"text": SC(big), "color": colour, "bold": True}),
    ]
    here = lambda k: f"execute if score #g mj_n matches {k} "
    F(
        "numero",
        f"scoreboard players add #{i}_num mj_n 1",
        f"scoreboard players operation @s mj_el_num = #{i}_num mj_n",
        "scoreboard players operation @s mj_el_num %= #plumes mj_n",
        "scoreboard players set @s mj_el_elan 0",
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
        "scoreboard players operation #g mj_n = @s mj_etape",
        f"scoreboard players operation #g mj_n %= #portes_{i} mj_n",
        *(here(k) + f"run return run {call(f'vers_{k}')}" for k in range(n)),
    )
    F(  # wings closed: on the terrace before the first flight, waiting in the air, or down
        "ferme",
        f"execute if score @s mj_etape matches 0 if score @s mj_el_pret matches 1.. unless entity"
        f" @s[y=-64,dy={g['terrace'] - 6 + 64}] run return 0",
        f"execute if {FLAG(is_on_ground=True)} run return run {call('retour')}",
        *(f"execute if block ~ ~ ~ {wet} run return run {call('retour')}" for wet in ("water", "lava")),
    )
    F(
        "ouvre",
        "effect clear @s slow_falling",
        f"execute if score @s mj_el_pret matches 1 run scoreboard players set @s mj_el_elan {FORWARD}",
        f"execute if score @s mj_el_pret matches 2 run scoreboard players set @s mj_el_elan {AGAIN}",
        *(f"execute if score @s mj_el_pret matches {k} run {call(f'souffle_{k}')}" for k in (4, 5, 6)),
        "scoreboard players set @s mj_el_pret 0",
        "playsound item.elytra.flying master @s ~ ~ ~ 0.3 1.6",
    )
    for k, first in ((3, WIND), (4, SHAFT), (5, OVER), (6, REBOUND)):
        F(
            f"souffle_{k}",
            *(
                f"execute if entity @s[x_rotation={low}..{top}] run scoreboard players set @s mj_el_elan {first + s}"
                for s, (low, top) in enumerate(SLOPES)
            ),
            f"playsound entity.breeze.{'wind_burst' if k == 4 else 'jump'} master @s ~ ~ ~ 1 {0.8 if k == 4 else 1.2}",
            "particle gust ~ ~ ~ 1 1 1 0 4",
        )
    F(  # to the middle of the shaft, away from its walls; a teleport to a place written in full stops them
        "fige",
        f"data modify storage {bateaux.HOLD} p.y set from entity @s Pos[1]",
        f"{call('fixe')} with storage {bateaux.HOLD} p",
    )
    F("fixe", "$tp @s $(x) $(y) $(z)")
    # ------------------------------------------------------------------ each ring
    for k, r in enumerate(rings):
        kind, push = r["kind"], GATE[r["kind"]]
        at = lambda c: "positioned {:.2f} {:.2f} {:.2f}".format(*c)
        near = DEEP if kind == "puits" else NEAR
        off = missed(r)
        # the body is measured at its feet, the ring at the eyes of who flies: nearly the same, lying down
        F(
            f"vers_{k}",
            f"execute {at((r['x'], r['y'], r['z']))} if entity @s[distance=..{near:.1f}] run return run {call(f'passe_{k}')}",
            *(
                [f"execute {at(off[0])} if entity @s[distance=..{off[1]}] run return run {call('manque')}"]
                if off
                else []
            ),
        )
        spark = AIR if kind in ("vent", *STILL) else SPARK
        F(
            f"guide_{k}",
            *("particle {} {:.2f} {:.2f} {:.2f} 0 0 0 0 1 force @s".format(spark, *c) for c in circle(r)),
        )
        F(
            f"passe_{k}",
            *(
                [
                    f"data modify storage {bateaux.HOLD} p set value {{x: {r['x']:.2f}d, z: {r['z']:.2f}d}}",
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
                    "or": [
                        f"scoreboard players set @s mj_el_elan {GOLD}",
                        "playsound entity.firework_rocket.launch master @s ~ ~ ~ 1 1.3",
                        "particle firework ~ ~ ~ 0.6 0.6 0.6 0.1 25",
                    ],
                    "vent": [f"execute at @s run {call('souffle_3')}"],
                    "cime": [f"execute at @s run {call('souffle_5')}"],
                    "puits": [f"execute at @s run {call('souffle_4')}"],
                }[kind]
            ),
            call("passe"),
        )
        F(
            f"retour_{k}",
            f"tp @s {r['x']:.2f} {r['y'] - 0.5:.2f} {r['z']:.2f} {r['yaw']:.1f} 0",
            f"scoreboard players set @s mj_el_pret {push}",
        )
    F(
        "guide",
        "scoreboard players operation #g mj_n = @s mj_etape",
        f"scoreboard players operation #g mj_n %= #portes_{i} mj_n",
        *(here(k) + f"run return run {call(f'guide_{k}')}" for k in range(n)),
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
    F("sort", call("range"), *(f"scoreboard players reset @s mj_el_{k}" for k in ("elan", "pret", "num")))
    if g.get("storm"):  # far from everybody, over the water: a flash and a rumble
        F(
            "orage",
            "execute store result score #el_foudre mj_n run random value 1..260",
            *(
                f"execute if score #el_foudre mj_n matches {k} in {dim} run summon lightning_bolt {a} {b} {c}"
                for k, (a, b, c) in enumerate(g["storm"], 1)
            ),
        )
    bateaux.laps_of(g, F, i, n, SC=SC, SNBT=SNBT, bar=bar, clock=clock)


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
