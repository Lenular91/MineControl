"""What the duels share (BedWars, Rush, The Towers, Shiro, Hikabrain), as functions of the data pack.

Teams chosen in the waiting room and completed by a draw, real deaths and the wait before coming back, who
gets the credit for them, explosions that take only what players placed, a map cleaned before each game.
The arena plugin only knows who is in: damage, blocks and teams are the game's own.

A duel is a ``Duel``: its module adds the functions it names (« dote » gives the kit, « ouverture » starts
the game) and its own rules. A player's scores: ``mj_eq`` the team (in the waiting room, the one they wish for),
``mj_pv_id`` their number, ``mj_pv_par`` who hit them last and ``mj_pv_quand`` for how many ticks it counts.
"""

from types import SimpleNamespace

from moteur import structures

DIM = "minijeux:arenes"
ROSE, GREY, YELLOW, GREEN, RED, BLUE = "#ff9ecf", "gray", "#ffd65c", "#9be37a", "#ff7a7a", "#7fb2ff"
PINK_LINK = "#ffb9d1"

# key, name, colour of the texts, colour of the names above the heads, colour of the blocks, armour
TEAMS = tuple(
    SimpleNamespace(n=n, key=key, name=name, hexa=hexa, mc=mc, dye=dye, rgb=rgb)
    for n, (key, name, hexa, mc, dye, rgb) in enumerate(
        (
            ("rouge", "Rouge", "#ff6b5e", "red", "red", 0xD8352A),
            ("bleu", "Bleu", "#6fb1ff", "blue", "blue", 0x2F6FE0),
            ("vert", "Vert", "#8fe36b", "green", "lime", 0x5DBB2F),
            ("jaune", "Jaune", "#ffd65c", "yellow", "yellow", 0xF2C21A),
        ),
        1,
    )
)
# What players place, and so what they can break. The maps never use these blocks, but for the bridge.
PLACED = [
    *(f"{t.dye}_{kind}" for kind in ("wool", "terracotta", "stained_glass") for t in TEAMS),
    "end_stone",
    "oak_planks",
    "obsidian",
    "ladder",
    "sandstone",
    "cut_sandstone",
    "chiseled_sandstone",
    "smooth_sandstone",
    "tnt",
]
BEDS = [f"{t.dye}_bed" for t in TEAMS]
# Blocks that a player replaces when placing another one: they are drawn again before each game
SOFT = {
    "water", "lava", "light", "short_grass", "tall_grass", "fern", "large_fern", "bush", "dead_bush",
    "short_dry_grass", "tall_dry_grass", "vine", "glow_lichen", "leaf_litter", "hanging_roots", "snow",
    "seagrass", "tall_seagrass", "fire", "soul_fire", "nether_sprouts", "warped_roots", "crimson_roots",
}  # fmt: skip
MOVED = ("_trapdoor", "candle", "_fence_gate", "decorated_pot")  # and those that a click changes
# In adventure mode, an item says itself what it can break and on what it can be placed: everything a player
# holds in a duel carries this mark, so that equal items still stack.
MARKS = {
    "can_break": '[{blocks:"#minijeux:cassable"}]',  # the beds as well
    "can_place_on": "[{}]",
    "tooltip_display": "{hidden_components:[can_break,can_place_on,attribute_modifiers,unbreakable,dyed_color,"
    "potion_contents,enchantments]}",
}
MARK = ",".join(f"{k}={v}" for k, v in MARKS.items())
MARK_NBT = "{" + ",".join(f'"minecraft:{k}":{v}' for k, v in MARKS.items()) + "}"  # for an item on the ground
# The blow of before 1.9, in every duel. PUSH: today a second push halves the first one, so 0.4 + 0.5 while running
# became 0.4 / 2 + 0.5; this gives the 0.2 back, and changes nothing to a blow given standing. LIFTS: who was hit in
# the air went up again, at 0.4 plus half of their speed when falling and never more than 0.4; today they keep their
# speed. So for each upward speed in blocks a second (at least, less than), what is missing.
PUSH = 0.4
LIFTS = ((None, -4.5, 0.6), (-4.5, -1.5, 0.48), (-1.5, 1.5, 0.4), (1.5, 5, 0.24))
WEAK = 0.905  # what is left of such a small blast at the height of the feet
# Bodies were 0.1 block larger; a little more makes up for the half second during which the game ignores every click
# after a miss.
MARGIN = 0.2
AIM = f"attack_range={{max_reach:3f,hitbox_margin:{MARGIN}f}}"
# A click in the air makes the game ignore those of the next half second. Seen from further, an opponent out of reach
# is no longer « the air »; the blow itself still stops at three blocks.
FAR = 5
HARM = {
    "wooden": 4,
    "stone": 5,
    "iron": 6,
    "diamond": 7,
}  # what a sword adds to a bare hand, as before 1.9: one more
# A right click blocks, as before 1.9: at once, from every side, and half of the harm gets through. The game itself is
# told to stop nothing: it no longer sends the push to a player whose item stops a part of the blow. What halves the
# harm is « HALF », worn like the rest, while « mj_pare » says that the sword is up.
HALF = 12.5  # points of protection, 4 % each
GUARD = {
    "block_delay_seconds": 0.0,
    "disable_cooldown_scale": 0.0,
    "damage_reductions": [],
    "item_damage": {"threshold": 0.0, "base": 0.0, "factor": 0.0},
    "bypassed_by": "#minecraft:bypasses_shield",
}


def strikes(harm):
    """What a weapon to strike with changes for who holds it. harm: what it adds to a bare hand."""
    kinds = (
        ("attack_damage", "minecraft:base_attack_damage", harm),
        ("entity_interaction_range", "minijeux:loin", FAR),
    )
    return [
        {
            "type": f"minecraft:{kind}",
            "id": name,
            "amount": amount,
            "operation": "add_value",
            "slot": "mainhand",
        }
        for kind, name, amount in kinds
    ]


def snbt(value):
    """As written in a command."""
    if isinstance(value, dict):
        return "{" + ",".join(f"{k}:{snbt(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(snbt, value)) + "]"
    return (
        f'"{value}"' if isinstance(value, str) else f"{value:g}f" if isinstance(value, float) else str(value)
    )


STRIKES = lambda harm: f"attribute_modifiers={snbt(strikes(harm))}"
BLOCKS = f"blocks_attacks={snbt(GUARD)}"
PUSHES = f'enchantments={{"minecraft:knockback":1}},{AIM},{STRIKES(0)}'  # the stick
# Worn in the slot of a horse's armour, that players do not see; the game only lets there what says it belongs there.
LIFTED = 'stick[equippable={slot:"body"},enchantments={"minijeux:recul":1}]'
REACH = 7  # blocks around a zone where somebody who places a block may have placed it there
CREDIT = 200  # ticks during which a hit still counts for the fall that follows
MEMORY = 100  # ticks during which the game remembers who hit somebody
SHIELD = 3  # seconds without harm when coming back
SLICE = 4  # layers cleaned in one tick
GATHER = 10  # seconds to choose a team when a friend turns a training into a game
CLOCK = "minijeux:course"
BLASTS = []  # the functions told of each explosion: those of the rooms where it takes the beds
SLOTS = (("head", "helmet"), ("chest", "chestplate"), ("legs", "leggings"), ("feet", "boots"))
TIME = {"storage": CLOCK, "nbt": "txt", "interpret": True, "color": YELLOW}  # what « duel/temps » wrote


def item(kind, name="", col="white", lore=(), more="", mark=MARK):
    """An item as players hold it in a duel. The marks of what it is go into « more »."""
    parts = [mark] if mark else []
    if name:
        parts.append(f'custom_name={{text:"{name}",color:"{col}",italic:false}}')
    if lore:
        parts.append(
            "lore=[" + ",".join(f'{{text:"{line}",color:"gray",italic:false}}' for line in lore) + "]"
        )
    if more:
        parts.append(more)
    if kind.endswith(("_sword", "_axe")):
        parts.append(AIM)
    if kind.endswith("_sword"):
        parts += [STRIKES(HARM[kind.removesuffix("_sword")]), BLOCKS]
    return f"{kind}[{','.join(parts)}]" if parts else kind


def tunic(t, *parts):
    """The leather of a team, on some parts of the body: lines run as a player."""
    return [
        f"execute if score @s mj_eq matches {t.n} run item replace entity @s armor.{slot} with "
        + item(f"leather_{part}", more=f"dyed_color={t.rgb},unbreakable={{}}")
        for slot, part in SLOTS
        if slot in parts
    ]


def stand(what, tag):
    """An invisible stand that explodes on the tick it lives: the only explosion that spares the map."""
    return (
        "summon armor_stand ~ ~ ~ {Marker:1b,Invisible:1b,Silent:1b,Tags:[mj_boum," + tag + "],"
        'equipment:{feet:{id:"minecraft:stick",count:1,components:{"minecraft:enchantments":'
        '{"minijeux:' + what + '":1}}}}}'
    )


def horn(model, name, col, lore, what, pause=0.5, stack=1, mark=False):
    """A right click counted by the game (mj_tir), whatever it looks like: a silent goat horn."""
    breaks = 'can_break=[{blocks:"#minijeux:cassable"}],' if mark else ""
    lines = ",".join(f'{{text:"{line}",color:"gray",italic:false}}' for line in lore)
    return (
        f'goat_horn[item_model="{model if ":" in model else f"minecraft:{model}"}",custom_name={{text:"{name}",color:"{col}",italic:false}},'
        f'lore=[{lines}],custom_data={{mj:"{what}"}},max_stack_size={stack},'
        f'instrument={{sound_event:"minecraft:intentionally_empty",use_duration:{pause}f,range:1f,description:""}},'
        f'use_cooldown={{seconds:{pause}f,cooldown_group:"minijeux:{what}"}},'
        + breaks
        + f"tooltip_display={{hidden_components:[instrument{',can_break' if mark else ''}]}},"
        "use_effects={can_sprint:true,speed_multiplier:1f,interact_vibrations:false}]"
    )


