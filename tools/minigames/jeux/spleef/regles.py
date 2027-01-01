"""Spleef: a shovel that breaks the snow and throws it."""

from moteur.commun import DIM, NS, W

# Spleef: a horn that looks like a shovel, so that a right click throws a snowball. It is no tool: digging
# with it does not count as a use, only a click does (mj_tir).
SNOW = 0.05  # seconds a throw takes: a tick, so that one throws as fast as one clicks
BALL = "entity @e[type=egg,tag=mj_neige,limit=1]"


def simple(site, _):
    """The shovel, and the snowball it throws."""
    arena_tick, fn = site.arena_tick, site.fn
    arena_tick["spleef"] += [
        f"execute if score #spleef_p mj_n matches 2 as @a[tag=mj_vivant_spleef,scores={{mj_tir=1..}}] at @s run function {NS}:spleef/lance",
        # The plugin only looks at eggs: ours has the picture of a snowball, and no chick may come out
        f"execute if score #spleef_p mj_n matches 2 in {DIM} positioned -300 100 0 run kill @e[type=chicken,distance=..60]",
    ]
    W(
        fn / "spleef/pelle.mcfunction",
        "scoreboard players set @s mj_tir 0\n"
        'give @s goat_horn[item_model="minecraft:diamond_shovel",custom_name={text:"Pelle à neige",color:"aqua",italic:false},'
        'lore=[{text:"Clic gauche : casser la neige",color:"gray",italic:false},{text:"Clic droit : lancer une boule de neige",color:"gray",italic:false}],'
        'custom_data={mj:"pelle"},max_stack_size=1,'
        'attribute_modifiers=[{type:"minecraft:block_break_speed",id:"minijeux:pelle",amount:110,operation:"add_value",slot:"mainhand"}],'
        f'instrument={{sound_event:"minecraft:intentionally_empty",use_duration:{SNOW}f,range:1f,description:""}},'
        "tooltip_display={hidden_components:[instrument,attribute_modifiers]},"
        "use_effects={can_sprint:true,speed_multiplier:1f,interact_vibrations:false}]\n",
    )
    W(
        fn / "spleef/lance.mcfunction",
        "scoreboard players set @s mj_tir 0\n"
        'execute anchored eyes positioned ^ ^ ^ run summon egg ~ ~ ~ {Tags:[mj_neige],Item:{id:"minecraft:snowball",count:1}}\n'
        "data modify entity @e[type=egg,tag=mj_neige,limit=1] Owner set from entity @s UUID\n"
        f"execute anchored eyes positioned ^ ^ ^1.5 summon marker run function {NS}:spleef/vise\n"
        "tag @e[type=egg,tag=mj_neige] remove mj_neige\n"
        "playsound entity.egg.throw master @a[tag=mj_spleef] ~ ~ ~ 0.6 1\n",
    )
    W(
        fn / "spleef/vise.mcfunction",  # as a point 1.5 blocks ahead: a tick of flight, like a real one
        "".join(
            f"execute store result score #a mj_n run data get entity @s Pos[{k}] 1000\n"
            f"execute store result score #b mj_n run data get {BALL} Pos[{k}] 1000\n"
            "scoreboard players operation #a mj_n -= #b mj_n\n"
            f"execute store result {BALL} Motion[{k}] double 0.001 run scoreboard players get #a mj_n\n"
            for k in range(3)
        )
        + "kill @s\n",
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_pr_t"), kit.feast]
