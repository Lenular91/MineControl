"""Vol de bannière: the rules, as functions of the data pack. The map is drawn by saisons.py.

Two forts, a banner in each: whoever brings the banner of the others to the terrace of their own fort scores, if
their own banner is there. A banner is at home (0), on somebody's head (1) or on the ground (2). Its thief shines
through the walls and runs a little slower; brought down, they drop it: its team only has to touch it to send it
home, the others may take it up. Alone, or with friends of the same team, it is a race against the clock.
"""

from outils.regles.boutique import bow
from outils.regles.duels import DIM, MARK_NBT, YELLOW, Points, item, score_pills, tunic

GOAL = 3
MOST = 12 * 60  # seconds; then the next point wins if nobody leads
BACK = 3  # seconds before coming back from a death
NEAR = 1.8  # blocks: to take, to give back, to score
LOST = 15  # seconds on the ground before it goes home by itself
HEAVY = -0.1  # the speed of who carries it
FALL = 40  # blocks under a thief brought down in the air, where the banner may land
APPLE = 40  # seconds between two golden apples on the bridge
ARROWS, QUIVER = 8, 5  # how many, seconds for one more
WINDS, BREATH = 2, 12
HOME, TAKEN, GROUND = 0, 1, 2
FACES = {1: 12, 2: 4}  # the way each banner looks: towards the river


def pattern(t):
    return '[{pattern:"minecraft:flower",color:"white"},{pattern:"minecraft:border",color:"%s"}]' % (
        "yellow" if t.n == 1 else "light_blue"
    )


def pills(h, i):
    alone = h.pill("banniere", h.seg("Rapporte leur bannière", h.col))
    return score_pills(h, i, alone)


class Flags(Points):
    builds = False

    def dying(self):
        """The banner falls where its thief does, and stays there: not on the way back to their fort."""
        return [
            f"execute if entity @s[tag=mj_et_p{t.n}] at @s run {self.call(f'lache_{t.n}')}"
            for t in self.teams
        ]


