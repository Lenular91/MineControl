"""Gun Game: the rules, as functions of the data pack. The map is drawn by forges.py.

Everybody for themselves. Ten weapons, always in the same order: each opponent brought down gives the next one,
and who is brought down hand to hand loses one. The first to win with the last weapon, a fan, wins the game.
The blows, the credit of a kill and the way back are those of the duels (duels.py), without teams.
Alone, it is a race against the clock: a straw dummy for each weapon.
"""

from moteur.commun import GR
from outils.regles.duels import AIM, BLOCKS, DIM, GREEN, RED, STRIKES, TIME, YELLOW, Duel, horn
from outils.regles.efface import gone
from rendu.hud import pill, raw, row, seg

MOST = 10 * 60  # seconds; then who has the best weapon wins
WAIT = 2  # seconds before coming back
LEFT = 15  # seconds after which the last player of a game wins it
SPREAD = 13  # blocks between who comes back and everybody else, as far as possible
DUMMIES = 3  # standing at the same time, in the training
SHOT = "custom_data={{gg:{0}}},tooltip_display={{hidden_components:[attribute_modifiers,enchantments,unbreakable]}}"
SOFT = (  # what a bullet goes through
    "light[", "short_grass", "fern", "petals", "carpet", "ladder", "allium", "water", "bush", "torch", "lantern[",
    "chain", "banner", "candle", "button", "trapdoor", "_fence", "leaf_litter", "lever", "rail", "wildflowers",
)  # fmt: skip
NEVER = ("froglight", "sea_lantern", "jack_o_lantern")  # whole blocks, whatever their name


def blade(base, k, name, hurt, *, look="", more="", aim=AIM):
    """A weapon to strike with: what it does is written on it, whatever it looks like."""
    parts = [
        f'custom_name={{text:"{name}",color:"{YELLOW}",italic:false}}',
        "unbreakable={}",
        STRIKES(hurt - 1),
        BLOCKS if aim else "",  # not the long one: it is a spear
        SHOT.format(k),
        aim,
    ]
    parts += [f'item_model="{look}"'] if look else []
    parts += [more] if more else []
    return f"{base}[{','.join(filter(None, parts))}]"


def shooter(base, k, name, more):
    return (
        f'{base}[custom_name={{text:"{name}",color:"{YELLOW}",italic:false}},unbreakable={{}},'
        f"{SHOT.format(k)},{more},enchantment_glint_override=false]"
    )


def trigger(model, k, name, line, pause):
    """A weapon used with a right click, counted by the game."""
    return horn(model, name, YELLOW, [line], f"gg{k}", pause).replace(
        f'custom_data={{mj:"gg{k}"}}', f"custom_data={{gg:{k}}}"
    )


STARS = ",".join(
    f'{{shape:"{shape}",colors:[I;{colour}],has_twinkle:1b}}'
    for shape, colour in (("large_ball", 0xFF9ECF), ("star", 0xFFD65C), ("burst", 0x7FB2FF))
)
ROCKET = f"firework_rocket[fireworks={{flight_duration:1b,explosions:[{STARS}]}}]"
PIERCING = 'attack_range={max_reach:4.5f,hitbox_margin:0.2f},swing_animation={type:"stab",duration:6}'
# name, how to use it, the item, what it needs (slot, item), hand to hand?
WEAPONS = (
    ("Arquebuse", "clic droit : une balle, puis recharge", lambda k: trigger("minijeux:arquebuse", k, "Arquebuse", "Clic droit : tirer", 1.2), None, False),
    ("Katana", "frappe de près", lambda k: blade("iron_sword", k, "Katana", 7), None, True),
    ("Arbalète", "garde le clic droit, puis tire", lambda k: shooter("crossbow", k, "Arbalète", 'enchantments={"minecraft:quick_charge":3}'), ("inventory.0", "arrow 64"), False),
    ("Naginata", "frappe de loin", lambda k: blade("iron_sword", k, "Naginata", 5, look="minecraft:iron_spear", more=PIERCING, aim=""), None, True),
    ("Arc", "garde le clic droit, puis relâche", lambda k: shooter("bow", k, "Arc", 'enchantments={"minecraft:power":1}'), ("inventory.0", "arrow 64"), False),
    ("Boule de feu", "clic droit : elle explose", lambda k: trigger("fire_charge", k, "Boule de feu", "Clic droit : lancer", 0.9), None, False),
    ("Kanabo", "frappe et projette", lambda k: blade("iron_sword", k, "Kanabo", 7, look="minecraft:mace", more='enchantments={"minecraft:knockback":1},enchantment_glint_override=false'), None, True),
    ("Kunaï", "clic droit : lance vite, de pas trop loin", lambda k: trigger("minijeux:kunai", k, "Kunaï", "Clic droit : lancer", 0.5), None, False),
    ("Feu d'artifice", "garde le clic droit, puis tire", lambda k: shooter("crossbow", k, "Feu d'artifice", 'enchantments={"minecraft:quick_charge":3}'), ("weapon.offhand", ROCKET + " 64"), False),
    ("Éventail", "la dernière : gagne avec !", lambda k: blade("iron_sword", k, "Éventail", 4, look="minijeux:eventail", more='enchantments={"minecraft:knockback":1},enchantment_glint_override=false'), None, True),
)  # fmt: skip
LAST = len(WEAPONS)
NAMES = [w[0] for w in WEAPONS]
MELEE = [k for k, w in enumerate(WEAPONS, 1) if w[-1]]
GUN, BALL, KUNAI = (NAMES.index(name) + 1 for name in ("Arquebuse", "Boule de feu", "Kunaï"))
RAYS = {GUN: (160, 11, "balle"), KUNAI: (34, 5, "kunai")}  # half blocks, harm, kind of harm


