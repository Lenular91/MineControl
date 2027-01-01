"""Bataille de peinture: the rules, as functions of the data pack. The map is drawn by encre.py.

Two teams, a sheet of paper and three minutes: whoever has painted the most of it wins. Every shot is a real
snowball: a marker rides it, and paints where it was going once it is gone. What is painted is counted as it goes,
so the score is always right. One runs on one's own colour and fills the brush again; one drags in the other's.
Alone, or with friends of the same team, it is a race against the clock to paint half of the sheet.
"""

from jeux.peinture.encre import INK, PAPER
from outils.regles.duels import DIM, GREEN, GREY, RED, YELLOW, Points, item, tunic

MOST = 180  # seconds
WAIT = 3
TANK = 40  # shots in a brush
FILL, SLOW = 4, 12  # ticks for one more: on one's own colour, elsewhere
BRUSH, BUCKET = 1, 2
COOL = 8  # seconds between two buckets
HARM = {BRUSH: (4, 1.4), BUCKET: (9, 3.4)}  # and how near
HUSH = 10, 8  # ticks between two sounds: of a player who paints, of the stains in a room
FAST, HEAVY = 0.35, -0.45  # on one's own colour, on the other's
SHARE = 50  # of the sheet, in hundredths, for who is alone
# What a shot covers around the block it meets: boxes, from their middle. Round enough, and only three commands.
STAIN = {
    BRUSH: ((2, 1, 1), (1, 2, 1), (1, 1, 2)),
    BUCKET: ((4, 2, 2), (2, 4, 2), (2, 2, 4), (3, 3, 3)),
}
DYE = {1: "pink_dye", 2: "light_blue_dye"}
NAMES = {1: "rose", 2: "bleu"}


def pills(h, i):
    """The bar: how much each team has painted, then the clock."""
    share = h.pill(
        "pinceau", h.raw("$(a)", "#ff8fc0"), h.seg(" % - ", GREY), h.raw("$(b)", "#7fd0ff"), h.seg(" %", GREY)
    )
    alone = h.pill("pinceau", h.raw("$(c)", h.col), h.seg(f" sur {SHARE} %", GREY))
    return [*h.put(f"#{i}_part_1", "a"), *h.put(f"#{i}_part_2", "b"), *h.put(f"#{i}_part", "c")], [
        ("", h.row(share, h.live)),
        (f"execute if score #{i}_seul mj_n matches 1 run ", h.row(alone, h.live)),
    ]


class Paint(Points):
    builds = False