def rules(g, kit):
    d = Flags(g, kit, goal=GOAL, wait=BACK)
    F, n, call, i, text, NS = d.F, d.n, d.call, d.i, d.text, d.NS
    d.zero += ["sec", "pomme", "fait", "ban_1", "ban_2", "sol_1", "sol_2"]
    free = [f"tag @s remove mj_et_p{t.n}" for t in d.teams] + [
        f"attribute @s movement_speed modifier remove {NS}:banniere"
    ]
    d.gone += free
    d.fresh += free
    banner = lambda t: ("la bannière ", text(("rouge", "bleue")[t.n - 1], t.hexa))
    says = lambda sel, *parts: d.tell(sel, *(text(p) if isinstance(p, str) else p for p in parts))
    thief = lambda t: f"@a[tag=mj_{i},tag=mj_pv,tag=mj_et_p{t.n}]"

    for t, base in zip(d.teams, g["bases"]):
        o = d.teams[2 - t.n]  # the others
        x, y, z = base["flag"]
        block = " ".join(str(int(v // 1)) for v in (x, y, z))
        state, ground = n(f"ban_{t.n}"), n(f"sol_{t.n}")
        shown = f"@e[type=item_display,tag=mj_et_{i}_{t.n}]"
        near = lambda who, more="": f"@a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,tag=!mj_pv_tombe,scores={{mj_eq={who.n}}},distance=..{NEAR}{more}]"  # fmt: skip
        F(
            f"rentre_{t.n}",  # at home again, whatever happened to it
            f"scoreboard players set {state} {HOME}",
            f"execute in {DIM} run kill {shown}",
            f"execute in {DIM} run setblock {block} {t.dye}_banner[rotation={FACES[t.n]}]{{patterns:{pattern(t)}}}",
        )
        F(
            f"prend_{t.n}",  # as one of the others, near it
            f"execute if score {state} matches {TAKEN} run return 0",
            f"execute if score {state} matches {HOME} in {DIM} run setblock {block} air",
            f"execute if score {state} matches {HOME} run " + says(d.here, d.me, " vole ", *banner(t), " !"),
            f"execute if score {state} matches {GROUND} run "
            + says(d.here, d.me, " ramasse ", *banner(t), "."),
            f"scoreboard players set {state} {TAKEN}",
            f"execute in {DIM} run kill {shown}",
            f"tag @s add mj_et_p{t.n}",
            f"item replace entity @s armor.head with {t.dye}_banner[banner_patterns={pattern(t)}]",
            "effect give @s glowing infinite 0 true",
            f"attribute @s movement_speed modifier add {NS}:banniere {HEAVY} add_multiplied_base",
            *d.title("@s", "tu l'as !", "rapporte-la sur la terrasse de ton fort", o.hexa, 40),
            *d.title(
                d.of(t), "bannière volée", "rattrape le voleur, il brille à travers les murs", t.hexa, 40
            ),
            d.sound(d.of(t), "event.raid.horn", 30, 1),
            d.sound(d.of(o), "block.note_block.chime", 1, 1.4),
        )
        F(
            f"lache_{t.n}",  # as its thief, where they fell
            *free,
            f"scoreboard players set #a mj_n {FALL}",
            f"execute if score #vide mj_n matches 0 run return run {call(f'tombe_{t.n}')}",
            says(d.here, "Tombée dans le vide, ", *banner(t), " rentre au fort."),
            call(f"rentre_{t.n}"),
        )
        F(
            f"tombe_{t.n}",  # down to the ground, or to the water
            "scoreboard players remove #a mj_n 1",
            f"execute if score #a mj_n matches ..0 run return run {call(f'rentre_{t.n}')}",
            f"execute if block ~ ~-1 ~ #minecraft:replaceable unless block ~ ~-1 ~ water positioned ~ ~-1 ~ run return run {call(f'tombe_{t.n}')}",
            f"scoreboard players set {state} {GROUND}",
            f"scoreboard players set {ground} {20 * LOST}",
            f'summon item_display ~ ~ ~ {{Tags:["mj_et_{i}","mj_et_{i}_{t.n}"],Glowing:1b,glow_color_override:{t.rgb},'
            f'billboard:"fixed",item:{{id:"minecraft:{t.dye}_banner",count:1,components:{{"minecraft:banner_patterns":{pattern(t)}}}}},'
            "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0.5f,0f],scale:[1f,1f,1f]}}",
            says(d.here, "Au sol, ", *banner(t), f" ! Elle rentrera seule dans {LOST} secondes."),
        )
        F(
            f"rend_{t.n}",  # as one of its team, near it
            says(d.here, d.me, " sauve ", *banner(t), " !"),
            d.sound(d.of(t), "entity.player.levelup", 0.7, 1.5),
            call(f"rentre_{t.n}"),
        )
        F(
            f"veille_{t.n}",  # each tick
            f"execute if score {state} matches {HOME} in {DIM} positioned {x} {y} {z} as {near(o, ',limit=1,sort=nearest')} run return run {call(f'prend_{t.n}')}",
            f"execute if score {state} matches {TAKEN} unless entity {thief(t)} run return run {call(f'perdue_{t.n}')}",
            f"execute if score {state} matches {TAKEN} in {DIM} positioned {g['bases'][o.n - 1]['flag'][0]} {y} {z} as {thief(t)[:-1]},distance=..{NEAR + 0.4}] at @s run return run {call(f'rapporte_{t.n}')}",
            f"execute unless score {state} matches {GROUND} run return 0",
            f"scoreboard players remove {ground} 1",
            f"execute if score {ground} matches ..0 run return run {call(f'perdue_{t.n}')}",
            f"execute as {shown} at @s if entity {near(t)} as {near(t, ',limit=1,sort=nearest')} run return run {call(f'rend_{t.n}')}",
            f"execute as {shown} at @s as {near(o, ',limit=1,sort=nearest')} run return run {call(f'prend_{t.n}')}",
        )
        F(
            f"perdue_{t.n}",  # its thief left the game, or nobody came for it
            says(d.here, "Personne ne l'a gardée : ", *banner(t), " rentre au fort."),
            call(f"rentre_{t.n}"),
        )
        F(
            f"rapporte_{t.n}",  # as its thief, on the terrace of their fort
            f"execute unless score {n(f'ban_{o.n}')} matches {HOME} run return run {call('patience')}",
            *free,
            "effect clear @s glowing",
            *tunic(o, "helmet"),
            call(f"rentre_{t.n}"),
            f"execute {d.alone} run return run scoreboard players set {n('fait')} 1",
            call(f"point_{o.n}"),
        )
    F(
        "patience",
        "title @s actionbar "
        + d.SNBT({"text": "Ta bannière n'est pas là : ramène-la d'abord au fort !", "color": YELLOW}),
    )
    F("marque", "# the other banner may still be on somebody's head: the game goes on")
    homes = [call(f"rentre_{t.n}") for t in d.teams]

    # ------------------------------------------------------------------ what they hold
    held = lambda k: f"*[custom_data~{{et:{k}}}]"
    arrow = item("arrow", more="custom_data={et:1}")
    wind = item(
        "wind_charge",
        "Charge de vent",
        "#cfe8ff",
        ("Clic droit : elle te projette", f"Une de plus toutes les {BREATH} secondes"),
        "custom_data={et:2}",
    )
    F(
        "dote",
        "clear @s",
        *[line for t in d.teams for line in tunic(t, "helmet", "chestplate", "leggings", "boots")],
        f"item replace entity @s hotbar.0 with {item('iron_sword', more='unbreakable={}')}",
        f"item replace entity @s hotbar.1 with {bow()}",
        f"item replace entity @s hotbar.2 with {wind} {WINDS}",
        f"item replace entity @s hotbar.3 with {item('golden_apple')}",
        f"item replace entity @s hotbar.7 with {arrow} {ARROWS}",
        call("lit_sortie"),
    )
    F("butin", "# the banner falls by itself, the rest is given again to each life")
    F("perd", "# a death takes nothing else")
    for name, k, what, most in (("fleche", 1, arrow, ARROWS), ("souffle", 2, wind, WINDS)):
        F(
            name,  # as a player: one more
            f"execute store result score #a mj_n run clear @s {held(k)} 0",
            f"execute if score #a mj_n matches ..{most - 1} run give @s {what} 1",
        )

    # ------------------------------------------------------------------ the game
    ax, ay, az = g["apple"]
    F(
        "pomme",
        f"scoreboard players set {n('pomme')} {APPLE}",
        f"execute in {DIM} positioned {ax} {ay} {az} unless entity @e[type=item,distance=..3] run summon item ~ ~0.2 ~ "
        f'{{Item:{{id:"minecraft:golden_apple",count:1,components:{MARK_NBT}}},Motion:[0d,0d,0d]}}',
    )
    F(
        "ouverture",
        f"kill @e[type=item_display,tag=mj_et_{i}]",
        *homes,
        f"scoreboard players set {n('pomme')} {APPLE}",
        f"execute {d.alone} run {call('defi_debut')}",
        f"execute {d.game} run "
        + d.tell(
            d.here,
            text(f"Première équipe à {GOAL} bannières ! La tienne doit être au fort pour marquer."),
        ),
        f"execute {d.game} run "
        + d.tell(
            d.here,
            text("Le pont, la crête, la forêt... et un souterrain qui mène droit dans leur cour."),
        ),
    )
    d.against_the_clock(
        "vol",
        (
            "vole la bannière d'en face et rapporte-la le plus vite possible !",
            "volez la bannière d'en face et rapportez-la le plus vite possible !",
        ),
        [f"scoreboard players set {n('fait')} 0", *homes],
        [
            f"scoreboard players set {n('reste')} 1",
            f"execute if score {n('fait')} matches 1 run scoreboard players set {n('reste')} 0",
        ],
        "bannière rapportée !",
        "La bannière est revenue en face : encore une fois !",
    )
    F(
        "jeu",
        f"execute {d.alone} run {call('defi')}",
        *[
            f"execute unless score {n('refait')} matches 1.. if score {n('p')} matches 2 run {call(f'veille_{t.n}')}"
            for t in d.teams
        ],
    )
    F(
        "horloge",
        f"scoreboard players add {n('sec')} 1",
        call("presence"),
        f"execute unless score {n('p')} matches 2 run return 0",
        f"scoreboard players remove {n('pomme')} 1",
        f"execute if score {n('pomme')} matches ..0 run {call('pomme')}",
        *[
            line
            for name, every in (("fleche", QUIVER), ("souffle", BREATH))
            for line in (
                f"scoreboard players operation #a mj_n = {n('sec')}",
                f"scoreboard players operation #a mj_n %= #{every} mj_n",
                f"execute if score #a mj_n matches 0 as {d.up} run {call(name)}",
            )
        ],
        *d.time_left(MOST),
    )
    d.load += [f"scoreboard players set #{k} mj_n {k}" for k in (QUIVER, BREATH)]
    d.second.insert(0, f"execute {d.on} run {call('horloge')}")
    return d.lines()


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_pv_pts")]