def shared(kit, maps):
    """What the duels need once: tags, damage, explosions, scores. « maps »: every block of their drawings."""
    NS = kit.NS
    names = lambda blocks: {"values": sorted(f"minecraft:{b}" for b in blocks)}
    kit.data("tags/block/posable.json", names(PLACED))
    kit.data("tags/block/cassable.json", names([*PLACED, *BEDS]))
    # what an explosion spares; not the air, or it would stop there
    spared = {*maps, *BEDS, "obsidian", *(p for p in PLACED if "glass" in p)} - {"air"}
    kit.data("tags/block/carte.json", names(spared))
    kit.data("tags/block/carte_sans_lits.json", names(spared - {*BEDS}))
    kit.data("tags/function/eclats.json", {"values": BLASTS})
    kit.data(
        "advancement/touche.json",
        {
            "criteria": {
                "coup": {
                    "trigger": "minecraft:entity_hurt_player",
                    "conditions": {"damage": {"source_entity": {"type": "minecraft:player"}}},
                }
            },
            "rewards": {"function": f"{NS}:duel/touche"},
        },
    )
    kit.data(
        "advancement/pose.json",
        {
            "criteria": {"bloc": {"trigger": "minecraft:placed_block"}},
            "rewards": {"function": f"{NS}:duel/pose"},
        },
    )
    kit.data(
        "predicate/regenere.json",  # an apple is already at work
        {
            "condition": "minecraft:entity_properties",
            "entity": "this",
            "predicate": {"effects": {"minecraft:regeneration": {}}},
        },
    )
    kit.data(
        "predicate/plonge.json",  # a jump while running: the game no longer calls that blow critical
        {
            "condition": "minecraft:entity_properties",
            "entity": "this",
            "predicate": {
                "flags": {"is_on_ground": False, "is_sprinting": True},
                "movement": {"fall_distance": {"min": 0.01}},
            },
        },
    )
    kit.data(
        "advancement/pare.json",  # each tick, for who holds a sword up
        {
            "criteria": {
                "epee": {
                    "trigger": "minecraft:using_item",
                    "conditions": {"item": {"items": f"#{NS}:epees"}},
                }
            },
            "rewards": {"function": f"{NS}:duel/pare"},
        },
    )
    kit.data(
        "damage_type/souffle.json", {"message_id": "explosion.player", "scaling": "never", "exhaustion": 0.0}
    )
    for tag in ("no_knockback", "is_explosion"):  # the explosion pushes already, from the right side
        kit.data(f"../minecraft/tags/damage_type/{tag}.json", {"values": [f"{NS}:souffle"]})
    kit.data(
        "tags/item/epees.json",
        names(f"{k}_sword" for k in ("wooden", "stone", "iron", "diamond")),
    )
    # no sweeping edge: without a pause between two blows, every one of them would hit all the neighbours
    kit.data("../minecraft/tags/item/swords.json", {"replace": True, "values": []})
    cost = {"base": 1, "per_level_above_first": 1}
    bounds = lambda low, high: {k: v for k, v in (("min", low), ("max", high)) if v is not None}
    kit.data(
        "enchantment/recul.json",  # worn by everybody: works whatever the weapon
        {
            "description": {"text": "Recul"},
            "supported_items": "minecraft:stick",
            "weight": 1,
            "max_level": 1,
            "min_cost": cost,
            "max_cost": cost,
            "anvil_cost": 1,
            "slots": ["body"],
            "effects": {
                "minecraft:damage_protection": [
                    {
                        "requirements": {
                            "condition": "minecraft:all_of",
                            "terms": [
                                {
                                    "condition": "minecraft:entity_scores",
                                    "entity": "this",
                                    "scores": {"mj_pare": {"min": 1}},
                                },
                                {  # not a fall, nor the void
                                    "condition": "minecraft:damage_source_properties",
                                    "predicate": {
                                        "tags": [{"id": "minecraft:bypasses_armor", "expected": False}]
                                    },
                                },
                            ],
                        },
                        "effect": {"type": "minecraft:add", "value": HALF},
                    }
                ],
                "minecraft:post_attack": [
                    {
                        "enchanted": "victim",
                        "affected": "victim",
                        "requirements": {
                            "condition": "minecraft:all_of",
                            "terms": [
                                {
                                    "condition": "minecraft:damage_source_properties",
                                    "predicate": {
                                        "is_direct": True,
                                        "source_entity": {"type": "minecraft:player"},
                                    },
                                },
                                {
                                    "condition": "minecraft:entity_properties",
                                    "entity": "this",
                                    "predicate": {
                                        "flags": {"is_on_ground": False},
                                        "movement": {"y": bounds(low, high)},
                                    },
                                },
                            ],
                        },
                        # a player cannot be moved otherwise: a silent blast at their feet, too small for anybody else
                        "effect": {
                            "type": "minecraft:explode",
                            "attribute_to_user": False,
                            "offset": [0.0, 0.05, 0.0],
                            "radius": 0.3,
                            "block_interaction": "none",
                            "knockback_multiplier": round(lift / WEAK, 3),
                            "small_particle": {"type": "minecraft:cherry_leaves"},
                            "large_particle": {"type": "minecraft:cherry_leaves"},
                            "block_particles": [],
                            "sound": "minecraft:intentionally_empty",
                        },
                    }
                    for low, high, lift in LIFTS
                ],
            },
        },
    )
    for name, radius, push, kept in (
        ("tnt", 4.0, 1.0, "carte"),
        ("tnt_brise", 4.0, 1.0, "carte_sans_lits"),
        ("boule", 2.6, 1.1, "carte"),
    ):
        kit.data(
            f"enchantment/{name}.json",
            {
                "description": {"text": name},
                "supported_items": "minecraft:stick",
                "weight": 1,
                "max_level": 1,
                "min_cost": cost,
                "max_cost": cost,
                "anvil_cost": 1,
                "slots": ["any"],
                "effects": {
                    "minecraft:tick": [
                        {
                            "effect": {
                                "type": "minecraft:explode",
                                "attribute_to_user": False,
                                "radius": radius,
                                "block_interaction": "tnt",
                                "immune_blocks": f"#{NS}:{kept}",
                                "knockback_multiplier": push,
                                "small_particle": {"type": "minecraft:explosion"},
                                "large_particle": {"type": "minecraft:explosion_emitter"},
                                "block_particles": [],
                                "sound": "minecraft:entity.generic.explode",
                            }
                        }
                    ]
                },
            },
        )
    F = lambda name, *lines: kit.W(kit.fn / f"duel/{name}.mcfunction", "\n".join(lines) + "\n")
    F(
        "touche",  # as whoever was hit by a player
        f"advancement revoke @s only {NS}:touche",
        "execute unless entity @s[tag=mj_pv] run return 0",
        "scoreboard players set #par mj_n 0",
        "execute on attacker if entity @s[type=player,tag=mj_pv] run scoreboard players operation #par mj_n = @s mj_pv_id",
        "execute if score #par mj_n matches 0 run return 0",
        "execute if score #par mj_n = @s mj_pv_id run return 0",
        "scoreboard players set #a mj_n 0",
        "execute on attacker if entity @s[tag=mj_pv_critique] run scoreboard players set #a mj_n 1",
        "execute if score #a mj_n matches 1 at @s run particle crit ~ ~1.2 ~ 0.3 0.4 0.3 0.4 12",
        "scoreboard players operation @s mj_pv_par = #par mj_n",
        f"scoreboard players set @s mj_pv_quand {CREDIT}",
        "execute store result score #pv mj_n run data get entity @s Health 1",
        "execute if score #pv mj_n matches ..0 run return 0",
        "tag @s add mj_pv_vu",
        "execute on attacker run title @s actionbar "
        + kit.SNBT(
            [
                "",
                {"selector": "@a[tag=mj_pv_vu,limit=1]"},
                {"text": "   ♥ ", "color": RED},
                {"score": {"name": "#pv", "objective": "mj_n"}, "color": "white", "bold": True},
            ]
        ),
        "tag @s remove mj_pv_vu",
    )
    F(
        "pose",  # as who just placed a block: noted only, the block may still be refused at this moment
        f"advancement revoke @s only {NS}:pose",
        "execute if entity @s[tag=mj_pv] run scoreboard players set @s mj_pose 1",
    )
    F(
        "pare",
        f"advancement revoke @s only {NS}:pare",
        "execute if entity @s[tag=mj_pv] run scoreboard players set @s mj_pare 2",
    )
    F(
        "reprend",  # nothing may stand « ou »: what the player just placed there is theirs again
        *[
            line
            for block in PLACED
            for line in (
                f"$execute store result score #a mj_n run fill $(ou) air replace {block}",
                f"$execute if score #a mj_n matches 1.. run give @s {item(block)}".replace(
                    "cassable", "$(casse)"
                ),
            )
        ],
    )
    F(
        "tick",
        f"execute as @e[type=armor_stand,tag=mj_boum] at @s run function {NS}:duel/eclate",
        *(
            f"scoreboard players remove @a[tag=mj_pv,scores={{mj_pv_{k}=1..}}] mj_pv_{k} 1"
            for k in ("quand", "neuf")
        ),
        "scoreboard players remove @a[scores={mj_pare=1..}] mj_pare 1",
        # No second hand before 1.9: with a sword up, what it held could not be used. Gun Game has rockets in it.
        f"execute as @a[tag=mj_pv,tag=!mj_gg_cible] if items entity @s weapon.offhand * run function {NS}:duel/gauche",
        f"execute as @a[tag=mj_pv,tag=!mj_pv_critique,predicate={NS}:plonge] run function {NS}:duel/critique",
        f"execute as @a[tag=mj_pv_critique,predicate=!{NS}:plonge] run function {NS}:duel/critique_fin",
        f"execute as @e[type=tnt,tag=mj_mine] at @s run function {NS}:duel/mine",
        f"execute as @e[type=marker,tag=mj_boule] at @s unless function {NS}:duel/porte run function {NS}:duel/boule",
    )
    F(
        "gauche",  # back where it came from, or to the first free slot; no room at all: it stays
        f"execute unless items entity @s weapon.mainhand * run return run function {NS}:duel/gauche_vers"
        ' {ou:"weapon.mainhand"}',
        *[
            f"execute unless items entity @s container.{k} * run return run function {NS}:duel/gauche_vers"
            f' {{ou:"container.{k}"}}'
            for k in (*range(9, 36), *range(9))
        ],
    )
    F(
        "gauche_vers",
        "$item replace entity @s $(ou) from entity @s weapon.offhand",
        "item replace entity @s weapon.offhand with air",
    )
    F(
        "critique",
        "tag @s add mj_pv_critique",
        f"attribute @s attack_damage modifier add {NS}:critique 0.5 add_multiplied_total",
    )
    F(
        "critique_fin",
        "tag @s remove mj_pv_critique",
        f"attribute @s attack_damage modifier remove {NS}:critique",
    )
    F(
        "eclate",  # it exploded on the tick before
        f"function #{NS}:eclats",
        "kill @s",
    )
    # --- TNT placed as a block, then lit (Rush): lit by a player, or by the explosion of another one
    F(
        "allume",
        "tag @s add mj_mine",
        "scoreboard players set #qui mj_n 0",
        f"execute on origin if entity @s[type=player,tag=mj_pv] run function {NS}:duel/allume_par",
        f"execute if score #qui mj_n matches 0 as @e[type=armor_stand,tag=mj_brise,distance=..10,sort=nearest,limit=1] run function {NS}:duel/allume_par",
        "execute if score #qui mj_n matches 0 run return run kill @s",  # in another game: it is only a block
        "tag @s add mj_brise",
        "scoreboard players operation @s mj_pv_id = #qui mj_n",
        "scoreboard players operation @s mj_eq = #camp mj_n",
    )
    F(
        "allume_par",
        "scoreboard players operation #qui mj_n = @s mj_pv_id",
        "scoreboard players operation #camp mj_n = @s mj_eq",
    )
    # --- TNT that lights itself: an egg that hatches a lit one, so that nothing is ever placed on the map
    F(
        "mine",
        "execute unless score @s mj_pv_id matches 1.. run function " + f"{NS}:duel/mine_a_qui",
        "execute store result score #a mj_n run data get entity @s fuse",
        f"execute if score #a mj_n matches ..1 run function {NS}:duel/saute",
    )
    F(
        "mine_a_qui",  # placed on this tick: by the nearest of those who just did it
        "tag @s add mj_moi",
        "execute as @a[tag=mj_pv,scores={mj_pv_oeuf=1..},distance=..8,sort=nearest,limit=1] run function "
        f"{NS}:duel/mine_a_moi",
        "tag @s remove mj_moi",
        "execute unless score @s mj_pv_id matches 1.. run scoreboard players set @s mj_pv_id 9999",
    )
    F(
        "mine_a_moi",
        "scoreboard players set @s mj_pv_oeuf 0",
        "scoreboard players operation @e[type=tnt,tag=mj_moi,limit=1] mj_pv_id = @s mj_pv_id",
        "scoreboard players operation @e[type=tnt,tag=mj_moi,limit=1] mj_eq = @s mj_eq",
    )
    F(
        "saute",
        "tag @s add mj_source",
        f"execute if entity @s[tag=mj_brise] run function {NS}:duel/saute_brise",
        "execute unless entity @s[tag=mj_brise] run " + stand("tnt", "mj_souffle"),
        f"function {NS}:duel/souffle_tnt",
        "kill @s",
    )
    F(
        "saute_brise",  # this one remembers whose it was: for the beds, and the TNT it lights
        stand("tnt_brise", "mj_brise,mj_neuve"),
        *(
            f"scoreboard players operation @e[type=armor_stand,tag=mj_neuve,limit=1] {k} = @s {k}"
            for k in ("mj_pv_id", "mj_eq")
        ),
        "tag @e[type=armor_stand,tag=mj_neuve] remove mj_neuve",
    )
    # --- fireball: a real one carries a marker; once it is gone, the marker goes on to what it met
    F("porte", "return run execute on vehicle if entity @s")
    F(
        "boule",
        "tag @s add mj_source",
        f"execute positioned ~ ~-1 ~ rotated as @s run function {NS}:duel/boule_avance",
        "kill @s",
    )
    F(
        "boule_avance",  # half a block at a time, for one tick of flight at most
        "scoreboard players add @s mj_n 1",
        f"execute if score @s mj_n matches ..6 positioned ^ ^ ^.5 if block ~ ~ ~ #minecraft:replaceable run return run function {NS}:duel/boule_avance",
        stand("boule", "mj_souffle"),
        f"function {NS}:duel/souffle_boule",
    )
    ball, eye = "@e[type=fireball,tag=mj_lancee,limit=1]", "@e[type=marker,tag=mj_oeil,limit=1]"
    F(
        "tire",  # as who used a horn: which one, and one less
        "scoreboard players set @s mj_tir 0",
        *[
            f'execute if items entity @s weapon.{hand} goat_horn[custom_data~{{mj:"{what}"}}] run return run function {NS}:duel/tire_{what}_{hand}'
            for hand in ("mainhand", "offhand")
            for what in ("boule", "tour")
        ],
    )
    for hand in ("mainhand", "offhand"):
        for what, then in (("boule", "lance"), ("tour", "tour")):
            F(
                f"tire_{what}_{hand}",
                f'item modify entity @s weapon.{hand} {{function:"minecraft:set_count",count:-1,add:true}}',
                f"function {NS}:duel/{then}",
            )
    F(
        "lance",
        "execute anchored eyes positioned ^ ^ ^.7 run summon fireball ~ ~ ~ {Tags:[mj_lancee],ExplosionPower:0b,"
        'acceleration_power:0.1d,Passengers:[{id:"minecraft:marker",Tags:[mj_boule,mj_oeil]}]}',
        f"scoreboard players operation {eye} mj_pv_id = @s mj_pv_id",
        f"scoreboard players operation {eye} mj_eq = @s mj_eq",
        f"data modify entity {eye} Rotation set from entity @s Rotation",
        f"execute anchored eyes positioned ^ ^ ^1.8 summon marker run function {NS}:duel/vise",
        "tag @e[type=fireball,tag=mj_lancee] remove mj_lancee",
        "tag @e[type=marker,tag=mj_oeil] remove mj_oeil",
        "playsound entity.ghast.shoot master @a[distance=..40] ~ ~ ~ 0.7 1",
    )
    F(
        "vise",  # as a point ahead: the first tick of the flight
        *[
            line
            for k in range(3)
            for line in (
                f"execute store result score #a mj_n run data get entity @s Pos[{k}] 1000",
                f"execute store result score #b mj_n run data get entity {ball} Pos[{k}] 1000",
                "scoreboard players operation #a mj_n -= #b mj_n",
                f"execute store result entity {ball} Motion[{k}] double 0.001 run scoreboard players get #a mj_n",
            )
        ],
        "kill @s",
    )
    ways = (
        ("south", 0, "-45..45"),
        ("west", 90, "45..135"),
        ("north", 180, "135..-135"),
        ("east", -90, "-135..-45"),
    )
    back = {"south": "north", "north": "south", "west": "east", "east": "west"}
    F(
        "tour",  # three blocks ahead, its door towards who builds it
        *[
            f"execute if entity @s[y_rotation={span}] rotated {yaw} 0 align xyz positioned ~.5 ~ ~.5 positioned ^ ^ ^3 run return run function {NS}:duel/tour_{way}"
            for way, yaw, span in ways
        ],
    )
    for way, _, _ in ways:
        F(
            f"tour_{way}",
            *[
                f'execute if score @s mj_eq matches {t.n} run function {NS}:duel/tour_pose {{b:"{t.dye}_wool",f:"{back[way]}"}}'
                for t in TEAMS
            ],
        )
    F(
        "tour_pose",  # only where there is nothing
        "$fill ^-1 ^ ^-1 ^-1 ^4 ^1 $(b) keep",
        "$fill ^1 ^ ^-1 ^1 ^4 ^1 $(b) keep",
        "$fill ^ ^ ^1 ^ ^4 ^1 $(b) keep",
        "$fill ^ ^2 ^-1 ^ ^4 ^-1 $(b) keep",
        "$fill ^ ^ ^ ^ ^5 ^ ladder[facing=$(f)] keep",
        "$fill ^-2 ^5 ^-2 ^2 ^5 ^2 $(b) keep",
        *[
            f"$setblock ^{x} ^6 ^{z} $(b) keep"
            for x in range(-2, 3)
            for z in range(-2, 3)
            if max(abs(x), abs(z)) == 2 and (x + z) % 2 == 0
        ],
        "playsound block.wool.place master @a[distance=..20] ~ ~ ~ 1 0.8",
        "scoreboard players set @s mj_pose 2",  # it may stand where nothing should
    )
    # --- harm: the explosion itself only pushes; the closer an opponent, the harder. Its owner is not hurt.
    for name, rings in (("tnt", ((2, 11), (3.5, 7), (5, 4))), ("boule", ((1.8, 6), (3, 4), (4.2, 2)))):
        near = [0, *(r for r, _ in rings)]
        F(
            f"souffle_{name}",
            "tag @a remove mj_tireur",
            "execute as @a[tag=mj_pv] if score @s mj_pv_id = @e[tag=mj_source,limit=1] mj_pv_id run tag @s add mj_tireur",
            *(
                f"execute as @e[type=player,tag=mj_pv,tag=!mj_pv_mort,tag=!mj_tireur,distance={a + 0.001 if a else 0}..{b}]"
                f" run damage @s {hurt} {NS}:souffle by @a[tag=mj_tireur,limit=1]"
                for a, (b, hurt) in zip(near, rings)
            ),
            "tag @a remove mj_tireur",
            "tag @s remove mj_source",
        )
    F(
        "temps",  # #u ticks, as 1:03.25
        "scoreboard players operation #m mj_n = #u mj_n",
        "scoreboard players operation #m mj_n /= #1200 mj_n",
        "scoreboard players operation #s mj_n = #u mj_n",
        "scoreboard players operation #s mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        "scoreboard players operation #c mj_n = #u mj_n",
        "scoreboard players operation #c mj_n %= #20 mj_n",
        "scoreboard players operation #c mj_n *= #5 mj_n",
        f'data modify storage {CLOCK} a set value {{y:"",z:""}}',
        *[
            f"execute store result storage {CLOCK} a.{k} int 1 run scoreboard players get #{k} mj_n"
            for k in "msc"
        ],
        f'execute if score #s mj_n matches ..9 run data modify storage {CLOCK} a.y set value "0"',
        f'execute if score #c mj_n matches ..9 run data modify storage {CLOCK} a.z set value "0"',
        f"function {NS}:duel/ecrit with storage {CLOCK} a",
    )
    F("ecrit", f'$data modify storage {CLOCK} txt set value "$(m):$(y)$(s).$(z)$(c)"')
    F(
        "soigne",  # half a heart every four seconds, as before the hunger bar healed so fast
        "scoreboard players set #soin mj_n 0",
        "effect give @a[tag=mj_pv,tag=!mj_pv_mort] saturation 1 0 true",  # hungry players cannot sprint
        "execute as @a[tag=mj_pv,tag=!mj_pv_mort] unless predicate minijeux:regenere run effect give @s regeneration 1 2 true",
    )
    dummies = ("id", "par", "quand", "neuf", "re", "tues", "finaux", "lits", "pts", "no", "eq")
    return dict(
        tick=[
            f"execute as @e[type=tnt,tag=!mj_mine] at @s run function {NS}:duel/allume",  # before the stands go
            f"execute if entity @a[tag=mj_pv,limit=1] run function {NS}:duel/tick",
        ],
        second=[
            "scoreboard players add #soin mj_n 1",
            f"execute if score #soin mj_n matches 4.. run function {NS}:duel/soigne",
        ],
        load=[
            "scoreboard objectives add mj_eq dummy",
            "scoreboard objectives add mj_eq_v trigger",
            "scoreboard objectives add mj_pose dummy",
            "scoreboard objectives add mj_pare dummy",
            *(f"scoreboard objectives add mj_pv_{k} dummy" for k in dummies),
            "scoreboard objectives add mj_pv_oeuf minecraft.used:minecraft.creeper_spawn_egg",
            *(f"scoreboard objectives add mj_lit_{t.n} minecraft.mined:minecraft.{t.dye}_bed" for t in TEAMS),
            "scoreboard objectives add mj_tir minecraft.used:minecraft.goat_horn",
            *(
                line
                for t in TEAMS
                for line in (
                    f"team add mj_{t.key}",
                    f"team modify mj_{t.key} color {t.mc}",
                    f"team modify mj_{t.key} friendlyFire false",
                    f"team modify mj_{t.key} seeFriendlyInvisibles true",
                    f"team modify mj_{t.key} collisionRule pushOtherTeams",
                )
            ),
        ],
    )


