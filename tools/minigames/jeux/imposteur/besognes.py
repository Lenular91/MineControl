"""The impostor: the sixteen tasks. What each one asks, where, and how the hands do it.

A player holds a tag for each task to do (mj_im_t1 to mj_im_t16), another once it is done (mj_im_d1...), and a score
for the long ones, that are done in several places. Five ways to do them: a drawn window (epreuves.py), a gauge that
fills up while one stays there, a needle to stop, a wheel to hold, crystals to play again.
"""

from jeux.imposteur import annonces, epreuves, navire
from jeux.imposteur.navire import CRYSTALS, HEART, MAT, ROOMS, USE, Y, inside

TASKS = 5  # for each player
# name, kind, then each stage: the place, what the list says. The kinds: everybody has the same common one
WORK = [
    ("fils", "commune", ("fils", "branche les cordons")),
    ("sceaux", "commune", ("sceaux", "presse les sceaux")),
    (
        "huile",
        "longue",
        ("huile", "remplis le bidon"),
        ("huile_vent", "verse l'huile"),
        ("huile", "remplis le bidon"),
        ("huile_tonnerre", "verse l'huile"),
    ),
    ("archives", "longue", ("archives", "copie les archives"), ("archives_2", "range les archives")),
    (
        "fioles",
        "longue",
        ("fioles", "verse l'eau"),
        ("fioles", "l'eau réagit..."),
        ("fioles", "prends la fiole rouge"),
    ),
    ("coeur", "longue", ("coeur", "rejoue la mélodie")),
    ("tir", "courte", ("tir", "abats huit lanternes")),
    ("examen", "courte", ("examen", "passe l'examen")),
    ("feuilles", "courte", ("feuilles", "nettoie le bassin")),
    ("etoiles", "courte", ("etoiles", "relie les étoiles")),
    ("barre", "courte", ("barre", "tiens le cap")),
    ("talismans", "courte", ("talismans", "ravive les talismans")),
    ("message", "courte", ("message", "trace le signe")),
    ("recette", "courte", ("recette", "suis la recette")),
    (
        "reglage",
        "courte",
        ("reglage_vent", "règle le moteur"),
        ("reglage_tonnerre", "règle le moteur"),
    ),
    ("ordures", "courte", ("ordures", "vide les restes"), ("ordures_2", "largue les restes")),
]
NUMBER = {name: k for k, (name, *_) in enumerate(WORK, 1)}
STAGES = {name: stages for name, _, *stages in WORK}
LONG = [name for name, stages in STAGES.items() if len(stages) > 1]  # those with a score
SPOTS = USE | {"coeur": (*HEART, 0, 0), "examen": (*MAT, 0, 0)}
ROOM = {place: inside(*SPOTS[place][:2]) for place in SPOTS}
LAMPS, CODE = 17, 18  # windows of the sabotages, after those of the tasks
OPENED = {
    NUMBER[name]: name
    for name in ("fils", "sceaux", "fioles", "feuilles", "etoiles", "talismans", "message", "recette")
}
CHAINS = {NUMBER[name]: name for name in ("sceaux", "etoiles", "message", "recette")} | {CODE: "code"}
BITS = {
    NUMBER["feuilles"]: ("feuilles", len(epreuves.LEAVES)),
    NUMBER["talismans"]: ("talismans", len(epreuves.SEALS)),
}
# What one does with their hands: number, place, ticks to stay there
HOLDS = [
    (1, "huile", 60),
    (2, "huile_vent", 60),
    (3, "huile_tonnerre", 60),
    (4, "archives", 140),
    (5, "archives_2", 140),
    (6, "ordures", 40),
    (7, "ordures_2", 40),
]
NEEDLES = {11: "reglage_vent", 12: "reglage_tonnerre", 13: "appel"}
WHEEL, EXAM, LISTEN = 21, 22, 23
STEADY, EXAMINED, REACTION = 100, 160, 40 * 20  # ticks
SHOTS, NOTES, BEAT = 8, 4, 12
GREEN_ZONE = {"large": (15, 25), "juste": (18, 23)}  # places of the needle that are right (annonces.py)
PITCH = (0.7, 0.94, 1.19, 1.41)  # of the four crystals
TONES = ("#ff7a7a", "#ffd65c", "#9be37a", "#7fc8ff")
NEAR = 3  # steps from what one does
TARGETS = 5
SKY = dict(x1=12, x2=50, z1=-60, z2=-44, y1=2, y2=13)  # where the lanterns to shoot drift


