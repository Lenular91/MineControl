"""The hand lamp of the frightening games: one block of light that goes where its bearer looks.

A marker by player remembers the lit block. Every function runs in the world of the arenas, as a player for
whom ``#id mj_n`` was set when it says so. « p »: the letters of the game in its tags and scores.
"""


def item(NS, gold):
    """What stands in the hand: a horn without a sound, so that a held click does not repeat."""
    return (
        f'goat_horn[item_model="{NS}:npc/lampe",custom_name={{text:"Lampe",color:"{gold}",italic:false}},'
        'lore=[{text:"Clic droit : allumer ou éteindre",color:"gray",italic:false}],custom_data={mj:"lampe"},'
        "max_stack_size=1,max_damage=100,damage=0,"
        'instrument={sound_event:"minecraft:intentionally_empty",use_duration:.2f,range:1f,description:""},'
        f'use_cooldown={{seconds:.3f,cooldown_group:"{NS}:lampe"}},tooltip_display={{hidden_components:[instrument]}},'
        "use_effects={can_sprint:true,speed_multiplier:1f,interact_vibrations:false}]"
    )


def mine(p):
    """Marks the light of the player « #id » with the tag « ici »."""
    return f"execute as @e[type=marker,tag=mj_{p}_lum] if score @s mj_{p}_id = #id mj_n run tag @s add mj_{p}_ici"


def give(p):
    """The marker of a player who comes in, at them."""
    return (
        f'summon marker ~ ~1 ~ {{Tags:["mj_{p}_ent","mj_{p}_lum","mj_{p}_neuf"]}}',
        f"scoreboard players operation @e[type=marker,tag=mj_{p}_neuf] mj_{p}_id = @s mj_{p}_id",
        f"tag @e[type=marker,tag=mj_{p}_neuf] remove mj_{p}_neuf",
    )


def rules(F, call, NS, p, far=11):
    """« rayon » from the eyes when it shines, « eteint » when not; « sans_lampe » as who leaves the game."""
    beam = f"@e[type=marker,tag=mj_{p}_ici,limit=1]"
    F("eteint", f"execute at {beam} run fill ~ ~ ~ ~ ~ ~ air replace light")
    F(
        "rayon",
        "scoreboard players add #pas mj_n 1",
        f"execute if score #pas mj_n matches ..{far} positioned ^ ^ ^.7 if block ~ ~ ~ #{NS}:{p}_creux run return run {call('rayon')}",
        f"execute align xyz positioned ~.5 ~.5 ~.5 run {call('eclaire')}",
    )
    F(
        "eclaire",
        f"execute if entity @e[type=marker,tag=mj_{p}_ici,distance=..0.2] if block ~ ~ ~ light run return 0",
        call("eteint"),
        f"tp {beam} ~ ~ ~",
        "setblock ~ ~ ~ light[level=13] keep",
    )
    F(
        "sans_lampe",
        f"scoreboard players operation #id mj_n = @s mj_{p}_id",
        f"execute as @e[type=marker,tag=mj_{p}_lum] if score @s mj_{p}_id = #id mj_n at @s run {call('noir')}",
    )
    F("noir", "fill ~ ~ ~ ~ ~ ~ air replace light", "kill @s")