def rules(g, kit):
    d = Paint(g, kit, goal=10**8, wait=WAIT)
    F, n, call, i, text, NS = d.F, d.n, d.call, d.i, d.text, d.NS
    d.zero += ["sec", "part_1", "part_2", "part", "encre", "bruit"]
    whole = sum(b == PAPER for b in kit.map.values())
    x1, y1, z1, x2, y2, z2 = g["sheet"]
    slices = range(y1, y2 + 1, 8)
    paper = [
        f"execute in {DIM} run fill {x1} {y} {z1} {x2} {min(y + 7, y2)} {z2} {PAPER} replace {ink}"
        for y in slices
        for ink in INK.values()
    ]
    assert (x2 - x1 + 1) * (z2 - z1 + 1) * 8 <= 32768
    d.fresh += [
        "scoreboard players set @s mj_pe_sol 0",
        "scoreboard players set @s mj_pe_total 0",
        "scoreboard players set @s mj_pe_bruit 0",
    ]
    d.gone += [
        f"attribute @s movement_speed modifier remove {NS}:encre",
        "scoreboard players set @s mj_pe_sol 0",
    ]

    # ------------------------------------------------------------------ start
    first = {
        t.n: " ".join(map(str, box)) for t, box in zip(d.teams, g["pads"])
    }  # around where they appear: they start on their colour
    F(
        "feuille",
        *paper,
        *[f"scoreboard players set {n(f'pts_{t.n}')} 0" for t in d.teams],
        *[
            line
            for t in d.teams
            for line in (
                f"execute in {DIM} store result score {n(f'pts_{t.n}')} run fill {first[t.n]} {INK[t.n]} replace {PAPER}",
            )
        ],
        call("compte"),
    )
    F("ouverture", call("feuille"), f"execute {d.alone} run {call('defi_debut')}")
    F(
        "compte",  # in hundredths of the sheet
        *[
            line
            for t in d.teams
            for line in (
                f"scoreboard players operation {n(f'part_{t.n}')} = {n(f'pts_{t.n}')}",
                f"scoreboard players operation {n(f'part_{t.n}')} *= #100 mj_n",
                f"scoreboard players operation {n(f'part_{t.n}')} /= #{i}_feuille mj_n",
            )
        ],
        f"scoreboard players operation {n('part')} = {n('part_1')}",
        f"scoreboard players operation {n('part')} += {n('part_2')}",
    )
    d.load += [
        f"scoreboard players set #{i}_feuille mj_n {whole}",
        *(
            f"scoreboard objectives add mj_pe_{k} dummy"
            for k in ("sol", "x", "y", "z", "quoi", "total", "bruit")
        ),
    ]

    # ------------------------------------------------------------------ what they hold
    brush = lambda count: (
        item(
            "snowball",
            "Pinceau",
            YELLOW,
            ("Garde le clic droit : peindre", "Il se remplit vite sur ta couleur"),
            f'item_model="minecraft:brush",max_stack_size=64,custom_data={{pe:{BRUSH}}}',
            mark="",
        )
        + f" {count}"
    )
    bucket = item(
        "snowball",
        "Seau de peinture",
        YELLOW,
        ("Clic droit : une grande tache", f"De nouveau prêt après {COOL} secondes"),
        f'item_model="minecraft:bucket",max_stack_size=1,custom_data={{pe:{BUCKET}}},'
        f'use_cooldown={{seconds:{COOL}f,cooldown_group:"{NS}:seau"}}',
        mark="",
    )
    held = lambda k: f"*[custom_data~{{pe:{k}}}]"
    F(
        "dote",
        "clear @s",
        *tunic(d.teams[0], "helmet", "chestplate", "leggings", "boots"),
        *tunic(d.teams[1], "helmet", "chestplate", "leggings", "boots"),
        f"item replace entity @s hotbar.0 with {brush(TANK)}",
        f"item replace entity @s hotbar.1 with {bucket}",
        call("lit_sortie"),
    )
    F(
        "remplit",  # as a player: one more shot
        f"execute store result score #a mj_n run clear @s {held(BRUSH)} 0",
        f"execute if score #a mj_n matches {TANK}.. run return 0",
        # « give » would play the sound of an item picked up, each time
        *[
            f"execute if items entity @s {slot} {held(BRUSH)} run return run item modify entity @s {slot}"
            ' {function:"minecraft:set_count",count:1,add:true}'
            for slot in (*(f"hotbar.{k}" for k in range(9)), "weapon.offhand")
        ],
        f"execute if score #a mj_n matches 1.. run return run give @s {brush(1)}",
        f"item replace entity @s hotbar.0 with {brush(1)}",
    )
    F(
        "butin",  # as who was brought down: the colour of the other team, all around
        *[
            f"execute if score #vide mj_n matches 0 if score @s mj_eq matches {t.n} positioned ~ ~-.5 ~ run {call(f'tache_{3 - t.n}_{BUCKET}')}"
            for t in d.teams
        ],
    )
    F("perd", "# a death takes nothing else")
    F("marque", "# nobody scores but by painting")

    # ------------------------------------------------------------------ the shots
    F(
        "nouvelle",  # as a snowball just thrown
        "tag @s add mj_pe_vue",
        "scoreboard players set #qui mj_n 0",
        f"execute on origin if entity @s[tag=mj_{i},tag=mj_pv] run function {NS}:duel/allume_par",
        "execute if score #qui mj_n matches 0 run return run kill @s",
        f"scoreboard players set #quoi mj_n {BRUSH}",
        f"execute if data entity @s Item.components.minecraft:custom_data{{pe:{BUCKET}}} run scoreboard players set #quoi mj_n {BUCKET}".replace(
            "components.minecraft:custom_data", 'components."minecraft:custom_data"'
        ),
        *[
            f'execute if score #camp mj_n matches {t.n} run data modify entity @s Item set value {{id:"minecraft:{DYE[t.n]}",count:1}}'
            for t in d.teams
        ],
        "tag @s add mj_pe_ici",
        f"execute summon marker run {call('monte')}",
        "tag @s remove mj_pe_ici",
        f"execute if score #quoi mj_n matches {BRUSH} on origin at @s run {call('bruit')}",
        f"execute if score #quoi mj_n matches {BUCKET} run playsound item.bucket.empty master @a[distance=..20] ~ ~ ~ 0.5 0.8",
    )
    F(
        "bruit",  # as who paints: a stroke of the brush now and then, however fast they shoot
        "execute if score @s mj_pe_bruit matches 1.. run return 0",
        f"scoreboard players set @s mj_pe_bruit {HUSH[0]}",
        "execute store result score #a mj_n run random value 1..3",
        *[
            f"execute if score #a mj_n matches {k} run playsound item.brush.brushing.generic master @a[distance=..12] ~ ~ ~ 0.25 {pitch}"
            for k, pitch in ((1, 1.1), (2, 1.25), (3, 1.4))
        ],
    )
    F(
        "monte",  # as the marker that rides it
        f"tag @s add mj_pe_{i}",
        "scoreboard players operation @s mj_pv_id = #qui mj_n",
        "scoreboard players operation @s mj_eq = #camp mj_n",
        "scoreboard players operation @s mj_pe_quoi = #quoi mj_n",
        *[f"scoreboard players set @s mj_pe_{k} 0" for k in "xyz"],
        "ride @s mount @e[type=snowball,tag=mj_pe_ici,limit=1]",
    )
    F(
        "suit",  # as each marker: where its ball goes, or what it met
        f"execute unless function {NS}:duel/porte run return run {call('eclate')}",
        f"execute on vehicle run {call('elan')}",
        *[f"scoreboard players operation @s mj_pe_{k} = #{k} mj_n" for k in "xyz"],
    )
    F(
        "elan",
        *[
            f"execute store result score #{k} mj_n run data get entity @s Motion[{a}] 1000"
            for a, k in enumerate("xyz")
        ],
    )
    F(
        "eclate",
        *[
            f"execute store result storage {NS}:{i} v.{k} double 0.001 run scoreboard players get @s mj_pe_{k}"
            for k in "xyz"
        ],
        "scoreboard players operation #qui mj_n = @s mj_pv_id",
        "scoreboard players operation #camp mj_n = @s mj_eq",
        "scoreboard players operation #quoi mj_n = @s mj_pe_quoi",
        "scoreboard players set #pas mj_n 9",
        "scoreboard players set #fait mj_n 0",
        "tag @a remove mj_pe_tireur",
        f"execute as {d.P} if score @s mj_pv_id = #qui mj_n run tag @s add mj_pe_tireur",
        f"function {NS}:{i}/vers with storage {NS}:{i} v",
        "scoreboard players operation @a[tag=mj_pe_tireur] mj_pe_total += #fait mj_n",
        "tag @a remove mj_pe_tireur",
        "kill @s",
    )
    F("vers", f"$execute facing ~$(x) ~$(y) ~$(z) run function {NS}:{i}/avance")
    near = lambda t, far: (
        f"@a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,scores={{mj_eq={3 - t}}},distance=..{far}]"
    )
    F(
        "avance",  # the end of its way, four tenths of a block at a time
        *[
            f"execute if score #camp mj_n matches {t.n} positioned ~ ~-.9 ~ if entity {near(t.n, 1.2)} run return run {call('touche')}"
            for t in d.teams
        ],
        f"execute unless block ~ ~ ~ #minecraft:replaceable run return run {call('touche')}",
        "scoreboard players remove #pas mj_n 1",
        f"execute if score #pas mj_n matches 1.. positioned ^ ^ ^.4 run return run {call('avance')}",
        call("touche"),
    )
    F(
        "touche",
        *[
            f"execute if score #camp mj_n matches {t.n} if score #quoi mj_n matches {k} positioned ~ ~-.9 ~ as {near(t.n, HARM[k][1])}"
            f" run damage @s {HARM[k][0]} {NS}:peinture by @a[tag=mj_pe_tireur,limit=1]"
            for t in d.teams
            for k in (BRUSH, BUCKET)
        ],
        *[
            f"execute if score #camp mj_n matches {t.n} if score #quoi mj_n matches {k} run {call(f'tache_{t.n}_{k}')}"
            for t in d.teams
            for k in (BRUSH, BUCKET)
        ],
    )
    for t in d.teams:
        mine, other = INK[t.n], INK[3 - t.n]
        for k, boxes in STAIN.items():
            F(
                f"tache_{t.n}_{k}",
                *[
                    line
                    for a, b, c in boxes
                    for box in (f"~{-a} ~{-b} ~{-c} ~{a} ~{b} ~{c}",)
                    for line in (
                        f"execute store result score #a mj_n run fill {box} {mine} replace {PAPER}",
                        f"scoreboard players operation {n(f'pts_{t.n}')} += #a mj_n",
                        "scoreboard players operation #fait mj_n += #a mj_n",
                        f"execute store result score #a mj_n run fill {box} {mine} replace {other}",
                        f"scoreboard players operation {n(f'pts_{t.n}')} += #a mj_n",
                        f"scoreboard players operation {n(f'pts_{3 - t.n}')} -= #a mj_n",
                        "scoreboard players operation #fait mj_n += #a mj_n",
                    )
                ],
                f"particle block{{block_state:{mine}}} ~ ~.6 ~ {0.5 * k} 0.4 {0.5 * k} 0 {12 * k * k}",
                *(
                    [
                        f"execute unless score {n('bruit')} matches 1.. run playsound block.slime_block.place master @a[distance=..12] ~ ~ ~ 0.15 1.3",
                        f"execute unless score {n('bruit')} matches 1.. run scoreboard players set {n('bruit')} {HUSH[1]}",
                    ]
                    if k == BRUSH
                    else ["playsound block.slime_block.break master @a[distance=..20] ~ ~ ~ 0.4 1"]
                ),
            )
    kit.data("damage_type/peinture.json", {"message_id": "thrown", "scaling": "never", "exhaustion": 0.0})

    # ------------------------------------------------------------------ the ground
    F(
        "sol",  # as a player on their feet
        "scoreboard players set #a mj_n 0",
        *[
            f"execute if score @s mj_eq matches {t.n} if block ~ ~-.2 ~ {INK[o]} run scoreboard players set #a mj_n {what}"
            for t in d.teams
            for o, what in ((t.n, 1), (3 - t.n, 2))
        ],
        # in the air, nothing changes
        "execute if score #a mj_n matches 0 if block ~ ~-.2 ~ air run return 0",
        f"execute unless score #a mj_n = @s mj_pe_sol run {call('sol_change')}",
    )
    F(
        "sol_change",
        "scoreboard players operation @s mj_pe_sol = #a mj_n",
        f"attribute @s movement_speed modifier remove {NS}:encre",
        *[
            f"execute if score @s mj_pe_sol matches {k} run attribute @s movement_speed modifier add {NS}:encre {how} add_multiplied_base"
            for k, how in ((1, FAST), (2, HEAVY))
        ],
    )

    # ------------------------------------------------------------------ every tick, every second
    ball = f"@e[type=snowball,tag=!mj_pe_vue,x={x1 - 8},y={y1 - 20},z={z1 - 8},dx={x2 - x1 + 16},dy=120,dz={z2 - z1 + 16}]"
    F(
        "jeu",
        f"execute in {DIM} as {ball} at @s run {call('nouvelle')}",
        f"execute as @e[type=marker,tag=mj_pe_{i}] at @s run {call('suit')}",
        f"execute as {d.up} at @s run {call('sol')}",
        f"scoreboard players add {n('encre')} 1",
        f"execute if score {n('bruit')} matches 1.. run scoreboard players remove {n('bruit')} 1",
        f"scoreboard players remove @a[tag=mj_{i},scores={{mj_pe_bruit=1..}}] mj_pe_bruit 1",
        *[
            line
            for every, who in ((FILL, ",scores={mj_pe_sol=1}]"), (SLOW, ",scores={mj_pe_sol=..0}]"))
            for line in (
                f"scoreboard players operation #a mj_n = {n('encre')}",
                f"scoreboard players operation #a mj_n %= #{every} mj_n",
                f"execute if score #a mj_n matches 0 as {d.up[:-1]}{who} run {call('remplit')}",
            )
        ],
        f"execute {d.alone} run {call('defi')}",
    )
    d.load += [f"scoreboard players set #{k} mj_n {k}" for k in (FILL, SLOW, 100)]
    d.against_the_clock(
        "pein",
        (
            f"peins {SHARE} % de la feuille le plus vite possible !",
            f"peignez {SHARE} % de la feuille le plus vite possible !",
        ),
        [call("feuille")],
        [
            call("compte"),
            f"scoreboard players set {n('reste')} 1",
            f"execute if score {n('part')} matches {SHARE}.. run scoreboard players set {n('reste')} 0",
        ],
        "belle page !",
        "Une feuille blanche : encore une fois !",
    )
    F(
        "horloge",
        f"scoreboard players add {n('sec')} 1",
        call("presence"),
        call("compte"),
        f"execute as {d.up} unless items entity @s hotbar.1 {held(BUCKET)} run item replace entity @s hotbar.1 with {bucket}",
        f"scoreboard players set #m mj_n {MOST}",
        f"scoreboard players operation #m mj_n -= {n('sec')}",
        f"execute {d.game} if score {n('e')} matches 1 if score #m mj_n matches 30 run "
        + d.tell(d.here, text("Plus que 30 secondes !", YELLOW)),
        *[
            f"execute {d.game} if score {n('e')} matches 1 if score #m mj_n matches {k} run {line}"
            for k in range(1, 6)
            for line in (
                f"title {d.here} times 0 22 4",
                f'title {d.here} title ""',
                f"title {d.here} subtitle "
                + d.SNBT({"text": str(k), "color": RED if k < 4 else YELLOW, "bold": True}),
                d.sound(d.here, "block.note_block.hat", 1, 1.2),
            )
        ],
        f"execute {d.game} if score {n('e')} matches 1 if score #m mj_n matches ..0 run {call('verdict')}",
        "execute if score #m mj_n matches ..0 run scoreboard players set #m mj_n 0",
        f"execute {d.alone} run {call('defi_montre')}",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
    )
    part = lambda k: {
        "score": {"name": f"#{i}_part_{k}", "objective": "mj_n"},
        "color": ("#ff8fc0", "#7fd0ff")[k - 1],
        "bold": True,
    }
    F(
        "verdict",  # time is over
        call("compte"),
        f"execute as {d.P} run attribute @s movement_speed modifier remove {NS}:encre",
        d.tell(
            d.here,
            text("La feuille : "),
            part(1),
            text(f" % en {NAMES[1]}, "),
            part(2),
            text(f" % en {NAMES[2]}."),
        ),
        "scoreboard players set #a mj_n 1",
        f"scoreboard players operation #a mj_n > {d.P} mj_pe_total",
        f"execute as {d.P} if score @s mj_pe_total = #a mj_n run "
        + d.tell(
            d.here,
            text("Le meilleur pinceau : "),
            d.me,
            text(", "),
            {"score": {"name": "@s", "objective": "mj_pe_total"}, "color": "white", "bold": True},
            text(" cases."),
        ),
        d.sound(d.here, "block.bell.use", 1, 1),
        call("temps_ecoule"),
    )
    d.second.insert(0, f"execute {d.on} run {call('horloge')}")
    d.tick.append(  # the shots still in the air at the end
        f"execute if score {n('p')} matches 3 as @e[type=marker,tag=mj_pe_{i}] unless function {NS}:duel/porte run kill @s"
    )
    assert GREEN
    return d.lines()


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_pe_total")]