def write(c):
    """Writes the functions; c: what the rules share (imposteur.py)."""
    F, call, bar, say, ST, DIM, i = c.F, c.call, c.bar, c.say, c.ST, c.DIM, c.i
    mine, spot, game, visit, SNBT = c.mine, c.spot, c.game, c.visit, c.SNBT
    ROSE, YELLOW, RED, GREEN = c.ROSE, c.YELLOW, c.RED, c.GREEN
    score = lambda name: f"mj_im_st{NUMBER[name]}"
    stage = lambda name, k: f",scores={{{score(name)}={k}}}" if name in LONG else ""
    has = lambda name, k=0: f"@s[tag=mj_im_t{NUMBER[name]}{stage(name, k)}]"
    busy = "scoreboard players set @s mj_im_tache"
    keep = lambda key, value: f"data modify storage {ST} {key} set value {value}"
    work = [f"t{k}" for k in range(1, len(WORK) + 1)]
    done = [f"d{k}" for k in range(1, len(WORK) + 1)]
    bits = [f"b{k}" for k in range(10)]

    # ------------------------------------------------------------------ who has what to do
    F(
        "taches",
        *[f"tag @s remove mj_im_{k}" for k in (*work, *done, *bits)],
        *[f"scoreboard players set @s {score(name)} 0" for name in LONG],
        *[f"scoreboard players set @s mj_im_{k} 0" for k in ("fio", "tirs", "manche", "tache", "ouvre")],
        *[
            f"execute if score {c.n('commune')} matches {k} run tag @s add mj_im_t{NUMBER[name]}"
            for k, name in enumerate([w[0] for w in WORK if w[1] == "commune"], 1)
        ],
        f"function {c.NS}:{i}/pioche_longue",
        *[call("pioche_courte")] * (TASKS - 2),
        call("liste"),
    )
    for kind in ("longue", "courte"):
        numbers = [NUMBER[w[0]] for w in WORK if w[1] == kind]
        F(
            f"pioche_{kind}",
            f"execute store result score #r mj_n run random value {numbers[0]}..{numbers[-1]}",
            *[
                f"execute if score #r mj_n matches {k} unless entity @s[tag=mj_im_t{k}] run return run tag @s add mj_im_t{k}"
                for k in numbers
            ],
            call(f"pioche_{kind}"),  # they already have that one
        )

    # ------------------------------------------------------------------ the list, on the right of the screen
    lines = []
    for name, stages in STAGES.items():
        k = NUMBER[name]
        counted = len(stages) if len({p for p, _ in stages}) > 1 else 1
        for s, (place, words) in enumerate(stages):
            text = f"{navire.NAMES[ROOM[place]]} : {words}" + (f" ({s + 1}/{counted})" if counted > 1 else "")
            col = "white" if s == 0 else YELLOW
            lines.append(
                f"execute if entity {has(name, s)} run "
                f"data modify storage {ST} l merge value {{n:{k},o:{40 - k},t:{SNBT({'text': text, 'color': col})}}}"
            )
        text = f"✔ {navire.NAMES[ROOM[stages[-1][0]]]} : {stages[-1][1]}"
        lines += [
            f"execute if entity @s[tag=mj_im_d{k}] run "
            f"data modify storage {ST} l merge value {{n:{k},o:{40 - k},t:{SNBT({'text': text, 'color': GREEN})}}}",
            f"execute if entity @s[tag=mj_im_t{k}] run {call('ligne')} with storage {ST} l",
            f"execute if entity @s[tag=mj_im_d{k}] run {call('ligne')} with storage {ST} l",
        ]
    head = lambda words, col: SNBT({"text": c.SC(words), "color": col, "bold": True})
    F(
        "liste",
        keep("l", "{}"),
        f"execute store result storage {ST} l.k int 1 run scoreboard players get @s mj_im_id",
        f"data modify storage {ST} l.t set value {head('tes tâches', GREEN)}",
        f"execute {visit} run data modify storage {ST} l.t set value {head('entraînement', ROSE)}",
        f"execute if entity @s[tag=mj_im_imposteur] run data modify storage {ST} l.t set value {head('fais semblant', RED)}",
        f"{call('liste_titre')} with storage {ST} l",
        f"execute if score {c.n('brouille')} matches 1 run data modify storage {ST} l merge value "
        f"{{n:0,o:1,t:{SNBT({'text': 'Messages brouillés !', 'color': RED})}}}",
        f"execute if score {c.n('brouille')} matches 1 run return run {call('ligne')} with storage {ST} l",
        *lines,
    )
    F(
        "liste_titre",
        "$scoreboard players reset * mj_im_l$(k)",
        "$scoreboard objectives modify mj_im_l$(k) displayname $(t)",
    )
    F(
        "ligne",
        "$scoreboard players set im.t$(n) mj_im_l$(k) $(o)",
        "$scoreboard players display name im.t$(n) mj_im_l$(k) $(t)",
    )

    # ------------------------------------------------------------------ what a click does
    nothing = bar(say("Rien à faire ici pour toi."))
    clicks = {}  # place -> what to try, in order
    for name, stages in STAGES.items():
        for s, (place, _) in enumerate(stages):
            holds = [h for h, p, _ in HOLDS if p == place]
            needles = [q for q, p in NEEDLES.items() if p == place]
            does = (
                call(f"tiens_{holds[0]}")
                if holds
                else call(f"aiguille_{needles[0]}")
                if needles
                else call(f"ouvre_{name}")
                if name in OPENED.values()
                else None
            )
            if does:
                clicks.setdefault(place, []).append(f"execute if entity {has(name, s)} run return run {does}")
    for place, tries in clicks.items():
        F(f"clic_{place}", *tries, nothing)

    # ------------------------------------------------------------------ to stay there while it fills up
    gauge = f"{call('jauge')} with storage {ST} j"
    F(
        "jauge",
        f"$data modify storage {ST} j.c set from storage {ST} jauges[$(k)]",
        f"{call('ecrit_bas')} with storage {ST} j",
    )
    F("ecrit_bas", "$title @s actionbar $(c)")
    for h, place, ticks in HOLDS:
        F(
            f"tiens_{h}",
            f"execute if score @s mj_im_tache matches {h} run return 0",
            f"{busy} {h}",
            "scoreboard players set @s mj_im_j 0",
            mine("item.bottle.fill" if h < 4 else "block.note_block.hat", 0.7, 1.1),
        )
        name, k = next(
            (n_, k) for n_, stages in STAGES.items() for k, (p, _) in enumerate(stages) if p == place
        )
        F(
            f"tient_{h}",
            f"execute in {DIM} positioned {spot(place)} unless entity @s[distance=..{NEAR}] run return run {call('lache')}",
            "scoreboard players add @s mj_im_j 1",
            "scoreboard players operation #v mj_n = @s mj_im_j",
            f"scoreboard players operation #v mj_n *= #{annonces.NOTCH} mj_n",
            f"execute store result storage {ST} j.k int {1 / ticks:.6f} run scoreboard players get #v mj_n",
            gauge,
            f"execute if score @s mj_im_j matches {ticks // 2} run {mine('block.note_block.hat', 0.5, 1.5)}",
            f"execute if score @s mj_im_j matches ..{ticks - 1} run return 0",
            *(
                [f"execute {game} unless entity @s[tag=mj_im_imposteur] run {call('largue')}"]
                if place == "ordures_2"
                else []
            ),
            f"scoreboard players set #tache mj_n {NUMBER[name]}",
            call("avance"),
        )
    F(
        "lache",
        f"{busy} 0",
        bar(say("Reste à côté jusqu'au bout", RED)),
        mine("block.note_block.bass", 0.6, 0.8),
    )
    F(
        "largue",  # everybody can see it fall behind the ship
        f"execute in {DIM} run particle cherry_leaves {c.at_block(0, 49, 1)} 3 2 1 0 160 force",
        f'execute in {DIM} run particle item{{item:"minecraft:dried_kelp"}} {c.at_block(0, 49, 1)} 2 1 1 0.1 60 force',
    )

    # ------------------------------------------------------------------ to stop a needle, twice
    for q, place in NEEDLES.items():
        F(
            f"aiguille_{q}",
            f"execute if score @s mj_im_tache matches {q} run return run {call('pique')}",
            f"{busy} {q}",
            "scoreboard players set @s mj_im_j 0",
            f"scoreboard players set @s mj_im_pas {1 if place == 'appel' else 0}",
            mine("block.lever.click", 0.7, 1),
        )
    F(
        "balance",
        *[
            f"execute if score @s mj_im_tache matches {q} in {DIM} positioned {spot(place)} unless entity @s[distance=..{NEAR + 1}] run return run {call('lache')}"
            for q, place in NEEDLES.items()
        ],
        "scoreboard players add @s mj_im_j 1",
        f"execute if score @s mj_im_j matches {2 * annonces.SWING}.. run scoreboard players set @s mj_im_j 0",
        call("ou_est_elle"),
        f"execute store result storage {ST} j.k int 1 run scoreboard players get #v mj_n",
        f"execute if score @s mj_im_pas matches 0 run return run {call('montre_large')} with storage {ST} j",
        f"{call('montre_juste')} with storage {ST} j",
    )
    F(
        "ou_est_elle",  # #v: there and back
        "scoreboard players operation #v mj_n = @s mj_im_j",
        f"execute if score #v mj_n matches {annonces.SWING + 1}.. run scoreboard players operation #v mj_n *= #-1 mj_n",
        f"execute if score #v mj_n matches ..-1 run scoreboard players add #v mj_n {2 * annonces.SWING}",
    )
    for goal in GREEN_ZONE:
        F(
            f"montre_{goal}",
            f"$data modify storage {ST} j.c set from storage {ST} aiguilles.{goal}[$(k)]",
            f"{call('ecrit_bas')} with storage {ST} j",
        )
    (a, b), (d, e) = GREEN_ZONE["large"], GREEN_ZONE["juste"]
    F(
        "pique",
        "scoreboard players remove @s mj_im_j 1",  # what they saw when they clicked
        call("ou_est_elle"),
        f"execute if score @s mj_im_pas matches 0 unless score #v mj_n matches {a}..{b} run return run {call('rate')}",
        f"execute if score @s mj_im_pas matches 1 unless score #v mj_n matches {d}..{e} run return run {call('rate')}",
        "scoreboard players add @s mj_im_pas 1",
        mine("block.note_block.bell", 0.7, 1.5),
        "execute if score @s mj_im_pas matches 1 run return 0",
        f"execute if score @s mj_im_tache matches 13 run return run {call('repond')}",
        f"scoreboard players set #tache mj_n {NUMBER['reglage']}",
        call("avance"),
    )
    F("rate", mine("block.note_block.bass", 0.8, 0.6))

    # ------------------------------------------------------------------ the wheel
    x, z = 67, 0
    F(
        "clic_barre",
        f"execute unless entity {has('barre')} run return run {nothing}",
        f"execute if score @s mj_im_tache matches {WHEEL} run return 0",
        f"execute in {DIM} run summon item_display {c.at_block(x, z, 0.35)} {{Tags:[mj_im_ent,mj_im_jeu,mj_im_pilote,mj_im_neuf],Rotation:[-90f,0f]}}",
        f"execute in {DIM} run tp @s {c.at_block(x, z)} -90 12",
        "ride @s mount @e[tag=mj_im_neuf,limit=1]",
        "tag @e[tag=mj_im_neuf] remove mj_im_neuf",
        f"{busy} {WHEEL}",
        *[f"scoreboard players set @s mj_im_{k} {v}" for k, v in (("j", 0), ("cap", 2000), ("vit", 0))],
        *c.title("@s", " ", ["", say("Tiens le cap avec ", "white"), {"keybind": "key.left", "color": YELLOW}, say(" et ", "white"), {"keybind": "key.right", "color": YELLOW}], YELLOW, 50),
    )  # fmt: skip
    F(
        "tient_barre",
        "scoreboard players set #a mj_n 0",
        "execute on vehicle if entity @s[tag=mj_im_pilote] run scoreboard players set #a mj_n 1",
        f"execute if score #a mj_n matches 0 run return run {call('lache')}",
        "scoreboard players add @s mj_im_fil 1",
        "execute if score @s mj_im_fil matches 16.. store result score @s mj_im_vit run random value -65..65",
        "execute if score @s mj_im_fil matches 16.. run scoreboard players set @s mj_im_fil 0",
        "scoreboard players operation @s mj_im_cap += @s mj_im_vit",
        f"execute if predicate {c.NS}:im_gauche run scoreboard players remove @s mj_im_cap 85",
        f"execute if predicate {c.NS}:im_droite run scoreboard players add @s mj_im_cap 85",
        "execute if score @s mj_im_cap matches ..0 run scoreboard players set @s mj_im_cap 0",
        f"execute if score @s mj_im_cap matches {100 * annonces.SWING}.. run scoreboard players set @s mj_im_cap {100 * annonces.SWING}",
        f"execute store result storage {ST} j.k int 0.01 run scoreboard players get @s mj_im_cap",
        f"{call('montre_large')} with storage {ST} j",
        f"execute if score @s mj_im_cap matches {100 * a - 50}..{100 * b + 50} run scoreboard players add @s mj_im_j 1",
        *[
            f"execute if score @s mj_im_j matches {k} if score @s mj_im_cap matches {100 * a - 50}..{100 * b + 50} run {mine('block.note_block.bell', 0.5, 1 + k / 125)}"
            for k in range(25, STEADY, 25)
        ],
        f"execute if score @s mj_im_j matches ..{STEADY - 1} run return 0",
        "execute on vehicle run kill @s",
        f"scoreboard players set #tache mj_n {NUMBER['barre']}",
        call("avance"),
    )
    F("pilote_vide", "execute on passengers run return 0", "kill @s")

    # ------------------------------------------------------------------ the examination: its halo is a proof
    F(
        "examen",
        f"{busy} {EXAM}",
        "scoreboard players set @s mj_im_j 0",
        mine("block.beacon.activate", 0.5, 1.6),
    )
    F(
        "passe_examen",
        f"execute in {DIM} positioned {spot('examen')} unless entity @s[distance=..1.3] run return run {call('lache')}",
        "scoreboard players add @s mj_im_j 1",
        "scoreboard players operation #v mj_n = @s mj_im_j",
        f"scoreboard players operation #v mj_n *= #{annonces.NOTCH} mj_n",
        f"execute store result storage {ST} j.k int {1 / EXAMINED:.6f} run scoreboard players get #v mj_n",
        gauge,
        f"execute {game} unless entity @s[tag=mj_im_imposteur] unless entity @s[tag=mj_im_fantome] run {call('halo')}",
        f"execute if score @s mj_im_j matches ..{EXAMINED - 1} run return 0",
        f"scoreboard players set #tache mj_n {NUMBER['examen']}",
        call("avance"),
    )
    F(
        "halo",  # up and down around who is examined
        "scoreboard players operation #v mj_n = @s mj_im_j",
        "scoreboard players operation #v mj_n %= #80 mj_n",
        "execute if score #v mj_n matches 41.. run scoreboard players operation #v mj_n *= #-1 mj_n",
        "execute if score #v mj_n matches ..-1 run scoreboard players add #v mj_n 80",
        "data merge entity @e[tag=mj_im_halo,limit=1] {view_range:1f,start_interpolation:0,interpolation_duration:2}",
        "execute store result entity @e[tag=mj_im_halo,limit=1] transformation.translation[1] float 0.05 run scoreboard players get #v mj_n",
    )

    # ------------------------------------------------------------------ the crystals
    F(
        "cristal",  # #o: which one
        f"execute unless entity {has('coeur')} run return run {nothing}",
        f"execute if score @s mj_im_tache matches {LISTEN} run return 0",  # it is still being played
        f"execute if score @s mj_im_manche matches 0 run return run {call('melodie')}",
        *[
            f"execute if score @s mj_im_rang matches {k - 1} run scoreboard players operation #r mj_n = @s mj_im_a{k}"
            for k in range(1, NOTES + 1)
        ],
        *[
            f"execute if score #o mj_n matches {k} run {mine('block.amethyst_block.chime', 1.4, p)}"
            for k, p in enumerate(PITCH, 1)
        ],
        f"execute unless score #r mj_n = #o mj_n run return run {call('faux')}",
        "scoreboard players add @s mj_im_rang 1",
        "execute if score @s mj_im_rang < @s mj_im_manche run return 0",
        "scoreboard players add @s mj_im_manche 1",
        f"execute if score @s mj_im_manche matches ..{NOTES} run return run {call('rejoue')}",
        "scoreboard players set @s mj_im_manche 0",
        f"scoreboard players set #tache mj_n {NUMBER['coeur']}",
        call("avance"),
    )
    F(
        "melodie",
        *[f"execute store result score @s mj_im_a{k} run random value 1..4" for k in range(1, NOTES + 1)],
        "scoreboard players set @s mj_im_manche 2",
        call("rejoue"),
    )
    F(
        "rejoue",
        "scoreboard players set @s mj_im_rang 0",
        f"{busy} {LISTEN}",
        "scoreboard players set @s mj_im_j -10",
    )
    F(
        "faux",
        mine("block.note_block.bass", 0.8, 0.6),
        bar(say("Fausse note, écoute encore", RED)),
        call("rejoue"),
    )
    F(
        "ecoute",
        "scoreboard players add @s mj_im_j 1",
        *[
            f"execute if score @s mj_im_j matches {BEAT * k} if score @s mj_im_manche matches {k + 1}.. run {call(f'note_{k + 1}')}"
            for k in range(NOTES)
        ],
        "scoreboard players operation #v mj_n = @s mj_im_manche",
        f"scoreboard players operation #v mj_n *= #{BEAT} mj_n",
        "execute if score @s mj_im_j < #v mj_n run return 0",
        f"{busy} 0",
        bar(say("À toi !", GREEN)),
    )
    for k in range(1, NOTES + 1):
        F(
            f"note_{k}",
            *[
                f"execute if score @s mj_im_a{k} matches {q} run {does}"
                for q, place in enumerate(CRYSTALS, 1)
                for does in (
                    mine("block.amethyst_block.chime", 1.4, PITCH[q - 1]),
                    f"particle dust{{color:{c.rgb(TONES[q - 1])},scale:2}} {c.at_block(*place, 1.2)} 0.35 0.7 0.35 0 45 force @s",
                    bar({"text": "● " * k, "color": TONES[q - 1]}),
                )
            ],
        )

    # ------------------------------------------------------------------ the lanterns to shoot
    F(
        "clic_tir",
        f"execute unless entity {has('tir')} run return run {nothing}",
        f"execute {game} if entity @s[tag=mj_im_imposteur] run return run {call('tir_faux')}",
        "scoreboard players set #pas mj_n 0",
        f"playsound entity.firework_rocket.launch master @a[tag=mj_{i},distance=..16] ~ ~ ~ 0.7 1.2",
        f"execute anchored eyes positioned ^ ^ ^4 run {call('fusee')}",
    )
    F(
        "fusee",
        "scoreboard players add #pas mj_n 1",
        "particle firework ~ ~ ~ 0 0 0 0.01 1 force",
        f"execute if entity @e[tag=mj_im_cible,distance=..1.7] run return run {call('touche')}",
        f"execute if score #pas mj_n matches ..44 positioned ^ ^ ^1 run return run {call('fusee')}",
    )
    F(
        "touche",
        "particle flash{color:-1} ~ ~ ~ 0 0 0 0 1 force",
        "particle firework ~ ~ ~ 0 0 0 0.16 50 force",
        f"playsound entity.firework_rocket.blast master @a[tag=mj_{i},distance=..60] ~ ~ ~ 4 1",
        f"execute as @e[tag=mj_im_cible,distance=..1.7,sort=nearest,limit=1] run {call('cible_neuve')}",
        call("tir_compte"),
    )
    F("tir_faux", mine("entity.firework_rocket.launch", 0.5, 1.2), call("tir_compte"))
    F(
        "tir_compte",
        "scoreboard players add @s mj_im_tirs 1",
        bar(say("Lanternes  ", YELLOW), c.number("@s", "mj_im_tirs"), say(f"/{SHOTS}")),
        f"execute if score @s mj_im_tirs matches ..{SHOTS - 1} run return 0",
        "scoreboard players set @s mj_im_tirs 0",
        f"scoreboard players set #tache mj_n {NUMBER['tir']}",
        call("avance"),
    )
    low, high = SKY["x1"] + c.cx, SKY["x2"] + c.cx
    F(
        "cible_neuve",  # it comes back somewhere else, from the left
        "data modify entity @s teleport_duration set value 0",
        f"execute store result storage {ST} q.x int 1 run random value {low}..{low + 10}",
        f"execute store result storage {ST} q.y int 1 run random value {Y + SKY['y1']}..{Y + SKY['y2']}",
        f"execute store result storage {ST} q.z int 1 run random value {SKY['z1']}..{SKY['z2']}",
        f"{call('cible_pose')} with storage {ST} q",
    )
    F("cible_pose", f"$execute in {DIM} run tp @s $(x) $(y) $(z) ~40 0")
    F(
        "cible_vole",
        "data modify entity @s teleport_duration set value 20",
        "tp @s ~1.5 ~ ~ ~14 ~",
        "execute store result score #x mj_n run data get entity @s Pos[0]",
        f"execute if score #x mj_n matches {high}.. run {call('cible_neuve')}",
    )

    # ------------------------------------------------------------------ the windows
    open_ = lambda number, *more: (
        f"scoreboard players set @s mj_im_ouvre {number}",
        "scoreboard players set @s mj_im_page 0",
        f"{busy} 0",
        "tag @s add mj_im_fen",
        *more,
        call("vue"),
    )
    draw = f"execute store result score @s mj_im_variante run random value 0..{epreuves.VARIANTS - 1}"
    for k, name in OPENED.items():
        if name == "fils":
            more = (
                *[f"tag @s remove mj_im_b{q}" for q in range(4)],
                "scoreboard players set @s mj_im_fil 0",
                draw,
            )
        elif name == "feuilles":
            more = tuple(f"tag @s remove mj_im_b{q}" for q in range(10))
        elif name == "talismans":
            more = (
                *[f"tag @s remove mj_im_b{q}" for q in range(7)],
                call("eteint"),
                call("eteint"),
                call("eteint"),
            )
        elif name == "fioles":
            more = ()
        else:
            more = (draw,)
        F(f"ouvre_{name}", *open_(k, *more))
    F(
        "eteint",  # three of the seven still have their strength, at most
        "execute store result score #r mj_n run random value 0..6",
        *[f"execute if score #r mj_n matches {q} run tag @s add mj_im_b{q}" for q in range(7)],
    )
    F(
        "vue",  # shows the window of what they do, as it is now
        f"execute store result storage {ST} w.v int 1 run scoreboard players get @s mj_im_variante",
        f"execute store result storage {ST} w.p int 1 run scoreboard players get @s mj_im_page",
        *[
            f'execute if score @s mj_im_ouvre matches {k} run return run {call("vue_suite")} {{m:"{name}"}}'
            for k, name in CHAINS.items()
        ],
        f"execute if score @s mj_im_ouvre matches {NUMBER['fils']} run return run {call('vue_fils')}",
        f"execute if score @s mj_im_ouvre matches {NUMBER['fioles']} run return run {call('vue_fioles')}",
        *[f"execute store success storage {ST} w.b{q} int 1 if entity @s[tag=mj_im_b{q}]" for q in range(10)],
        *[
            f"execute if score @s mj_im_ouvre matches {LAMPS} store result storage {ST} w.b{q} int 1 run scoreboard players get #{i}_b{q} mj_n"
            for q in range(5)
        ],
        *[
            f'execute if score @s mj_im_ouvre matches {k} run data modify storage {ST} w.m set value "{name}"'
            for k, (name, _) in (BITS | {LAMPS: ("lumieres", 5)}).items()
        ],
        f"{call('montre_bits')} with storage {ST} w",
    )
    F("montre_bits", "$zmenu open mj_im_$(m) @s false " + " ".join(f"b{q}:$(b{q})" for q in range(10)))
    F(
        "vue_suite",
        f'$data modify storage {ST} w.m set value "$(m)"',
        f"{call('vue_page')} with storage {ST} w",
        f"execute if score @s mj_im_ouvre matches {NUMBER['etoiles']} run return run {call('montre_etoiles')} with storage {ST} w",
        f"{call('montre')} with storage {ST} w",
    )
    F("vue_page", f"$data modify storage {ST} w.args set from storage {ST} vues.$(m)[$(v)][$(p)]")
    F("montre", "$zmenu open mj_im_$(m) @s false $(args)")
    F("montre_etoiles", "$zmenu open mj_im_etoiles_$(v) @s false $(args)")
    F(
        "vue_fils",
        "scoreboard players set #v mj_n 0",
        *[
            f"execute if entity @s[tag=mj_im_b{q}] run scoreboard players add #v mj_n {2**q}"
            for q in range(4)
        ],
        f"execute store result storage {ST} w.k int 1 run scoreboard players get #v mj_n",
        *[f"execute store success storage {ST} w.b{q} int 1 if entity @s[tag=mj_im_b{q}]" for q in range(4)],
        *[
            f"execute if score @s mj_im_fil matches {q + 1} run data modify storage {ST} w.b{q} set value 1"
            for q in range(4)
        ],
        f"{call('vue_cordes')} with storage {ST} w",
        f"{call('montre_fils')} with storage {ST} w",
    )
    F(
        "vue_cordes",
        f"$data modify storage {ST} w.o set from storage {ST} cordes[$(v)][$(k)]",
        f"$data modify storage {ST} w.args set from storage {ST} prises[$(v)]",
    )
    F("montre_fils", "$zmenu open mj_im_fils @s false o:$(o) l0:$(b0) l1:$(b1) l2:$(b2) l3:$(b3) $(args)")
    empty = " ".join(f"f{q}:%s" for q in range(5))
    F(
        "vue_fioles",
        f'data modify storage {ST} w merge value {{m:"fioles",args:"{empty % (("vide",) * 5)} m:0"}}',
        f"execute if score @s {score('fioles')} matches 1.. run "
        + keep("w.args", f'"{empty % (("bleu",) * 5)} m:1"'),
        *[
            f"execute if score @s {score('fioles')} matches 2 if score @s mj_im_fiole matches {q} run "
            + keep("w.args", '"' + empty % tuple("rouge" if k == q else "bleu" for k in range(5)) + ' m:1"')
            for q in range(5)
        ],
        f"{call('montre')} with storage {ST} w",
    )
    F(
        "ferme",
        "tag @s remove mj_im_fen",
        "scoreboard players set @s mj_im_ouvre 0",
        f'function {c.NS}:menu {{menu:"mj_lg_ferme"}}',
    )
    F(
        "case",  # a square of a window: #o, from 0
        "execute unless score @s mj_im_ouvre matches 1.. run return 0",
        f"scoreboard players remove #o mj_n {epreuves.CLICK}",
        f"execute if score @s mj_im_ouvre matches {NUMBER['fils']} run return run {call('case_fils')}",
        f"execute if score @s mj_im_ouvre matches {NUMBER['fioles']} run return run {call('case_fioles')}",
        *[
            f"execute if score @s mj_im_ouvre matches {k} run return run {call(f'case_{name}')}"
            for k, (name, _) in BITS.items()
        ],
        f"execute if score @s mj_im_ouvre matches {LAMPS} run return run {call('case_lumieres')}",
        *[
            f'execute if score @s mj_im_ouvre matches {k} run data modify storage {ST} w.m set value "{name}"'
            for k, name in CHAINS.items()
        ],
        f"execute store result storage {ST} w.v int 1 run scoreboard players get @s mj_im_variante",
        f"execute store result storage {ST} w.p int 1 run scoreboard players get @s mj_im_page",
        f"{call('juste')} with storage {ST} w",
        f"execute unless score #o mj_n = #r mj_n run return run {call('case_fausse')}",
        "scoreboard players add @s mj_im_page 1",
        mine("block.note_block.hat", 0.6, 1.6),
        *[
            f"execute if score @s mj_im_ouvre matches {k} if score @s mj_im_page matches {len(epreuves.SUITES[name][0])}.. run return run {call('code_bon' if k == CODE else 'case_fin')}"
            for k, name in CHAINS.items()
        ],
        call("vue"),
    )
    F("juste", f"$execute store result score #r mj_n run data get storage {ST} suites.$(m)[$(v)][$(p)]")
    F(
        "case_fausse",
        "scoreboard players set @s mj_im_page 0",
        mine("block.note_block.bass", 0.8, 0.6),
        call("vue"),
    )
    F("case_fin", "scoreboard players operation #tache mj_n = @s mj_im_ouvre", call("ferme"), call("avance"))
    F(
        "case_feuilles",
        *[f"execute if score #o mj_n matches {q} run tag @s add mj_im_b{q}" for q in range(10)],
        mine("block.azalea_leaves.break", 0.8, 1.2),
        "execute if entity @s["
        + ",".join(f"tag=mj_im_b{q}" for q in range(10))
        + f"] run return run {call('case_fin')}",
        call("vue"),
    )
    F(
        "case_talismans",
        "scoreboard players set #a mj_n 0",
        *[
            f"execute if score #o mj_n matches {q} store success score #a mj_n run tag @s add mj_im_b{q}"
            for q in range(7)
        ],
        *[  # one that already had its strength loses it
            f"execute if score #a mj_n matches 0 if score #o mj_n matches {q} run tag @s remove mj_im_b{q}"
            for q in range(7)
        ],
        mine("block.respawn_anchor.charge", 0.4, 1.6),
        "execute if entity @s["
        + ",".join(f"tag=mj_im_b{q}" for q in range(7))
        + f"] run return run {call('case_fin')}",
        call("vue"),
    )
    F(
        "case_fils",  # 0 to 3: a cord; 10 to 13: a hook
        "execute if score #o mj_n matches ..3 run scoreboard players operation @s mj_im_fil = #o mj_n",
        "execute if score #o mj_n matches ..3 run scoreboard players add @s mj_im_fil 1",
        f"execute if score #o mj_n matches ..3 run return run {call('vue')}",
        "scoreboard players set #a mj_n 0",
        *[
            f"execute if score @s mj_im_variante matches {v} if score @s mj_im_fil matches {q + 1} if score #o mj_n matches {10 + hook} run scoreboard players set #a mj_n {q + 1}"
            for v, wires in enumerate(epreuves.WIRES)
            for q, hook in enumerate(wires)
        ],
        f"execute if score #a mj_n matches 0 run return run {call('rate')}",
        *[f"execute if score #a mj_n matches {q + 1} run tag @s add mj_im_b{q}" for q in range(4)],
        "scoreboard players set @s mj_im_fil 0",
        mine("block.tripwire.attach", 1, 1.3),
        "execute if entity @s["
        + ",".join(f"tag=mj_im_b{q}" for q in range(4))
        + f"] run return run {call('case_fin')}",
        call("vue"),
    )
    F(
        "case_fioles",
        f"execute if score #o mj_n matches 20 if score @s {score('fioles')} matches 0 run return run {call('verse')}",
        f"execute unless score @s {score('fioles')} matches 2 run return run {call('rate')}",
        f"execute unless score #o mj_n = @s mj_im_fiole run return run {call('rate')}",
        call("case_fin"),
    )
    F(
        "verse",
        f"scoreboard players set @s mj_im_fio {REACTION}",
        "execute store result score @s mj_im_fiole run random value 0..4",
        mine("item.bottle.empty", 1, 1),
        call("case_fin"),
        bar(say(f"Reviens dans {REACTION // 20} secondes", YELLOW)),
    )
    F(
        "reagit",  # the water is ready
        "scoreboard players set @s mj_im_fio 0",
        f"execute unless entity {has('fioles', 1)} run return 0",
        f"scoreboard players set @s {score('fioles')} 2",
        call("liste"),
        mine("block.brewing_stand.brew", 0.8, 1.2),
        c.tell(
            "@s",
            say("L'eau de la source a réagi : ", YELLOW),
            say("retourne prendre la fiole rouge.", "white"),
        ),
    )

    # ------------------------------------------------------------------ one more thing done
    F(
        "avance",  # as who finished a stage of the task #tache
        f"{busy} 0",
        f"execute {game} if entity @s[tag=mj_im_imposteur] run return run {call('semblant')}",
        *[
            f"execute if score #tache mj_n matches {NUMBER[name]} run return run {call(f'etape_{name}')}"
            for name in LONG
        ],
        call("reussi"),
    )
    for name in LONG:
        F(
            f"etape_{name}",
            f"scoreboard players add @s {score(name)} 1",
            f"execute if score @s {score(name)} matches {len(STAGES[name])}.. run return run {call('reussi')}",
            mine("block.note_block.chime", 0.8, 1.3),
            *(
                []
                if name == "fioles"
                else [
                    f"execute if score @s {score(name)} matches {k} run "
                    + bar(say("Ensuite : ", YELLOW), say(f"{navire.NAMES[ROOM[place]]}, {words}", "white"))
                    for k, (place, words) in enumerate(STAGES[name])
                    if k
                ]
            ),
            call("liste"),
        )
    F(
        "reussi",  # as who did the task #tache
        *[
            f"execute if score #tache mj_n matches {k} run tag @s {does}"
            for k in range(1, len(WORK) + 1)
            for does in (f"remove mj_im_t{k}", f"add mj_im_d{k}")
        ],
        "scoreboard players add @s mj_im_fait 1",
        mine(f"{c.NS}:kami.im_tache", 0.9),
        *c.title("@s", " ", {"text": "✔ Tâche terminée", "color": GREEN}, GREEN, 20),
        call("compte"),
        call("liste"),
        "execute if entity @s[" + ",".join(f"tag=!mj_im_{k}" for k in work) + f"] run {call('tout_fait')}",
    )
    F(
        "semblant",  # the gauge of the crew would not move, and somebody could see it
        mine("block.note_block.chime", 0.6, 0.8),
        bar(say("Tu fais semblant : ", RED), say("rien n'est compté", "white")),
    )
    F(
        "tout_fait",
        f"execute {visit} run return run {call('encore')}",
        f"execute if entity @s[tag=mj_im_fantome] run return run {call('repos')}",
        c.tell("@s", say("Toutes tes tâches sont faites. ", GREEN), say("Ouvre l'œil !", "white")),
    )
    F(
        "repos",
        *c.title("@s", "bravo", "tes tâches sont faites : regarde la fin", GREEN),
        call("esprit_libre"),
    )
    F(
        "encore",
        "scoreboard players set @s mj_im_fait 0",
        f"execute store result score {c.n('commune')} run random value 1..2",
        call("taches"),
        c.tell("@s", say("Bravo ! Voici d'autres tâches.", GREEN)),
    )
    F(
        "compte",  # what is done, out of what there is to do; who leaves takes theirs away
        f"execute store result score {c.n('total')} if entity @a[tag=mj_vivant_{i},tag=!mj_im_imposteur]",
        f"scoreboard players operation {c.n('total')} *= #{TASKS} mj_n",
        f"scoreboard players set {c.n('faits')} 0",
        f"scoreboard players operation {c.n('faits')} += @a[tag=mj_vivant_{i},tag=!mj_im_imposteur] mj_im_fait",
        f"scoreboard players operation #v mj_n = {c.n('faits')}",
        f"scoreboard players operation #v mj_n *= #{annonces.NOTCH} mj_n",
        f"execute if score {c.n('total')} matches 1.. run scoreboard players operation #v mj_n /= {c.n('total')}",
        f"execute store result storage {ST} j.g int 1 run scoreboard players get #v mj_n",
        f"{call('avancee')} with storage {ST} j",
    )
    F("avancee", f"$data modify storage {c.NS}:hud t.g set from storage {ST} avancees[$(g)]")

    # ------------------------------------------------------------------ every tick, every second
    F(
        "agit",  # as who has their hands on something
        *[
            f"execute if score @s mj_im_tache matches {h} run return run {call(f'tient_{h}')}"
            for h, *_ in HOLDS
        ],
        f"execute if score @s mj_im_tache matches {min(NEEDLES)}..{max(NEEDLES)} run return run {call('balance')}",
        f"execute if score @s mj_im_tache matches {WHEEL} run return run {call('tient_barre')}",
        f"execute if score @s mj_im_tache matches {EXAM} run return run {call('passe_examen')}",
        f"execute if score @s mj_im_tache matches {LISTEN} run return run {call('ecoute')}",
    )
    glint = lambda who, at, what="end_rod", count=3: (
        f"execute as {who} at @s run particle {what} {at} 0.22 0.3 0.22 0.01 {count} force @s"
    )
    over = {"examen": 0.8, "coeur": 2, "tir": 2.6, "reglage_vent": 2.6, "reglage_tonnerre": 2.6, "barre": 2.6}
    marks = []
    for name, stages in STAGES.items():
        for s, (place, _) in enumerate(stages):
            if name == "fioles" and s == 1:
                continue
            who = f"@a[tag=mj_im_t{NUMBER[name]}{stage(name, s)}]"
            if name == "coeur":
                marks += [glint(who, c.at_block(*q, 2.4), count=1) for q in CRYSTALS]
            else:
                x, z, dx, dz = SPOTS[place]
                marks.append(glint(who, c.at_block(x + 0.45 * dx, z + 0.45 * dz, over.get(place, 2))))
    F("eclats", *marks)  # each one only sees what they have to do
    texts = lambda v: "[" + ",".join(f'"{t}"' for t in v) + "]"
    components = lambda v: "[" + ",".join(SNBT(t) for t in v) + "]"
    masks = lambda v: [
        "".join(epreuves.CORD[v, q] for q in range(4) if mask >> q & 1) or epreuves.STAY for mask in range(16)
    ]
    hooks = lambda wires: " ".join(
        f"p{hook}:{list(epreuves.CORDS)[q]}" for q, hook in sorted(enumerate(wires), key=lambda t: t[1])
    )
    c.load += [
        *(f"scoreboard objectives add {score(name)} dummy" for name in LONG),
        *(f"scoreboard players set #{k} mj_n {k}" for k in (-1, TASKS, BEAT, annonces.NOTCH, 80)),
        keep("jauges", components(annonces.show(f"jauge_{k}") for k in range(annonces.NOTCH + 1))),
        keep(
            "avancees",
            texts(annonces.char(f"taches_{k}") + epreuves.STEP[-1] for k in range(annonces.NOTCH + 1)),
        ),
        *(
            keep(f"aiguilles.{goal}", components(annonces.needle(k, goal) for k in range(annonces.SWING + 1)))
            for goal in GREEN_ZONE
        ),
        *(
            keep(f"suites.{name}", str([[q - epreuves.CLICK for q in v] for v in epreuves.SUITES[name]]))
            for name in CHAINS.values()
        ),
        *(
            keep(f"vues.{name}", "[" + ",".join(texts(v) for v in epreuves.VIEWS[name]) + "]")
            for name in CHAINS.values()
        ),
        keep("cordes", "[" + ",".join(texts(masks(v)) for v in range(epreuves.VARIANTS)) + "]"),
        keep("prises", texts(hooks(w) for w in epreuves.WIRES)),
    ]
    c.data("predicate/im_gauche.json", c.keys(left=True))
    c.data("predicate/im_droite.json", c.keys(right=True))
    return SCORES


SCORES = (
    "tache", "j", "pas", "ouvre", "page", "variante", "fil", "fiole", "fio", "rang", "manche", "a1", "a2", "a3", "a4",
    "cap", "vit", "tirs", "fait",
)  # fmt: skip
TAGS = [f"{k}{n}" for k in "td" for n in range(1, len(WORK) + 1)] + [f"b{k}" for k in range(10)]
assert set(ROOM.values()) <= set(ROOMS), ROOM