class Duel:
    """One duel: writes the functions all of them have. ``g`` is the game, drawn already."""

    builds = True  # players place blocks, and may replace a plant or some water with them
    reach = "cassable"  # what a hand can break: what is placed and the beds, or « posable », without the beds

    def __init__(self, g, kit, *, wait, final=False):
        """wait: seconds before coming back, 0 at once; final: no way back once the bed is gone."""
        self.setting(g, kit, wait, final, TEAMS[: len(g["bases"])])
        self.waiting_room()
        self.draw()
        self.entering()
        self.watching()
        self.deaths()
        self.cleaning()
        self.ending()
        self.closing()

    def setting(self, g, kit, wait, final, teams):
        self.g, self.kit, self.wait, self.final = g, kit, wait, final
        self.i = i = g["id"]
        self.base = g.get("of", i)  # the game this room belongs to: its windows are shared
        self.most = max(g.get("modes", (1,)))  # in a team
        self.NS, self.SC, self.SNBT, self.bar = kit.NS, kit.SC, kit.SNBT, kit.bar
        self.teams = teams
        self.here = f"@a[tag=mj_{i}]"  # those who watch too
        self.inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"  # not from the balcony
        self.playing = f"@a[tag=mj_vivant_{i}]"
        self.P = f"@a[tag=mj_{i},tag=mj_pv]"  # in the game
        self.up = f"@a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,tag=!mj_pv_tombe]"  # and on their feet
        self.of = lambda t, more="": f"@a[tag=mj_{i},tag=mj_pv,scores={{mj_eq={t.n}}}{more}]"
        self.game = f"if score {self.n('seul')} matches 0"
        self.alone = f"if score {self.n('seul')} matches 1"
        self.on = f"if score {self.n('p')} matches 2 if score {self.n('t')} matches 6.."  # teams are made
        self.me = {"selector": "@s"}  # a name in the colour of its team
        self.tick, self.second, self.load, self.zero = [], [], [], []
        self.fresh = []  # for a player who enters a game: lines run as them, before their kit
        self.gone = []  # and once they are out of it, whatever the reason

    # ------------------------------------------------------------------ small tools
    def n(self, k):
        return f"#{self.i}_{k} mj_n"

    def call(self, name):
        return f"function {self.NS}:{self.i}/{name}"

    def F(self, name, *lines):
        text = "\n".join(lines).replace("#minijeux:cassable", f"#minijeux:{self.reach}")
        self.kit.W(self.kit.fn / f"{self.i}/{name}.mcfunction", text + "\n")

    def text(self, text, col=GREY, bold=False):
        return {"text": text, "color": col, "bold": bold}

    def tell(self, sel, *parts):
        return f"tellraw {sel} " + self.SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])

    def title(self, sel, big, small, col=ROSE, stay=40, begin=5):
        big = big if isinstance(big, (dict, list)) else {"text": self.SC(big), "color": col, "bold": True}
        small = small if isinstance(small, (dict, list)) else {"text": small, "color": "white"}
        return [
            f"title {sel} times {begin} {stay} 10",
            f"title {sel} subtitle " + self.SNBT(small),
            f"title {sel} title " + self.SNBT(big),
        ]

    def sound(self, sel, what, vol=1, pitch=1):
        return f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"

    def each(self, line):
        """One line per team: line(team)."""
        return [line(t) for t in self.teams]

    def home(self):
        """As a player: back to the base of their team."""
        return [
            f"execute if score @s mj_eq matches {t.n} in {DIM} run tp @s {x} {y} {z} {yaw} 0"
            for t, b in zip(self.teams, self.g["bases"])
            for x, y, z, yaw in (b["spawn"],)
        ]

    # ------------------------------------------------------------------ the waiting room
    def waiting_room(self):
        F, n, call = self.F, self.n, self.call
        card = lambda model, col, team: horn(
            model,
            "Choisir mon équipe",
            ROSE,
            [f"Équipe : {team}", "Clic droit : changer"],
            "equipe",
        )
        F(
            "salle",  # as each player who waits
            f"execute unless entity @s[tag=mj_pv_salle] run {call('salle_entre')}",
            f'execute unless items entity @s hotbar.0 goat_horn[custom_data~{{mj:"equipe"}}] run {call("carton")}',
            f"execute if score @s mj_tir matches 1.. run {call('equipes')}",
            f"execute unless score @s mj_eq_v matches 0 run {call('choisit')}",
        )
        F(
            "salle_entre",
            "tag @s add mj_pv_salle",
            "scoreboard players set @s mj_eq 0",
            "scoreboard players set @s mj_eq_v 0",
            "scoreboard players set @s mj_tir 0",
            "scoreboard players enable @s mj_eq_v",
        )
        F(
            "carton",
            "execute if score @s mj_eq matches 0 run item replace entity @s hotbar.0 with "
            + card("white_wool", "white", "au hasard"),
            *self.each(
                lambda t: (
                    f"execute if score @s mj_eq matches {t.n} run item replace entity @s hotbar.0 with "
                    + card(f"{t.dye}_wool", t.hexa, t.name)
                )
            ),
        )
        F(
            "equipes",  # how many chose each team: the window shows it
            "scoreboard players set @s mj_tir 0",
            *self.each(
                lambda t: (
                    f"execute store result storage {self.NS}:duel e.c{t.n} int 1"
                    f" if entity @a[{self.inside[:-1]},mj_eq={t.n}}}]"
                )
            ),
            f"{call('equipes_ouvre')} with storage {self.NS}:duel e",
        )
        F(
            "equipes_ouvre",
            f"$zmenu open mj_equipe_{self.base} @s false "
            + " ".join(self.each(lambda t: f"c{t.n}:$(c{t.n})")),
        )
        told = lambda *parts: self.tell(f"@a[{self.inside}]", self.me, *parts)
        F(
            "choisit",  # 9: at random
            "scoreboard players operation @s mj_eq = @s mj_eq_v",
            f"execute unless score @s mj_eq matches 1..{len(self.teams)} run scoreboard players set @s mj_eq 0",
            "scoreboard players set @s mj_eq_v 0",
            "scoreboard players enable @s mj_eq_v",
            "execute if entity @s[team=!] run team leave @s",
            *self.each(lambda t: f"execute if score @s mj_eq matches {t.n} run team join mj_{t.key} @s"),
            call("carton"),
            "playsound ui.button.click master @s ~ ~ ~ 0.6 1.2",
            "execute if score @s mj_eq matches 0 run "
            + told(self.text(" laisse le hasard choisir son équipe.")),
            *self.each(
                lambda t: (
                    f"execute if score @s mj_eq matches {t.n} run "
                    + told(self.text(" rejoint l'équipe "), self.text(t.name, t.hexa), self.text("."))
                )
            ),
        )
        self.tick += [
            f"execute if score {n('p')} matches 0..1 as @a[{self.inside}] at @s run {call('salle')}",
            f"execute if score {n('p')} matches 2 if score {n('t')} matches ..4 as @a[{self.inside}] at @s run {call('salle')}",
        ]
        F(
            "attente",  # the seconds before the draw, when a friend came during a training
            f"scoreboard players operation #a mj_n = {n('t')}",
            "scoreboard players operation #a mj_n %= #20 mj_n",
            "execute unless score #a mj_n matches 0 run return 0",
            "scoreboard players set #a mj_n 0",
            f"scoreboard players operation #a mj_n -= {n('t')}",
            "scoreboard players operation #a mj_n /= #20 mj_n",
            f"title @a[{self.inside}] actionbar "
            + self.SNBT(
                [
                    "",
                    {"text": self.SC("la partie commence dans") + " ", "color": "white"},
                    {"score": {"name": "#a", "objective": "mj_n"}, "color": ROSE, "bold": True},
                ]
            ),
            self.sound(f"@a[{self.inside}]", "block.note_block.hat", 0.8, 1.4),
        )

    # ------------------------------------------------------------------ start
    def draw(self):
        F, n, call, i, T = self.F, self.n, self.call, self.i, len(self.teams)
        keep = ("t", "seul", "e", *(f"{k}_{t.n}" for t in self.teams for k in ("en", "nb", "seuls")))
        F(
            "pret",  # the arena calls it when the countdown starts
            *[f"scoreboard players set {n(k)} 0" for k in keep],
            call("remise"),
            f"schedule clear {self.NS}:{i}/sortie",
            f"execute if score {n('sale')} matches 1 run {call('nettoie')}",
        )
        F(
            "depart",
            f"scoreboard players set {n('retard')} 0",
            f"execute if score {n('sale')} matches 1 run scoreboard players set {n('retard')} 1",
            call("pret"),
            f"execute unless score {n('mode')} matches 1.. run {call(f'mode_{self.most}')}",
            # a training left its blocks: time to clean before the draw
            f"execute if score {n('retard')} matches 1 run scoreboard players set {n('t')} -40",
            *[
                f"tag {self.here} remove mj_pv_{k}"
                for k in ("mort", "attend", "tombe", "classe", "regarde", "fini")
            ],
            f"tag {self.here} remove mj_pv",
            "scoreboard players add #no mj_n 1",
            f"scoreboard players operation {n('no')} = #no mj_n",
        )
        count = lambda t: f"@a[tag=mj_vivant_{i},scores={{mj_eq={t.n}}}]"
        F(
            "tirage",
            f"scoreboard players set {n('sale')} 1",
            f"execute store result score #n mj_n if entity {self.playing}",
            f"execute if score #n mj_n matches 1 run scoreboard players set {n('seul')} 1",
            f"execute as {self.playing} unless score @s mj_eq matches 1..{T} run scoreboard players set @s mj_eq 0",
            # friends who chose the same team, and nobody else yet: they train together
            *[
                line
                for t in self.teams
                for line in (
                    f"execute store result score #c{t.n} mj_n if entity {count(t)}",
                    f"execute if score {n('libre')} matches 0 if score #n mj_n <= {n('mode')} if score #c{t.n} mj_n = #n mj_n run scoreboard players set {n('seul')} 1",
                )
            ],
            # the size of a team: the one they came for, or more if there are too many of them
            "scoreboard players operation #s mj_n = #n mj_n",
            f"scoreboard players add #s mj_n {T - 1}",
            f"scoreboard players operation #s mj_n /= #{T} mj_n",
            f"scoreboard players operation #s mj_n > {n('mode')}",
            # a team never takes more than half of the players, nor more than that size but in an evening
            "scoreboard players operation #cap mj_n = #n mj_n",
            f"execute {self.game} run scoreboard players add #cap mj_n 1",
            f"execute {self.game} run scoreboard players operation #cap mj_n /= #2 mj_n",
            f"execute if score {n('libre')} matches 0 run scoreboard players operation #cap mj_n < #s mj_n",
            *self.each(lambda t: f"execute if score #c{t.n} mj_n > #cap mj_n run {call(f'excede_{t.n}')}"),
            *self.each(lambda t: f"scoreboard players operation #s mj_n > #c{t.n} mj_n"),
            f"scoreboard players operation {n('taille')} = #s mj_n",
            "scoreboard players operation #k mj_n = #n mj_n",  # how many teams that makes
            "scoreboard players operation #k mj_n += #s mj_n",
            "scoreboard players remove #k mj_n 1",
            "scoreboard players operation #k mj_n /= #s mj_n",
            f"execute {self.game} if score #k mj_n matches ..1 run scoreboard players set #k mj_n 2",
            "scoreboard players set #m mj_n 0",
            *self.each(
                lambda t: (
                    f"execute if score #c{t.n} mj_n matches 1.. run {call(f'compte_{t.n}')}"
                )  # chosen: it plays
            ),
            *self.each(
                lambda t: (
                    f"execute if score {n(f'en_{t.n}')} matches 0 if score #m mj_n < #k mj_n run {call(f'compte_{t.n}')}"
                )
            ),
            f"scoreboard players operation {n('total')} = #m mj_n",
            f"execute as @a[tag=mj_vivant_{i},scores={{mj_eq=0}},sort=random] run {call('range')}",
            call("ouverture"),
            f"execute as {self.playing} at @s run {call('entre')}",
            f"scoreboard players set {n('e')} 1",
            f"execute {self.alone} if score #n mj_n matches 1 run "
            + self.tell(self.here, self.text("La partie commence dès qu'un autre joueur arrive.")),
        )
        for t in self.teams:
            F(
                f"excede_{t.n}",
                f"scoreboard players set @a[tag=mj_vivant_{i},scores={{mj_eq={t.n}}},sort=random,limit=1] mj_eq 0",
                f"scoreboard players remove #c{t.n} mj_n 1",
                f"execute if score #c{t.n} mj_n > #cap mj_n run {call(f'excede_{t.n}')}",
            )
            F(
                f"compte_{t.n}",
                f"scoreboard players set {n(f'en_{t.n}')} 1",
                "scoreboard players add #m mj_n 1",
            )
        # as a player without a team: the smallest of those that play
        F(
            "range",
            "scoreboard players set #a mj_n 99",
            *self.each(
                lambda t: (
                    f"execute if score {n(f'en_{t.n}')} matches 1 run scoreboard players operation #a mj_n < #c{t.n} mj_n"
                )
            ),
            *self.each(
                lambda t: (
                    f"execute if score {n(f'en_{t.n}')} matches 1 if score #c{t.n} mj_n = #a mj_n run return run {call(f'range_{t.n}')}"
                )
            ),
        )
        for t in self.teams:
            F(
                f"range_{t.n}",
                f"scoreboard players set @s mj_eq {t.n}",
                f"scoreboard players add #c{t.n} mj_n 1",
            )
        F(
            "entre",  # as each player, once their team is known
            call("neuf"),
            call("rejoue"),
            *self.each(
                lambda t: (
                    f"execute if score @s mj_eq matches {t.n} run "
                    + self.title("@s", f"équipe {t.name}", self.g["duel"]["goal"], t.hexa, 60)[1]
                )
            ),
            *self.each(
                lambda t: (
                    f"execute if score @s mj_eq matches {t.n} run "
                    + self.title("@s", f"équipe {t.name}", self.g["duel"]["goal"], t.hexa, 60)[2]
                )
            ),
        )
        F(
            "arrive",  # somebody enters while the game is on
            f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
            f"execute if score @s mj_pv_no = {n('no')} run return run {call('revenu')}",
            f"execute {self.alone} if score {n('p')} matches 2 run return run {call('rejoint')}",
            "scoreboard players set @s mj_eq 0",
            call("tard"),  # the rules say which team still takes somebody
            f"execute if score @s mj_eq matches 1.. at @s run return run {call('renfort')}",
            "tag @s add mj_pv_regarde",
            call("regarde"),
        )
        F(
            "revenu",  # back from a lost connection: the same team, if it still takes its players back
            "scoreboard players operation @s mj_eq = @s mj_pv_eq",
            *self.each(
                lambda t: (
                    f"execute if score @s mj_eq matches {t.n} if score {n(f'en_{t.n}')} matches 1"
                    + (f" if score {n(f'lit_{t.n}')} matches 1" if self.final else "")
                    + f" run return run {call('retour')}"
                )
            ),
            "scoreboard players set @s mj_eq 0",
            "tag @s add mj_pv_regarde",
            call("regarde"),
        )
        F(
            "rejoint",  # the training becomes a game
            f"tag @s add mj_vivant_{i}",
            self.tell(self.here, self.me, self.text(" arrive : la partie commence !")),
            f"execute as {self.playing} run {call('attend_salle')}",
            f"function {self.NS}:phase/{i}_2",
            f"scoreboard players set {n('t')} -{20 * GATHER}",
        )
        wx, wy, wz = self.g["wait"]
        F(
            "attend_salle",
            "gamemode adventure @s",
            "clear @s",
            "effect clear @s",
            "tag @s add mj_pv_salle",  # friends keep the team they chose
            "scoreboard players set @s mj_eq_v 0",
            "scoreboard players set @s mj_tir 0",
            "scoreboard players enable @s mj_eq_v",
            f"execute in {DIM} run tp @s {wx + 0.5} {wy} {wz + 0.5}",
        )
        F(
            "retour",
            self.tell(self.here, self.me, self.text(" est de retour.")),
            call("rejoue"),
        )
        F(
            "renfort",
            call("neuf"),
            call("rejoue"),
            *self.each(
                lambda t: (
                    f"execute if score @s mj_eq matches {t.n} run "
                    + self.tell(
                        self.here,
                        self.me,
                        self.text(" arrive en renfort dans l'équipe "),
                        self.text(t.name, t.hexa),
                        self.text("."),
                    )
                )
            ),
        )
        F(
            "petite",  # the smallest of the teams marked #o1.. : their number in mj_eq
            "scoreboard players set #a mj_n 99",
            *[
                line
                for t in self.teams
                for line in (
                    f"execute store result score #c{t.n} mj_n if entity {self.of(t)}",
                    f"execute if score #c{t.n} mj_n >= {n('taille')} run scoreboard players set #o{t.n} mj_n 0",
                    f"execute if score #o{t.n} mj_n matches 1 run scoreboard players operation #a mj_n < #c{t.n} mj_n",
                )
            ],
            *self.each(
                lambda t: (
                    f"execute if score #o{t.n} mj_n matches 1 if score #c{t.n} mj_n = #a mj_n run return run scoreboard players set @s mj_eq {t.n}"
                )
            ),
        )

    def entering(self):
        F, call, i = self.F, self.call, self.i
        F(
            "rejoue",  # into the game, at the start or back from a lost connection
            *[
                f"tag @s remove mj_pv_{k}"
                for k in ("mort", "attend", "tombe", "classe", "regarde", "fini", "salle")
            ],
            "tag @s add mj_pv",
            f"tag @s add mj_vivant_{i}",
            *[f"scoreboard players set @s mj_pv_{k} 0" for k in ("par", "quand", "neuf")],
            *self.each(lambda t: f"execute if score @s mj_eq matches {t.n} run team join mj_{t.key} @s"),
            "attribute @s attack_damage base set 1",  # the arena gives two to a bare hand
            "attribute @s attack_speed base set 1024",  # every blow at full strength, as before 1.9
            f"attribute @s attack_knockback base set {PUSH}",
            "title @s times 5 60 10",
            call("revient"),
        )

    def watching(self):
        F = self.F
        vx, vy, vz, yaw, pitch = self.g["view"]
        F(
            "repose",  # who fell as the game ended: above it, and still reading who won
            "gamemode spectator @s",
            f"execute in {DIM} run tp @s {vx} {vy} {vz} {yaw} {pitch}",
        )
        F(
            "regarde",
            "gamemode spectator @s",
            "scoreboard players set @s mj_tenu 0",
            f"execute in {DIM} run tp @s {vx} {vy} {vz} {yaw} {pitch}",
            *self.title("@s", "tu regardes", "vole où tu veux pour suivre la partie"),
            f"function {self.NS}:spectre/aide",
        )

    # ------------------------------------------------------------------ deaths
    def dying(self):
        """More lines as somebody who dies, where it happens."""
        return []

    def deaths(self):
        F, n, call, i = self.F, self.n, self.call, self.i
        vx, vy, vz, yaw, pitch = self.g["view"]
        killer = "@a[tag=mj_pv_tueur,limit=1]"
        F(
            "mort",  # the arena calls it while the player dies
            "execute unless entity @s[tag=mj_pv,tag=!mj_pv_mort,tag=!mj_pv_tombe] run return 0",
            "scoreboard players set #vide mj_n 0",
            call("tue"),
            "tag @s add mj_pv_tombe",  # treated once they are alive again
        )
        F(
            "vide",  # past the edge of the map: no real death, nothing to wait for
            "scoreboard players set #vide mj_n 1",
            call("tue"),
            f"scoreboard players set @s mj_pv_neuf {MEMORY}",
            call("attend"),
        )
        F(
            "tue",  # who gets the credit, and what everybody reads
            *self.dying(),
            "scoreboard players set #par mj_n 0",
            "execute if score @s mj_pv_quand matches 1.. run scoreboard players operation #par mj_n = @s mj_pv_par",
            # the last blow is only known this way; after a fall, the game still names who caused that one
            "execute unless score @s mj_pv_neuf matches 1.. on attacker if entity @s[type=player,tag=mj_pv] run scoreboard players operation #par mj_n = @s mj_pv_id",
            "execute if score #par mj_n = @s mj_pv_id run scoreboard players set #par mj_n 0",
            "scoreboard players set @s mj_pv_quand 0",
            "tag @a remove mj_pv_tueur",
            f"execute if score #par mj_n matches 1.. as {self.P} if score @s mj_pv_id = #par mj_n run tag @s add mj_pv_tueur",
            "scoreboard players set #final mj_n 0",
            *(
                [
                    f"execute {self.game} if score @s mj_eq matches {t.n} if score {n(f'lit_{t.n}')} matches 0 run scoreboard players set #final mj_n 1"
                    for t in self.teams
                ]
                if self.final
                else []
            ),
            f"execute if entity {killer} run return run {call('tue_par')}",
            call("tue_seul"),
        )
        said = lambda cond, *parts: [
            f"execute {cond} if score #final mj_n matches 0 run "
            + self.tell(self.here, *parts, self.text(".")),
            f"execute {cond} if score #final mj_n matches 1 run "
            + self.tell(self.here, *parts, self.text(".  "), self.text(self.SC("éliminé !"), YELLOW, True)),
        ]
        F(
            "tue_par",
            *said(
                "if score #vide mj_n matches 0", self.me, self.text(" a été tué par "), {"selector": killer}
            ),
            *said(
                "if score #vide mj_n matches 1",
                self.me,
                self.text(" a été jeté dans le vide par "),
                {"selector": killer},
            ),
            f"scoreboard players add {killer} mj_pv_tues 1",
            f"execute if score #final mj_n matches 1 run scoreboard players add {killer} mj_pv_finaux 1",
            f"execute as {killer} at @s run playsound entity.experience_orb.pickup master @s ~ ~ ~ 0.8 1",
            call("butin"),  # as the victim: what the killer takes
            f"tag {killer} remove mj_pv_tueur",
        )
        F(
            "tue_seul",
            *said("if score #vide mj_n matches 0", self.me, self.text(" est mort")),
            *said("if score #vide mj_n matches 1", self.me, self.text(" est tombé dans le vide")),
        )
        F(
            "attend",  # as somebody who fell, alive again
            "tag @s remove mj_pv_tombe",
            "effect clear @s",
            call("perd"),  # what a death takes away
            *(
                [
                    f"execute {self.game} if score @s mj_eq matches {t.n} if score {n(f'lit_{t.n}')} matches 0 run return run {call('elimine')}"
                    for t in self.teams
                ]
                if self.final
                else []
            ),
            *(
                [
                    "tag @s add mj_pv_mort",
                    "tag @s add mj_pv_attend",
                    "gamemode spectator @s",
                    f"execute in {DIM} run tp @s {vx} {vy} {vz} {yaw} {pitch}",
                    f"scoreboard players set @s mj_pv_re {20 * self.wait}",
                    call("rebours"),
                ]
                if self.wait
                else [call("revient")]
            ),
        )
        if self.final:
            F(
                "elimine",
                "tag @s add mj_pv_mort",
                "tag @s add mj_pv_fini",
                "scoreboard players set @s mj_pv_eq 0",  # leaving and coming back changes nothing
                "scoreboard players set @s mj_pv_re -1",
                "gamemode spectator @s",
                f"execute in {DIM} run tp @s {vx} {vy} {vz} {yaw} {pitch}",
                f"function {self.NS}:spectre/debut",
                f"scoreboard players set {n('juge')} 1",
            )
        F(
            "rebours",  # each tick while they wait
            *[
                line
                for s in range(self.wait, 0, -1)
                for line in (
                    f"execute if score @s mj_pv_re matches {20 * s} run title @s times 0 25 5",
                    f"execute if score @s mj_pv_re matches {20 * s} run title @s subtitle "
                    + self.SNBT(
                        {"text": f"tu reviens dans {s} seconde{'s' if s > 1 else ''}", "color": "white"}
                    ),
                    f"execute if score @s mj_pv_re matches {20 * s} run title @s title "
                    + self.SNBT({"text": self.SC("tu es mort"), "color": RED, "bold": True}),
                )
            ],
            "scoreboard players remove @s mj_pv_re 1",
            f"execute if score @s mj_pv_re matches 0 run {call('revient')}",
        )
        F(
            "revient",
            "tag @s remove mj_pv_mort",
            "tag @s remove mj_pv_attend",
            "gamemode adventure @s",
            "effect clear @s",
            "effect give @s instant_health 1 10 true",
            f"effect give @s resistance {SHIELD} 4 true",
            "effect give @s saturation 1 10 true",
            "scoreboard players set @s mj_pv_quand 0",
            *self.home(),
            call("dote"),
            f"item replace entity @s armor.body with {LIFTED}",
            "execute at @s run playsound entity.illusioner.mirror_move master @s ~ ~ ~ 0.5 1.4",
        )
        x1, _, z1, x2, _, z2 = self.g["area"]
        F(
            "partie",
            f"scoreboard players add {n('t')} 1",
            *([f"execute if score {n('t')} matches ..-1 run {call('attente')}"] if self.teams else []),
            f"execute unless score {n('t')} matches 0..1 as @a[{self.inside},tag=!mj_vivant_{i},tag=!mj_pv_regarde] at @s run {call('arrive')}",
            f"execute if score {n('t')} matches 5 run {call('tirage')}",
            f"execute if score {n('t')} matches ..5 run return 0",
            f"execute as @e[type=player,tag=mj_{i},tag=mj_pv_tombe] at @s run {call('attend')}",
            # past the bottom or the sides
            f"execute as {self.up} at @s if entity @s[y=-64,dy={self.g['low'] + 63}] run {call('vide')}",
            f"execute as {self.up} at @s unless entity @s[x={x1},y=-64,z={z1},dx={x2 - x1},dy=400,dz={z2 - z1}] run {call('vide')}",
            f"execute as @a[tag=mj_{i},tag=mj_pv_mort,scores={{mj_pv_re=1..}}] at @s run {call('rebours')}",
            call("jeu"),
            # once everybody played this tick: the order of the players never decides who wins
            *([f"execute if score {n('juge')} matches 1.. run {call('juge')}"] if self.teams else []),
        )
        F(
            "apres",  # the game is over: nobody may be hurt, or lost
            f"execute as @e[type=player,tag=mj_{i},tag=mj_pv_tombe] at @s run {call('repose')}",
            f"tag @e[type=player,tag=mj_{i}] remove mj_pv_tombe",
            f"execute as {self.up} at @s if entity @s[y=-64,dy={self.g['low'] + 63}] run {call('repose')}",
        )
        self.tick += [
            f"execute if score {n('p')} matches 2 run {call('partie')}",
            f"execute if score {n('p')} matches 3 run {call('apres')}",
        ]

    # ------------------------------------------------------------------ the map between two games
    def mending(self, lines):
        """Those blocks laid again; in structures when they are many, for each command stays in memory."""
        if len(lines) < 600:
            return lines
        first, blocks, last = structures.split(lines)
        pieces, alone = structures.cut(blocks)
        last += [f"setblock {x} {y} {z} {block}" for (x, y, z), block in alone.items()]
        for k, piece in enumerate(pieces):
            corner, file = structures.structure(piece)
            self.kit.structure(f"repare/{self.base}_{k}").write_bytes(file)
            first.append(
                "place template {}:repare/{}_{} {} {} {} none none 1.0 0 strict".format(
                    self.NS, self.base, k, *corner
                )
            )
        return first + last

    def cleaning(self):
        F, n, call = self.F, self.n, self.call
        x1, y1, z1, x2, y2, z2 = self.g["area"]
        tops = list(range(y2 + 4, y1 - 5, -SLICE))
        F(
            "nettoie",
            f"scoreboard players set {n('sale')} 0",
            f"execute in {DIM} run kill @e[type=item,x={x1 - 8},y=0,z={z1 - 8},dx={x2 - x1 + 16},dy=300,dz={z2 - z1 + 16}]",
            f"execute in {DIM} run kill @e[type=tnt,tag=mj_mine,x={x1 - 8},y=0,z={z1 - 8},dx={x2 - x1 + 16},dy=300,dz={z2 - z1 + 16}]",
            call("menage_0"),
        )
        for k, y in enumerate(tops):
            following = f"menage_{k + 1}" if k + 1 < len(tops) else "repare"
            F(
                f"menage_{k}",
                f"execute in {DIM} run fill {x1 - 6} {y - SLICE + 1} {z1 - 6} {x2 + 6} {y} {z2 + 6} air replace #{self.NS}:posable",
                f"schedule function {self.NS}:{self.i}/{following} 1t",
            )
        F(
            "repare",  # what players replaced without breaking it, and what they are meant to break
            f"execute in {DIM} positioned {self.g['x']} 0 0 run function {self.NS}:{self.base}/repare_ici",
        )
        cells = {
            **self.g.get("bridge", {}),
            **{
                k: b
                for k, b in self.kit.map.items()
                if self.builds
                and b.split("[")[0] in SOFT
                or b.split("[")[0].endswith(MOVED)
                or "berries=true" in b
            },
        }
        if self.base == self.i:  # the same for all the rooms
            F("repare_ici", *self.kit.relative(self.mending(self.kit.commands(cells, "stone")), self.g["x"]))
        # nothing may be built on a spawn, a shop or a generator, nor above the limit
        zones, high = self.g["duel"]["clear"], f"~-6 {y2 + 1} ~-6 ~6 {y2 + 7} ~6"
        F(
            "degage",
            *[f"fill {a} {b} {c} {d} {e} {f} air replace #{self.NS}:posable" for a, b, c, d, e, f in zones],
            f"execute as {self.up} at @s if entity @s[y={y2 - 4},dy=80] run fill {high} air replace #{self.NS}:posable",
        )
        back = f"run function {self.NS}:duel/reprend"
        near = lambda a, b, c, d, e, f: (
            f"x={a - REACH},y={b - REACH},z={c - REACH},"
            f"dx={d - a + 2 * REACH},dy={e - b + 2 * REACH},dz={f - c + 2 * REACH}"
        )
        F(
            "pose",  # as who placed something since the last tick: gone at once if it may not stand there
            f"execute if score @s mj_pose matches 2.. run {call('degage')}",
            "scoreboard players set @s mj_pose 0",
            *[
                f"execute if entity @s[{near(*zone)}] {back} "
                f'{{ou:"{" ".join(map(str, zone))}",casse:"{self.reach}"}}'
                for zone in zones
            ],
            f'execute if entity @s[y={y2 - 4},dy=80] {back} {{ou:"{high}",casse:"{self.reach}"}}',
        )
        self.tick.append(
            f"execute if score {n('p')} matches 2 as @a[tag=mj_{self.i},tag=mj_pv,scores={{mj_pose=1..}}] at @s run {call('pose')}"
        )
        # what is left by two friends on the same tick, or by an explosion; not before « pose » gave its block back
        self.second.append(
            f"execute if score {n('p')} matches 2 unless entity @a[tag=mj_{self.i},scores={{mj_pose=1..}}]"
            f" in {DIM} run {call('degage')}"
        )

    # ------------------------------------------------------------------ the end
    def ending(self):
        F, call = self.F, self.call
        for t in self.teams:
            F(
                f"gagne_{t.n}",
                f"scoreboard players set {self.of(t)} mj_place 1",
                f"tag {self.of(t)} add mj_pv_classe",
                *self.title(self.here, f"équipe {t.name}", "gagne la partie !", t.hexa, 90),
                f"execute as {self.of(t)} at @s run particle firework ~ ~2 ~ 1 1 1 0.15 80",
                call("fin"),
            )
        F(
            "egalite",
            *self.title(self.here, "égalité", "personne ne gagne cette partie", YELLOW, 90),
            call("fin"),
        )

    def closing(self):
        """Whatever the reason: the best players, then everybody back to the lobby."""
        F, n, call, i = self.F, self.n, self.call, self.i
        F(
            "fin",
            f"function {self.NS}:phase/{i}_3",
            f"scoreboard players set {n('e')} 9",
            call("palmares"),
            f"effect give {self.up} resistance 15 4 true",
            f"effect give {self.up} regeneration 15 4 true",
            f"clear {self.up}",
            self.sound(self.here, "ui.toast.challenge_complete", 0.6, 1.2),
            f"tellraw {self.here} "
            + self.SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
            f"schedule function {self.NS}:{i}/sortie 160t",
        )
        F("sortie", f"execute as {self.here} at @s run {self.kit.leave}")
        # the three best, one after the other
        F(
            "palmares",
            f"execute unless entity @a[tag=mj_{i},tag=mj_pv,scores={{mj_pv_tues=1..}}] run return 0",
            self.tell(self.here, self.text("Les plus redoutables :", YELLOW)),
            f"tag {self.P} remove mj_pv_vu",
            *[
                line
                for k in (1, 2, 3)
                for line in (
                    "scoreboard players set #a mj_n 0",
                    f"execute as @a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_vu] run scoreboard players operation #a mj_n > @s mj_pv_tues",
                    f"execute if score #a mj_n matches 1.. as @a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_vu,sort=arbitrary] if score @s mj_pv_tues = #a mj_n run tag @s add mj_pv_moi",
                    f"execute as @a[tag=mj_pv_moi,limit=1] run {call('palmares_ligne')}",
                    "tag @a remove mj_pv_moi",
                )
            ],
            f"tag {self.P} remove mj_pv_vu",
        )
        F(
            "palmares_ligne",
            "tag @s add mj_pv_vu",
            *[
                f"execute if score @s mj_pv_tues matches {how} run tellraw {self.here} "
                + self.SNBT(
                    [
                        "",
                        {"text": "   "},
                        self.me,
                        self.text("  "),
                        {"score": {"name": "@s", "objective": "mj_pv_tues"}, "color": "white", "bold": True},
                        self.text(word),
                    ]
                )
                for how, word in (("..1", " élimination"), ("2..", " éliminations"))
            ],
        )
        F(
            "oublie",  # out of the game, whatever the reason
            *[
                f"tag @s remove mj_pv_{k}"
                for k in (
                    "mort",
                    "attend",
                    "tombe",
                    "classe",
                    "regarde",
                    "fini",
                    "salle",
                    "vu",
                    "tueur",
                    "moi",
                )
            ],
            "tag @s remove mj_pv",
            f"function {self.NS}:duel/critique_fin",
            "attribute @s attack_speed base reset",
            "attribute @s attack_knockback base reset",
            "item replace entity @s armor.body with air",
            call("rend"),
            "scoreboard players set @s mj_eq 0",
            *self.each(lambda t: f"execute if entity @s[team=mj_{t.key}] run team leave @s"),
        )
        F("sort", call("oublie"), "scoreboard players reset @s mj_pv_id", "effect clear @s")
        # the way out, in the last slot: not put back during a game, an inventory is short
        F("lit_sortie", f"item replace entity @s hotbar.8 with {self.kit.exit}")

    # ------------------------------------------------------------------ alone, or all in the same team
    def records(self, short):
        """The best time of the challenge, alone and with friends: « record », as a player, for #u ticks."""
        F, call = self.F, self.call
        for k, (name, text) in enumerate(
            (
                (f"mj_record_{short}", "Ton meilleur temps !"),
                (f"mj_record_{short}_c", "Votre meilleur temps ensemble !"),
            ),
            1,
        ):
            self.load += [f"scoreboard objectives add {name} dummy"]
            F(
                f"record_{k}",
                f"execute if score @s {name} <= #u mj_n run return 0",
                f"scoreboard players operation @s {name} = #u mj_n",
                self.tell("@s", self.text(text, self.g["hexa"])),
            )
        F(
            "record",
            f"execute store result score #a mj_n if entity {self.P}",
            f"execute if score #a mj_n matches ..1 run return run {call('record_1')}",
            call("record_2"),
        )

    def dare(self, alone, together):
        """What the challenge is, told at its start."""
        return [
            f"execute if score #n mj_n matches {how} run " + self.tell(self.here, self.text(text, YELLOW))
            for how, text in (("..1", f"En attendant : {alone}"), ("2..", f"En attendant : {together}"))
        ]

    def against_the_clock(self, short, dare, start, left, won, again):
        """« reste » things to do as fast as possible, then once more. short: for the records; dare: what is told,
        alone and with friends; start: sets them up; left: counts them, each tick; won, again: what is told."""
        F, n, call = self.F, self.n, self.call
        self.zero += ["reste", "chrono", "refait"]
        self.records(short)
        F("defi_debut", call("cibles"), *self.dare(*dare))
        F("cibles", f"scoreboard players set {n('chrono')} 0", *start)
        F(
            "defi",  # each tick
            f"execute if score {n('refait')} matches 1.. run return run {call('defi_attend')}",
            f"scoreboard players add {n('chrono')} 1",
            *left,
            f"execute if score {n('reste')} matches 0 run {call('defi_gagne')}",
        )
        F(
            "defi_gagne",
            f"scoreboard players set {n('refait')} 120",
            f"scoreboard players operation #u mj_n = {n('chrono')}",
            f"function {self.NS}:duel/temps",
            *self.title(self.here, won, ["", {"text": "en ", "color": "white"}, TIME], GREEN, 60),
            self.sound(self.here, "ui.toast.challenge_complete", 0.6, 1.2),
            f"execute as {self.P} run {call('record')}",
        )
        F(
            "defi_attend",  # a few seconds to read the time, then once more
            f"scoreboard players remove {n('refait')} 1",
            f"execute if score {n('refait')} matches 1.. run return 0",
            call("cibles"),
            f"execute as {self.up} at @s run {call('revient')}",
            self.tell(self.here, self.text(again)),
        )
        F(
            "defi_montre",  # #m: seconds since the start, for the bar
            f"scoreboard players operation #m mj_n = {n('chrono')}",
            "scoreboard players operation #m mj_n /= #20 mj_n",
        )

    def lines(self):
        n = self.n
        self.F("remise", *[f"scoreboard players set {n(k)} 0" for k in self.zero or ["e"]])
        self.F(
            "neuf",  # a player who starts this game
            "scoreboard players add #pv_id mj_n 1",  # never the same in two rooms: an explosion knows its owner
            "scoreboard players operation @s mj_pv_id = #pv_id mj_n",
            *[f"scoreboard players set @s mj_pv_{k} 0" for k in ("tues", "finaux", "lits", "pts")],
            f"scoreboard players operation @s mj_pv_no = {n('no')}",
            "scoreboard players operation @s mj_pv_eq = @s mj_eq",
            *self.fresh,
        )
        self.F("rend", *(self.gone or ["# nothing to give back"]))  # as a player out of the game
        return dict(tick=self.tick, second=self.second, load=self.load)