def when(i):
    """What makes the bar change: the training."""
    return f"if score #{i}_seul mj_n matches 1"


class Alone(Duel):
    """A fight without teams."""

    def __init__(self, g, kit, *, wait):
        self.setting(g, kit, wait, False, ())
        self.entering()
        self.watching()
        self.deaths()
        self.closing()

    def home(self):
        return [self.call("place")]


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i, col = g["id"], g["pill"][1]
    best = pill("eventail", seg("Meilleure arme ", GR), raw("$(a)", col), seg(f"/{LAST}", GR))
    train = pill("eventail", seg("Contre la montre", col))
    return [("", row(best, kit.live)), (f"execute {when(i)} run ", row(train, kit.live))]


def rules(g, kit):
    d = Alone(g, kit, wait=WAIT)
    F, n, call, i, text, me = d.F, d.n, d.call, d.i, d.text, d.me
    NS = d.NS
    d.zero += ["e", "tete", "sec", "chrono", "reste", "refait", "seuls", "der"]
    d.fresh += ["scoreboard players set @s mj_gg_arme 1", "tag @s add mj_gg_cible", "team join mj_course @s"]
    d.gone += [
        "tag @s remove mj_gg_cible",
        "scoreboard players set @s mj_gg_arme 0",
        "execute if entity @s[team=mj_course] run team leave @s",
        "experience set @s 0 levels",
    ]
    straw = "@e[type=mannequin,tag=mj_gg_paille]"
    clear_straw = gone(straw)
    names = sorted({b.split("[")[0] for b in kit.map.values()})
    kit.data(
        f"tags/block/{i}_mur.json",
        {
            "values": [
                f"minecraft:{b}"
                for b in names
                if any(x in b for x in NEVER) or not any(x in b + "[" for x in SOFT)
            ]
        },
    )
    for kind in ("balle", "kunai"):
        kit.data(f"damage_type/{kind}.json", {"message_id": "arrow", "scaling": "never", "exhaustion": 0.0})
    d.records("gun")

    # ------------------------------------------------------------------ start
    F(
        "pret",
        *[f"scoreboard players set {n(k)} 0" for k in ("t", "seul", "e")],
        call("remise"),
        f"schedule clear {NS}:{i}/sortie",
        clear_straw,
    )
    F(
        "depart",
        call("pret"),
        *[f"tag {d.here} remove mj_pv_{k}" for k in ("mort", "attend", "tombe", "classe", "regarde", "fini")],
        f"tag {d.here} remove mj_pv",
        "scoreboard players add #no mj_n 1",
        f"scoreboard players operation {n('no')} = #no mj_n",
    )
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {d.playing}",
        f"execute if score #n mj_n matches 1 run scoreboard players set {n('seul')} 1",
        f"scoreboard players set {n('e')} 1",
        f"scoreboard players set {n('tete')} 1",
        f"execute as @a[tag=mj_vivant_{i},sort=random] at @s run {call('entre')}",
        f"execute {d.alone} run {call('defi_debut')}",
    )
    F(
        "entre",
        call("neuf"),
        call("rejoue"),
        *d.title("@s", "gun game", "chaque victoire te donne l'arme suivante", g["hexa"], 60),
    )
    F(
        "arrive",
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute {d.alone} if score {n('p')} matches 2 run return run {call('rejoint')}",
        f"tag @s add mj_vivant_{i}",
        f"execute if score @s mj_pv_no = {n('no')} if score @s mj_gg_garde matches 1.. run return run {call('retour')}",
        # who comes late starts with the weapon of the last one
        "scoreboard players set #a mj_n 99",
        f"scoreboard players operation #a mj_n < {d.P} mj_gg_arme",
        call("neuf"),
        f"execute if score #a mj_n matches 1..{LAST} run scoreboard players operation @s mj_gg_arme = #a mj_n",
        d.tell(d.here, me, text(" entre dans la mêlée.")),
        call("rejoue"),
    )
    F(
        "retour",  # back from a lost connection, one weapon less: leaving never helps
        "scoreboard players operation #a mj_n = @s mj_gg_garde",
        call("neuf"),
        "scoreboard players operation @s mj_gg_arme = #a mj_n",
        d.tell(d.here, me, text(" est de retour.")),
        call("rejoue"),
    )
    F(
        "rejoint",  # the training becomes a game
        f"tag @s add mj_vivant_{i}",
        d.tell(d.here, me, text(" arrive : la partie commence !")),
        f"execute as {d.playing} run {call('oublie')}",
        call("depart"),
    )
    spots = g["spots"]
    F(
        "place",  # as who comes back: away from the others when it can be
        "tag @s add mj_gg_moi",
        f"execute store result score #a mj_n run random value 1..{len(spots)}",
        "scoreboard players set #b mj_n 0",
        call("place_cherche"),
        "tag @s remove mj_gg_moi",
    )
    others = f"@a[tag=mj_pv,tag=!mj_pv_mort,tag=!mj_gg_moi,distance=..{SPREAD}]"
    F(
        "place_cherche",
        "scoreboard players add #b mj_n 1",
        "scoreboard players add #a mj_n 1",
        f"execute if score #a mj_n matches {len(spots) + 1}.. run scoreboard players set #a mj_n 1",
        *[
            f"execute if score #a mj_n matches {k} in {DIM} positioned {x} {y} {z}"
            f" unless entity {others} run return run tp @s {x} {y} {z} {yaw} 0"
            for k, (x, y, z, yaw) in enumerate(spots, 1)
        ],
        f"execute if score #b mj_n matches ..{len(spots)} run return run {call('place_cherche')}",
        *[  # too many players: anywhere
            f"execute if score #a mj_n matches {k} in {DIM} run tp @s {x} {y} {z} {yaw} 0"
            for k, (x, y, z, yaw) in enumerate(spots, 1)
        ],
    )

    # ------------------------------------------------------------------ the weapons
    F("dote", "clear @s", call("arme"), call("lit_sortie"))
    F(
        "arme",  # what their number says, in the first slot
        "item replace entity @s weapon.offhand with air",
        "item replace entity @s inventory.0 with air",
        "scoreboard players set @s mj_tir 0",
        "experience set @s 0 points",
        *[f"execute if score @s mj_gg_arme matches {k} run {call(f'arme_{k}')}" for k in range(1, LAST + 1)],
    )
    for k, (_, _, made, ammo, _) in enumerate(WEAPONS, 1):
        held = made(k)
        F(
            f"arme_{k}",
            f"item replace entity @s hotbar.0 with {held}",
            *([f"item replace entity @s {ammo[0]} with {ammo[1]}"] if ammo else []),
            f"experience set @s {k} levels",
        )
    F(
        "monte",  # as who just won with their weapon
        f"execute if score @s mj_gg_arme matches {LAST}.. run return run {call('gagne')}",
        "scoreboard players add @s mj_gg_arme 1",
        f"scoreboard players operation {n('tete')} > @s mj_gg_arme",
        call("arme"),
        "effect give @s instant_health 1 10 true",
        *[
            line
            for k, (name, how, *_) in enumerate(WEAPONS, 1)
            for line in (
                f"execute if score @s mj_gg_arme matches {k} run title @s times 0 30 8",
                f"execute if score @s mj_gg_arme matches {k} run title @s subtitle "
                + d.SNBT({"text": how, "color": "white"}),
                f"execute if score @s mj_gg_arme matches {k} run title @s title "
                + d.SNBT({"text": d.SC(name), "color": YELLOW, "bold": True}),
            )
        ],
        "playsound entity.player.levelup master @s ~ ~ ~ 0.6 1.6",
        f"execute if score @s mj_gg_arme matches {LAST} {d.game} run {call('derniere')}",
    )
    F(
        "derniere",
        d.tell(
            d.here,
            me,
            text(" tient "),
            text("l'éventail", YELLOW, True),
            text(" : une victoire et c'est fini !"),
        ),
        d.sound(d.here, "block.bell.use", 1, 0.8),
    )
    killer = "@a[tag=mj_pv_tueur,limit=1]"
    F(
        "butin",  # as who was brought down; the killer still holds what did it
        "scoreboard players set #melee mj_n 0",
        *[
            f"execute if score #vide mj_n matches 0 if score {killer} mj_gg_arme matches {k} run scoreboard players set #melee mj_n 1"
            for k in MELEE
        ],
        f"execute if score #melee mj_n matches 1 if score @s mj_gg_arme matches 2.. run {call('descend')}",
        f"execute as {killer} at @s run {call('monte')}",
    )
    F(
        "descend",
        "scoreboard players remove @s mj_gg_arme 1",
        d.tell("@s", text("Battu au corps à corps : tu perds une arme.", RED)),
    )
    F("perd", "# a death takes nothing else")

    # ------------------------------------------------------------------ shots
    F(
        "tire",  # as who used a right click
        "scoreboard players set @s mj_tir 0",
        f"execute if score @s mj_gg_arme matches {BALL} run return run function {NS}:duel/lance",
        *[f"execute if score @s mj_gg_arme matches {k} run return run {call(f'tire_{k}')}" for k in RAYS],
    )
    for k, (far, _, _) in RAYS.items():
        F(
            f"tire_{k}",
            "tag @s add mj_gg_moi",
            f"scoreboard players set #pas mj_n {far}",
            f"playsound {'entity.firework_rocket.blast' if k == GUN else 'entity.arrow.shoot'} master @a[distance=..48] ~ ~ ~ {'1.4 0.6' if k == GUN else '0.7 1.7'}",
            *(
                [
                    "execute anchored eyes positioned ^-.3 ^-.2 ^1.2 run particle smoke ~ ~ ~ 0.05 0.05 0.05 0.02 12",
                    "playsound entity.generic.explode master @a[distance=..48] ~ ~ ~ 0.25 1.9",
                ]
                if k == GUN
                else []
            ),
            f"execute anchored eyes positioned ^ ^ ^ run {call(f'rayon_{k}')}",
            "tag @s remove mj_gg_moi",
        )
    for k, (far, hurt, kind) in RAYS.items():
        # two boxes of one block that share the 0.4 in their middle, as for the arrows of Murder
        met = (
            "execute positioned ~-.8 ~-.8 ~-.8 as @e[tag=mj_gg_cible,tag=!mj_pv_mort,tag=!mj_gg_moi,dx=0,dy=0,dz=0]"
            " positioned ~.6 ~.6 ~.6 if entity @s[dx=0,dy=0,dz=0] run return run"
        )
        F(
            f"rayon_{k}",
            "scoreboard players remove #pas mj_n 1",
            f"{met} {call(f'atteint_{k}')}",
            f"execute if block ~ ~ ~ #{NS}:{i}_mur run return run {call('mur')}",
            f"execute if score #pas mj_n matches ..{far - 4} run particle {'crit' if k == GUN else 'enchanted_hit'} ~ ~ ~ 0 0 0 0 1 force @a[distance=..60]",
            f"execute if score #pas mj_n matches 1.. positioned ^ ^ ^.5 run return run {call(f'rayon_{k}')}",
        )
        F(
            f"atteint_{k}",  # as who was hit
            f"damage @s {hurt} {NS}:{kind} by @a[tag=mj_gg_moi,limit=1]",
            "execute as @a[tag=mj_gg_moi,limit=1] at @s run playsound entity.arrow.hit_player master @s ~ ~ ~ 0.6 1",
        )
    F(
        "mur",
        "particle poof ~ ~ ~ 0.05 0.05 0.05 0.02 4",
        "playsound block.stone.hit master @a[distance=..16] ~ ~ ~ 0.8 0.8",
    )

    # ------------------------------------------------------------------ alone: the dummies
    F(
        "defi_debut",
        clear_straw,
        f"scoreboard players set {n('chrono')} 0",
        f"scoreboard players set {d.P} mj_gg_arme 1",
        d.tell(d.here, text("La partie commence dès qu'un autre joueur arrive.")),
        d.tell(
            d.here,
            text("En attendant : abats un mannequin avec chaque arme, le plus vite possible !", YELLOW),
        ),
        *[call("mannequin")] * DUMMIES,
    )
    F(
        "mannequin",  # one more, somewhere free
        f"execute store result score #a mj_n run random value 1..{len(g['straw'])}",
        "scoreboard players set #b mj_n 0",
        call("mannequin_cherche"),
    )
    what = lambda yaw: (
        "{Tags:[mj_gg_paille,mj_gg_cible],immovable:1b,hide_description:1b,"
        f'Rotation:[{yaw}f,0f],Health:14f,attributes:[{{id:"minecraft:max_health",base:14d}}],'
        'equipment:{head:{id:"minecraft:carved_pumpkin",count:1},'
        'chest:{id:"minecraft:leather_chestplate",count:1,components:{"minecraft:dyed_color":14329120}},'
        'legs:{id:"minecraft:leather_leggings",count:1,components:{"minecraft:dyed_color":12095520}}}}'
    )
    F(
        "mannequin_cherche",
        "scoreboard players add #b mj_n 1",
        "scoreboard players add #a mj_n 1",
        f"execute if score #a mj_n matches {len(g['straw']) + 1}.. run scoreboard players set #a mj_n 1",
        *[
            f"execute if score #a mj_n matches {k} in {DIM} positioned {x} {y} {z} unless entity {straw[:-1]},distance=..3]"
            f" unless entity @a[tag=mj_pv,distance=..6] run return run summon mannequin {x} {y} {z} {what(yaw)}"
            for k, (x, y, z, yaw) in enumerate(g["straw"], 1)
        ],
        f"execute if score #b mj_n matches ..{len(g['straw'])} run {call('mannequin_cherche')}",
    )
    F(
        "defi",  # each tick
        f"execute if score {n('refait')} matches 1.. run return run {call('defi_attend')}",
        f"scoreboard players add {n('chrono')} 1",
        f"execute store result score #a mj_n in {DIM} if entity {straw}",
        f"execute if score #a mj_n matches ..{DUMMIES - 1} run {call('defi_abat')}",
    )
    F(
        "defi_abat",
        call("mannequin"),
        f"execute as {d.P} if score @s mj_gg_arme matches {LAST}.. run return run {call('defi_gagne')}",
        f"execute as {d.P} at @s run {call('monte')}",
    )
    F(
        "defi_gagne",
        f"scoreboard players set {n('refait')} 120",
        f"scoreboard players operation #u mj_n = {n('chrono')}",
        f"function {NS}:duel/temps",
        *d.title(d.here, "toutes les armes !", ["", {"text": "en ", "color": "white"}, TIME], GREEN, 60),
        d.sound(d.here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"execute as {d.P} run {call('record')}",
    )
    F(
        "defi_attend",
        f"scoreboard players remove {n('refait')} 1",
        f"execute if score {n('refait')} matches 1.. run return 0",
        call("defi_debut"),
        f"execute as {d.up} at @s run {call('revient')}",
    )

    # ------------------------------------------------------------------ every tick, every second
    F(
        "jeu",
        f"execute unless score {n('e')} matches 1 run return 0",
        f"execute as {d.up[:-1]},scores={{mj_tir=1..}}] at @s run {call('tire')}",
        f"execute {d.alone} run {call('defi')}",
    )
    F(
        "horloge",
        f"scoreboard players add {n('sec')} 1",
        f"scoreboard players operation {n('tete')} > {d.P} mj_gg_arme",
        f"execute as {d.P} run scoreboard players operation @s mj_gg_garde = @s mj_gg_arme",
        f"execute as {d.P} if score @s mj_gg_garde matches 2.. run scoreboard players remove @s mj_gg_garde 1",
        *[
            f"execute as {d.up[:-1]},scores={{mj_gg_arme={k}}}] unless items entity @s hotbar.0 *[custom_data~{{gg:{k}}}] run {call('dote')}"
            for k in range(1, LAST + 1)
        ],
        *[
            f"item replace entity {d.up[:-1]},scores={{mj_gg_arme={k}}}] {ammo[0]} with {ammo[1]}"
            for k, (_, _, _, ammo, _) in enumerate(WEAPONS, 1)
            if ammo
        ],
        f"execute in {DIM} run kill @e[type=arrow,distance=0..,nbt={{inGround:1b}}]",
        call("presence"),
        f"scoreboard players set #m mj_n {MOST}",
        f"scoreboard players operation #m mj_n -= {n('sec')}",
        f"execute {d.game} if score {n('e')} matches 1 if score #m mj_n matches 0 run {call('temps_ecoule')}",
        "execute if score #m mj_n matches ..0 run scoreboard players set #m mj_n 0",
        f"execute {d.alone} run scoreboard players operation #m mj_n = {n('chrono')}",
        f"execute {d.alone} run scoreboard players operation #m mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
    )
    F(
        "presence",  # the others left
        f"execute unless score {n('e')} matches 1 run return 0",
        f"execute {d.alone} run return 0",
        f"execute store result score #a mj_n if entity {d.P}",
        f"scoreboard players add {n('seuls')} 1",
        f"execute if score #a mj_n matches 2.. run scoreboard players set {n('seuls')} 0",
        f"execute if score {n('seuls')} matches {LEFT}.. as {d.P[:-1]},limit=1] at @s run {call('gagne')}",
    )

    # ------------------------------------------------------------------ the end
    F(
        "rang",  # the best weapon, then the most opponents brought down
        f"execute as {d.P} run scoreboard players operation @s mj_gg_rang = @s mj_gg_arme",
        f"scoreboard players operation {d.P} mj_gg_rang *= #1000 mj_n",
        f"execute as {d.P} run scoreboard players operation @s mj_gg_rang += @s mj_pv_tues",
    )
    F(
        "classe",
        f"execute as {d.P} run {call('classe_un')}",
        f"tag {d.P} add mj_pv_classe",
    )
    F(
        "classe_un",
        "scoreboard players operation #a mj_n = @s mj_gg_rang",
        f"execute store result score @s mj_place if entity {d.P}",
        f"execute as {d.P} if score @s mj_gg_rang <= #a mj_n run scoreboard players add #classe mj_n 1",
        "scoreboard players operation @s mj_place -= #classe mj_n",
        "scoreboard players add @s mj_place 1",
        "scoreboard players set #classe mj_n 0",
    )
    F(
        "gagne",  # as the winner
        f"execute unless score {n('e')} matches 1 run return 0",
        f"execute {d.alone} run return 0",
        f"scoreboard players set {n('e')} 2",
        call("rang"),
        "scoreboard players set @s mj_gg_rang 999999",
        call("finit"),
    )
    F(
        "temps_ecoule",
        f"scoreboard players set {n('e')} 2",
        call("rang"),
        d.tell(d.here, text("Le temps est écoulé : la meilleure arme gagne.", YELLOW)),
        call("finit"),
    )
    best = f"@a[tag=mj_{i},tag=mj_pv,scores={{mj_place=1}}]"
    F(
        "finit",
        "scoreboard players set #classe mj_n 0",
        call("classe"),
        *d.title(d.here, [{"selector": best, "color": YELLOW, "bold": True}], "gagne le Gun Game !", stay=90),
        f"execute as {best} at @s run particle firework ~ ~2 ~ 1 1 1 0.15 80",
        call("fin"),
    )
    d.second.insert(0, f"execute {d.on} run {call('horloge')}")
    d.load += [f"scoreboard objectives add mj_gg_{k} dummy" for k in ("arme", "garde", "rang")]
    return d.lines()


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return kit.fights