class Points(Duel):
    """The first team with enough points wins (The Towers, Shiro, Hikabrain)."""

    reach = "posable"

    def __init__(self, g, kit, *, goal, wait):
        super().__init__(g, kit, wait=wait)
        F, n, call = self.F, self.n, self.call
        self.goal = goal
        self.zero += ["juge", *(f"pts_{t.n}" for t in self.teams)]
        for t in self.teams:
            F(
                f"point_{t.n}",  # as who scores
                f"scoreboard players add {n(f'pts_{t.n}')} 1",
                "scoreboard players add @s mj_pv_pts 1",
                *self.title(
                    self.here,
                    [self.me],
                    ["", self.text("marque pour l'équipe ", "white"), self.text(t.name, t.hexa)],
                    stay=35,
                ),
                self.tell(
                    self.here,
                    self.me,
                    self.text(" marque un point !  "),
                    *self.score(),
                ),
                self.sound(self.here, "entity.player.levelup", 0.8, 1.2),
                "particle firework ~ ~1 ~ 0.4 0.8 0.4 0.12 50",
                f"execute if score {n(f'pts_{t.n}')} matches {goal}.. run return run scoreboard players set {n('juge')} 1",
                call("marque"),
            )
        F(
            "juge",  # the last point, and maybe the others at the same time
            f"scoreboard players set {n('juge')} 0",
            f"execute if score {n('pts_1')} > {n('pts_2')} run return run {call('gagne_1')}",
            f"execute if score {n('pts_2')} > {n('pts_1')} run return run {call('gagne_2')}",
            self.tell(self.here, self.text("Égalité : le prochain point gagne !", YELLOW)),
            call("marque"),
        )
        F(
            "tard",  # there is always room in the smallest team
            *self.each(lambda t: f"scoreboard players set #o{t.n} mj_n 1"),
            call("petite"),
        )
        # a team with nobody left loses, once its players had the time to come back
        F(
            "presence",
            *[
                line
                for t in self.teams
                for line in (
                    f"execute store result score {n(f'nb_{t.n}')} if entity {self.of(t)}",
                    f"scoreboard players add {n(f'seuls_{t.n}')} 1",
                    f"execute if score {n(f'nb_{t.n}')} matches 1.. run scoreboard players set {n(f'seuls_{t.n}')} 0",
                )
            ],
            f"execute if score {n('nb_1')} matches 0 if score {n('nb_2')} matches 0 run return 0",
            *[
                f"execute {self.game} if score {n(f'seuls_{t.n}')} matches 30.. run return run {call(f'gagne_{3 - t.n}')}"
                for t in self.teams
            ],
        )
        F(
            "temps_ecoule",
            f"execute if score {n('pts_1')} > {n('pts_2')} run return run {call('gagne_1')}",
            f"execute if score {n('pts_2')} > {n('pts_1')} run return run {call('gagne_2')}",
            call("egalite"),
        )

    def time_left(self, most):
        """Each second, once « sec » went up: the end of the time, then m and s for the bar."""
        n, call = self.n, self.call
        level = f"if score {n('pts_1')} = {n('pts_2')}"
        return [
            f"execute {self.game} if score {n('sec')} matches {most}.. {level.replace('if', 'unless')} run {call('temps_ecoule')}",
            f"execute {self.game} if score {n('sec')} matches {most} {level} run "
            + self.tell(self.here, self.text("Égalité : le prochain point gagne !", YELLOW)),
            f"scoreboard players set #m mj_n {most}",
            f"scoreboard players operation #m mj_n -= {n('sec')}",
            "execute if score #m mj_n matches ..0 run scoreboard players set #m mj_n 0",
            f"execute {self.alone} run scoreboard players operation #m mj_n = {n('chrono')}",
            f"execute {self.alone} run scoreboard players operation #m mj_n /= #20 mj_n",
            "scoreboard players operation #s mj_n = #m mj_n",
            "scoreboard players operation #m mj_n /= #60 mj_n",
            "scoreboard players operation #s mj_n %= #60 mj_n",
        ]

    def score(self):
        a, b = self.teams
        num = lambda t: {
            "score": {"name": self.n(f"pts_{t.n}").split()[0], "objective": "mj_n"},
            "color": t.hexa,
            "bold": True,
        }
        return [num(a), self.text(" - "), num(b)]


def score_pills(h, i, alone, more=()):
    """The bar of a game of points: lines run once a second, then the pills. alone: what the challenge is."""
    red, blue = TEAMS[:2]
    score = h.pill("epees", h.raw("$(a)", red.hexa), h.seg(" - ", GREY), h.raw("$(b)", blue.hexa))
    return [*h.put(f"#{i}_pts_1", "a"), *h.put(f"#{i}_pts_2", "b"), *more], [
        ("", h.row(score, h.live)),
        (f"execute if score #{i}_seul mj_n matches 1 run ", h.row(alone, h.live)),
    ]


class Beds(Duel):
    """The last team standing wins; whoever loses their bed does not come back (BedWars, Rush)."""

    def __init__(self, g, kit, *, wait, late, short, shell, blast=False):
        """late: seconds during which a late player can still get a team of their own; short: for the records;
        shell: what surrounds the beds to break in the challenge (@: the colour of the team); blast: the beds
        only go with TNT, never by hand."""
        self.blast = blast
        if blast:
            self.reach = "posable"
        super().__init__(g, kit, wait=wait, final=True)
        F, n, call, i = self.F, self.n, self.call, self.i
        self.shell = shell
        self.zero += ["sec", "total", "juge"]
        self.zero += [f"{k}_{t.n}" for t in self.teams for k in ("lit", "mort")]
        self.challenge(short)
        for t, b in zip(self.teams, g["bases"]):
            (fx, fy, fz), (hx, hy, hz), facing = b["bed"]
            bed = lambda part: f"{t.dye}_bed[part={part},facing={facing}]"
            F(
                f"lit_{t.n}",  # both halves at once, or the game removes the first
                f"execute in {DIM} run setblock {fx} {fy} {fz} {bed('foot')} strict",
                f"execute in {DIM} run setblock {hx} {hy} {hz} {bed('head')} strict",
            )
            F(
                f"sans_lit_{t.n}",
                f"execute in {DIM} run setblock {fx} {fy} {fz} air strict",
                f"execute in {DIM} run setblock {hx} {hy} {hz} air strict",
            )
            F(
                f"ouvre_{t.n}",  # its island plays
                f"scoreboard players set {n(f'en_{t.n}')} 1",
                f"scoreboard players set {n(f'lit_{t.n}')} 1",
                f"scoreboard players set {n(f'seuls_{t.n}')} 0",
                call(f"lit_{t.n}"),
            )
            F(
                f"casse_{t.n}",  # as who just broke a bed of this colour
                f"scoreboard players set @s mj_lit_{t.n} 0",
                f"execute unless score {n(f'lit_{t.n}')} matches 1 run return 0",
                f"execute if score @s mj_eq matches {t.n} run return run {call(f'garde_{t.n}')}",
                "scoreboard players add @s mj_pv_lits 1",
                self.tell(
                    self.here,
                    self.text("Le lit de l'équipe "),
                    self.text(t.name, t.hexa, True),
                    self.text(" est détruit par "),
                    self.me,
                    self.text(" !"),
                ),
                call(f"perdu_{t.n}"),
            )
            F(
                f"garde_{t.n}",
                call(f"lit_{t.n}"),
                self.tell(
                    "@s",
                    self.text(
                        "C'est ton lit : ta TNT ne peut rien contre lui !"
                        if blast
                        else "C'est ton lit : il faut le défendre, pas le casser !",
                        RED,
                    ),
                ),
                "playsound entity.villager.no master @s ~ ~ ~ 1 1",
            )
            F(
                f"perdu_{t.n}",
                f"scoreboard players set {n(f'lit_{t.n}')} 0",
                call(f"sans_lit_{t.n}"),
                *self.title(self.of(t), "lit détruit !", "tu ne reviendras plus : défends ta vie", RED, 60),
                f"execute in {DIM} positioned {fx + 0.5} {fy + 0.5} {fz + 0.5} run particle poof ~ ~ ~ 0.6 0.4 0.6 0.08 40",
                self.sound(self.of(t), "entity.wither.death", 0.6, 1),
                self.sound(f"@a[tag=mj_{i},scores={{mj_eq=0..}}]", "entity.ender_dragon.growl", 0.5, 1.2),
            )
        F(
            "lits",  # every tick
            *[
                f"execute as @a[tag=mj_{i},tag=mj_pv,scores={{mj_lit_{t.n}=1..}}] at @s run {call(f'casse_{t.n}')}"
                for t in self.teams
            ],
        )
        if blast:
            self.blasts()
        F(
            "lits_veille",  # every second: a bed only goes by the hand of a player
            *[
                f"execute if score {n(f'lit_{t.n}')} matches 1 in {DIM} unless block {b['bed'][0][0]} {b['bed'][0][1]} {b['bed'][0][2]} {t.dye}_bed run {call(f'lit_{t.n}')}"
                for t, b in zip(self.teams, g["bases"])
            ],
        )
        F(
            "lits_places",  # at the start: one for each team that plays
            *[
                line
                for t in self.teams
                for line in (
                    f"scoreboard players set {n(f'lit_{t.n}')} 0",
                    f"scoreboard players set {self.here} mj_lit_{t.n} 0",
                    call(f"sans_lit_{t.n}"),
                    f"execute if score {n(f'en_{t.n}')} matches 1 run {call(f'ouvre_{t.n}')}",
                )
            ],
        )
        F(
            "tard",  # a free island at the beginning, then the smallest team that still has its bed
            *[
                f"execute if score {n('sec')} matches ..{late} if score {n(f'en_{t.n}')} matches 0 if score {n(f'mort_{t.n}')} matches 0 run return run {call(f'ouvre_pour_{t.n}')}"
                for t in self.teams
            ],
            *[
                line
                for t in self.teams
                for line in (
                    f"scoreboard players set #o{t.n} mj_n 0",
                    f"execute if score {n(f'en_{t.n}')} matches 1 if score {n(f'lit_{t.n}')} matches 1 run scoreboard players set #o{t.n} mj_n 1",
                )
            ],
            call("petite"),
        )
        for t in self.teams:
            F(
                f"ouvre_pour_{t.n}",
                f"scoreboard players set @s mj_eq {t.n}",
                f"scoreboard players add {n('total')} 1",
                call(f"ouvre_{t.n}"),
            )
        F(
            "equipes_restent",  # who still plays; each second, and when somebody is out
            *[
                line
                for t in self.teams
                for line in (
                    f"execute store result score {n(f'nb_{t.n}')} if entity {self.of(t, ',tag=!mj_pv_fini')}",
                    f"execute if score {n(f'nb_{t.n}')} matches 1.. run scoreboard players set {n(f'seuls_{t.n}')} 0",
                )
            ],
            f"execute {self.alone} run return 0",
            *self.each(lambda t: f"scoreboard players set #w{t.n} mj_n 0"),
            *[
                f"execute if score {n(f'en_{t.n}')} matches 1 if score {n(f'nb_{t.n}')} matches 0 run {call(f'vide_{t.n}')}"
                for t in self.teams
            ],
            f"scoreboard players set {n('reste')} 0",
            *self.each(lambda t: f"scoreboard players operation {n('reste')} += {n(f'en_{t.n}')}"),
            f"scoreboard players operation #a mj_n = {n('reste')}",
            "scoreboard players add #a mj_n 1",
            # the last ones out together: nobody is the first
            f"execute if score {n('reste')} matches 0 run scoreboard players set #a mj_n 2",
            *self.each(lambda t: f"execute if score #w{t.n} mj_n matches 1 run {call(f'sort_{t.n}')}"),
            f"execute if score {n('p')} matches 2 if score {n('reste')} matches 0 run return run {call('egalite')}",
            *self.each(
                lambda t: (
                    f"execute if score {n('p')} matches 2 if score {n('reste')} matches 1 if score {n(f'en_{t.n}')} matches 1 run return run {call(f'gagne_{t.n}')}"
                )
            ),
        )
        for t in self.teams:
            F(
                f"vide_{t.n}",  # nobody left: at once without a bed, else they may be coming back
                f"execute if score {n(f'lit_{t.n}')} matches 1 if score {n(f'seuls_{t.n}')} matches ..45 run return 0",
                f"execute if score {n(f'lit_{t.n}')} matches 1 run {call(f'perdu_{t.n}')}",
                f"scoreboard players set {n(f'en_{t.n}')} 0",
                f"scoreboard players set {n(f'mort_{t.n}')} 1",
                f"scoreboard players set #w{t.n} mj_n 1",
                self.tell(
                    self.here,
                    self.text("L'équipe "),
                    self.text(t.name, t.hexa, True),
                    self.text(" est éliminée !"),
                ),
                self.sound(self.here, "entity.lightning_bolt.thunder", 0.4, 1.4),
            )
        for t in self.teams:
            F(
                f"sort_{t.n}",  # the same place for all those out together
                f"scoreboard players operation {self.of(t)} mj_place = #a mj_n",
                # the first ones out have no place
                f"execute if score #a mj_n < {n('total')} run tag {self.of(t)} add mj_pv_classe",
            )
        F("juge", f"scoreboard players set {n('juge')} 0", call("equipes_restent"))
        F(
            "presence",  # each second
            *self.each(lambda t: f"scoreboard players add {n(f'seuls_{t.n}')} 1"),
            call("equipes_restent"),
        )
        F(
            "temps_ecoule",  # the most players alive, then the most kills
            *[
                line
                for t in self.teams
                for line in (
                    f"scoreboard players operation #v{t.n} mj_n = {n(f'nb_{t.n}')}",
                    f"scoreboard players operation #v{t.n} mj_n *= #1000 mj_n",
                    f"execute as {self.of(t)} run scoreboard players operation #v{t.n} mj_n += @s mj_pv_tues",
                    f"execute if score {n(f'en_{t.n}')} matches 0 run scoreboard players set #v{t.n} mj_n -1",
                )
            ],
            "scoreboard players set #a mj_n 0",
            *self.each(lambda t: f"scoreboard players operation #a mj_n > #v{t.n} mj_n"),
            "scoreboard players set #b mj_n 0",
            *self.each(
                lambda t: f"execute if score #v{t.n} mj_n = #a mj_n run scoreboard players add #b mj_n 1"
            ),
            f"execute if score #b mj_n matches 2.. run return run {call('egalite')}",
            *self.each(
                lambda t: f"execute if score #v{t.n} mj_n = #a mj_n run return run {call(f'gagne_{t.n}')}"
            ),
        )

    def blasts(self):
        """« souffle »: as each explosion of the tick before, wherever it was, before anybody draws a bed again."""
        F, n, call, i = self.F, self.n, self.call, self.i
        x1, y1, z1, x2, _, z2 = self.g["area"]
        BLASTS.append(f"{self.NS}:{i}/souffle")
        F(
            "souffle",
            f"execute unless entity @s[tag=mj_brise,x={x1},y={y1},z={z1},dx={x2 - x1},dy=200,dz={z2 - z1}] run return 0",
            *[
                f"execute if score {n('p')} matches 2 if score {n(f'lit_{t.n}')} matches 1"
                f" unless block {x} {y} {z} {t.dye}_bed run {call(f'saute_lit_{t.n}')}"
                for t, b in zip(self.teams, self.g["bases"])
                for x, y, z in b["bed"][:1]  # its foot: a half never stays alone
            ],
        )
        for t in self.teams:
            F(
                f"saute_lit_{t.n}",
                "scoreboard players operation #qui mj_n = @s mj_pv_id",
                "tag @a remove mj_pv_moi",
                f"execute as {self.P} if score @s mj_pv_id = #qui mj_n run tag @s add mj_pv_moi",
                f"execute if entity @a[tag=mj_pv_moi] run return run execute as @a[tag=mj_pv_moi,limit=1] at @s run {call(f'casse_{t.n}')}",
                self.tell(  # its owner is gone
                    self.here,
                    self.text("Le lit de l'équipe "),
                    self.text(t.name, t.hexa, True),
                    self.text(" a sauté !"),
                ),
                call(f"perdu_{t.n}"),
            )

    def challenge(self, short):
        """Alone, or all in the same team: the beds of the others, against the clock."""
        F, n, call = self.F, self.n, self.call
        three = len(self.teams) > 2
        what = "les trois autres lits" if three else "le lit d'en face"
        verbs = ("fais sauter", "faites sauter") if self.blast else ("casse", "cassez")
        self.against_the_clock(
            short,
            tuple(f"{verb} {what} le plus vite possible !" for verb in verbs),
            self.each(lambda t: f"execute if score {n(f'en_{t.n}')} matches 0 run {call(f'cible_{t.n}')}"),
            [
                f"scoreboard players set {n('reste')} 0",
                *self.each(
                    lambda t: (
                        f"execute if score {n(f'en_{t.n}')} matches 0 run scoreboard players operation {n('reste')} += {n(f'lit_{t.n}')}"
                    )
                ),
            ],
            "trois lits cassés !" if three else "lit détruit !",
            ("Les lits sont" if three else "Le lit est") + " de retour : encore une fois !",
        )
        for t, b in zip(self.teams, self.g["bases"]):
            (fx, y, fz), (hx, _, hz), _ = b["bed"]
            F(
                f"cible_{t.n}",  # nobody defends it: its own shell does
                f"scoreboard players set {n(f'lit_{t.n}')} 1",
                call(f"lit_{t.n}"),
                f"execute in {DIM} run fill {min(fx, hx) - 1} {y} {min(fz, hz) - 1} {max(fx, hx) + 1} {y + 1} {max(fz, hz) + 1}"
                f" {self.shell.replace('@', t.dye)} keep",
            )
