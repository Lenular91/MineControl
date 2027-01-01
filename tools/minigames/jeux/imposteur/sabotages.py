"""The impostor: what they break, and how the others mend it. Doors, lanterns, messages; and two that end the game.

One at a time, and never two in a row: the ship needs a rest. The dragon's heart and the greenhouse count down; a
meeting stops everything.
"""

from jeux.imposteur import epreuves, navire
from jeux.imposteur.besognes import CODE, LAMPS
from jeux.imposteur.navire import ROOMS, Y

LIGHTS, HEART, PLANTS, LETTERS = (value for value, *_ in epreuves.SABOTAGES)
CALM, PAUSE = 15, 30  # seconds before the first one, between two of them
DEADLINE = 45  # seconds to save the ship
HAND = 6  # seconds a hand of stone keeps its warmth: two players, or one who runs
SHUT, LOCK = 10, 30  # seconds of closed doors; before the same ones close again
DOOR = ("mangrove_planks", "smooth_quartz")  # its foot, its paper
CRISES = {"coeur": "Cœur du dragon", "serre": "Serre"}  # score -> what the bar says


def closed_doors(g):
    """room -> [(box of its foot, box of its paper, who would be in the way)]"""
    out = {}
    for x1, z1, x2, z2, room in g["doors"]:
        who = f"x={x1},y={Y + 1},z={z1},dx={x2 - x1},dy=2,dz={z2 - z1}"
        out.setdefault(room, []).append(
            (f"{x1} {Y + 1} {z1} {x2} {Y + 1} {z2}", f"{x1} {Y + 2} {z1} {x2} {Y + 3} {z2}", who)
        )
    return out


def write(c, g):
    F, call, bar, say, ST, DIM, i, n = c.F, c.call, c.bar, c.say, c.ST, c.DIM, c.i, c.n
    state, tell, title, sound, mine, near, here = c.state, c.tell, c.title, c.sound, c.mine, c.near, c.here
    alive, good, PLAY = c.alive, c.good, c.PLAY
    YELLOW, RED, GREEN = c.YELLOW, c.RED, c.GREEN
    rooms, doors = list(ROOMS), closed_doors(g)
    shut = [(rooms.index(room) + 1, room) for room in doors]
    calm = lambda key, value="0": f"if score {n(key)} matches {value}"
    ours = "execute unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return 0"

    # ------------------------------------------------------------------ the doors
    for k, room in shut:
        F(
            f"ferme_{room}",  # never on somebody
            *[
                f"execute in {DIM} positioned 0 0 0 unless entity @a[{who}] run fill {box} {block} replace air"
                for foot, paper, who in doors[room]
                for box, block in ((foot, DOOR[0]), (paper, DOOR[1]))
            ],
            f"execute in {DIM} run playsound block.bamboo_wood_door.close master {here} {c.middle(room)} 2.5 0.6",
        )
        F(
            f"rouvre_{room}",
            *[
                f"execute in {DIM} run fill {box} air replace {block}"
                for foot, paper, _ in doors[room]
                for box, block in ((foot, DOOR[0]), (paper, DOOR[1]))
            ],
            f"execute in {DIM} run playsound block.bamboo_wood_door.open master {here} {c.middle(room)} 1.5 0.8",
        )
    F(
        "portes_tic",  # once a second, while some are closed
        f"scoreboard players remove {n('portes')} 1",
        *[
            line
            for k, room in shut
            for line in (
                f"execute if score {n(f'p{k}')} matches {LOCK + 1} run {call(f'rouvre_{room}')}",
                f"execute if score {n(f'p{k}')} matches 1.. run scoreboard players remove {n(f'p{k}')} 1",
            )
        ],
    )
    F(
        "portes_fin",
        *[
            line
            for k, room in shut
            for line in (
                f"execute if score {n(f'p{k}')} matches {LOCK + 1}.. run {call(f'rouvre_{room}')}",
                f"scoreboard players set {n(f'p{k}')} 0",
            )
        ],
        f"scoreboard players set {n('portes')} 0",
    )

    # ------------------------------------------------------------------ the impostor chooses
    ready = " ".join(("execute", calm("crise"), calm("noir"), calm("brouille"), calm("sab")))
    F(
        "sabote",  # the click with the mask
        f"execute unless {state(PLAY)[3:]} run return 0",
        ours,
        f"data modify storage {ST} s set value {{p:0,s:0}}",
        f"execute {calm('crise')} run data modify storage {ST} s.p set value 1",
        f"{ready} run data modify storage {ST} s.s set value 1",
        call("ou_suis_je"),
        "tag @s add mj_im_fen",
        f"data modify storage {ST} s.o set from storage {ST} c.o",
        f"{call('ouvre_sabotage')} with storage {ST} s",
    )
    F("ouvre_sabotage", "$zmenu open mj_im_sabotage @s false o:$(o) p:$(p) s:$(s)")
    F(
        "sabotage",  # #o: 201 to 204, or a door
        "tag @s remove mj_im_fen",
        f"execute unless {state(PLAY)[3:]} run return 0",
        ours,
        f"execute if score #o mj_n matches {epreuves.DOOR}.. run return run {call('porte')}",
        f"scoreboard players operation #v mj_n = {n('sab')}",
        "scoreboard players add #v mj_n 19",
        "scoreboard players operation #v mj_n /= #20 mj_n",
        f"execute if score {n('sab')} matches 1.. run return run "
        + bar(say("Prochain sabotage dans ", RED), c.number("#v"), say(" s", RED)),
        f"{ready} run return run {call('declenche')}",
        bar(say("Quelque chose est déjà cassé", RED)),
    )
    F(
        "porte",
        f"execute unless score {n('crise')} matches 0 run return run "
        + bar(say("Pas pendant une alerte", RED)),
        f"scoreboard players remove #o mj_n {epreuves.DOOR}",
        *[
            line
            for k, room in shut
            for line in (
                f"execute if score #o mj_n matches {k} if score {n(f'p{k}')} matches 1.. run return run "
                + bar(say("Ces portes viennent de servir", RED)),
                f"execute if score #o mj_n matches {k} run {call(f'ferme_{room}')}",
                f"execute if score #o mj_n matches {k} run return run {call(f'verrou_{k}')}",
            )
        ],
    )
    for k, _ in shut:
        F(
            f"verrou_{k}",
            f"scoreboard players set {n(f'p{k}')} {LOCK + SHUT + 1}",
            f"scoreboard players set {n('portes')} {LOCK + SHUT + 2}",
            bar(say("Portes fermées", RED)),
        )
    F(
        "declenche",
        f"scoreboard players set {n('sab')} {20 * PAUSE}",
        sound(here, f"{c.NS}:kami.im_alarme", 0.7),
        f"execute if score #o mj_n matches {LIGHTS} run return run {call('noir')}",
        f"execute if score #o mj_n matches {HEART} run return run {call('coeur')}",
        f"execute if score #o mj_n matches {PLANTS} run return run {call('serre')}",
        f"execute if score #o mj_n matches {LETTERS} run return run {call('brouille')}",
    )
    banner = lambda words, stay=45: c.banner(here, "sabotage", {"text": words, "color": YELLOW}, stay)

    # ------------------------------------------------------------------ the lanterns
    F(
        "noir",
        f"scoreboard players set {n('noir')} 1",
        *[f"execute store result score {n(f'b{k}')} run random value 0..1" for k in range(3)],
        f"scoreboard players set {n('b3')} 0",
        f"scoreboard players set {n('b4')} 0",
        f"effect give {good} darkness infinite 0 true",
        *banner("les lanternes s'éteignent : les leviers sont à la Lanternerie"),
        sound(here, "block.fire.extinguish", 0.8, 0.6),
    )
    F(
        "clic_lumieres",
        f"execute if score {n('noir')} matches 0 run return run " + bar(say("Les lanternes brillent déjà.")),
        f"scoreboard players set @s mj_im_ouvre {LAMPS}",
        "scoreboard players set @s mj_im_tache 0",
        "tag @s add mj_im_fen",
        call("vue"),
    )
    F(
        "case_lumieres",
        f"execute if score {n('noir')} matches 0 run return run {call('ferme')}",
        *[
            f"execute if score #o mj_n matches {k} store success score {n(f'b{k}')} if score {n(f'b{k}')} matches 0"
            for k in range(5)
        ],
        mine("block.lever.click", 0.8, 1.2),
        "scoreboard players set #a mj_n 0",
        *[f"scoreboard players operation #a mj_n += {n(f'b{k}')}" for k in range(5)],
        f"execute if score #a mj_n matches 5 run return run {call('rallume')}",
        f"execute as @a[tag=mj_im_fen,scores={{mj_im_ouvre={LAMPS}}}] run {call('vue')}",
    )
    F(
        "rallume",
        f"execute as @a[tag=mj_im_fen,scores={{mj_im_ouvre={LAMPS}}}] run {call('ferme')}",
        call("eclaire"),
        tell(here, say("Les lanternes brillent à nouveau.", YELLOW)),
        sound(here, "item.firecharge.use", 0.6, 1.2),
    )
    F("eclaire", f"scoreboard players set {n('noir')} 0", f"effect clear {c.playing} darkness")

    # ------------------------------------------------------------------ the letters
    lists = f"execute as {c.playing} run {call('liste')}"
    F(
        "brouille",
        f"scoreboard players set {n('brouille')} 1",
        lists,
        *banner("les messages sont brouillés : le pupitre est à la Volière"),
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_vue=1..}}] at @s run {call('rentre')}",
    )
    F(
        "clic_appel",
        f"execute if score {n('brouille')} matches 0 run return run " + bar(say("Aucun message à réparer.")),
        call("aiguille_13"),
    )
    F(
        "repond",
        "scoreboard players set @s mj_im_tache 0",
        call("clair"),
        tell(here, say("Les messages passent à nouveau.", YELLOW)),
        sound(here, "block.note_block.chime", 1, 1.4),
    )
    F("clair", f"scoreboard players set {n('brouille')} 0", lists)

    # ------------------------------------------------------------------ the dragon's heart: two hands of stone
    start = lambda key, words, *more: (
        f"scoreboard players set {n('crise')} {20 * DEADLINE}",
        f"scoreboard players set {n(key)} 1",
        *more,
        *banner(words, 70),
        call("alarme"),
    )
    F(
        "coeur",
        *start(
            "coeur",
            "touchez les deux mains de pierre, ensemble !",
            f"scoreboard players set {n('m1')} 0",
            f"scoreboard players set {n('m2')} 0",
        ),
    )
    for k in (1, 2):
        F(
            f"clic_main_{k}",
            f"execute if score {n('coeur')} matches 0 run return run " + bar(say("La pierre est froide.")),
            f"scoreboard players set {n(f'm{k}')} {20 * HAND}",
            near("block.respawn_anchor.charge", 1, 1.2),
            f"execute if score {n('m1')} matches 1.. if score {n('m2')} matches 1.. run return run {call('sauve')}",
            bar(say("La main se réchauffe : ", YELLOW), say("vite, l'autre !", "white")),
        )

    # ------------------------------------------------------------------ the greenhouse: a code in two places
    F(
        "serre",
        *start(
            "serre",
            "tapez le code à la Serre et à la Salle du plan !",
            f"scoreboard players set {n('k1')} 0",
            f"scoreboard players set {n('k2')} 0",
            f"execute store result score {n('code')} run random value 0..{epreuves.VARIANTS - 1}",
        ),
    )
    for k in (1, 2):
        F(
            f"clic_code_{k}",
            f"execute if score {n('serre')} matches 0 run return run " + bar(say("Aucun code à taper.")),
            f"execute if score {n(f'k{k}')} matches 1 run return run "
            + bar(say("Ce code est déjà bon : ", GREEN), say("à l'autre pupitre !", "white")),
            f"scoreboard players set @s mj_im_ouvre {CODE}",
            "scoreboard players set @s mj_im_page 0",
            "scoreboard players set @s mj_im_tache 0",
            f"scoreboard players operation @s mj_im_variante = {n('code')}",
            f"scoreboard players set @s mj_im_pas {k}",
            "tag @s add mj_im_fen",
            call("vue"),
        )
    F(
        "code_bon",
        *[
            f"execute if score @s mj_im_pas matches {k} run scoreboard players set {n(f'k{k}')} 1"
            for k in (1, 2)
        ],
        call("ferme"),
        f"execute if score {n('k1')} matches 1 if score {n('k2')} matches 1 run return run {call('sauve')}",
        mine("block.note_block.chime", 0.8, 1.4),
        tell(here, say("Un code est tapé. ", YELLOW), say("Il en reste un !", "white")),
    )

    # ------------------------------------------------------------------ saved, or a meeting
    F(
        "sauve",
        call("fin_crise"),
        *title(here, " ", {"text": "Le navire est sauvé.", "color": GREEN}, GREEN, 40),
        sound(here, "block.bell.resonate", 1, 1.2),
    )
    F(
        "fin_crise",
        f"execute as @a[tag=mj_im_fen,scores={{mj_im_ouvre={CODE}}}] run {call('ferme')}",
        *[f"scoreboard players set {n(k)} 0" for k in ("crise", "coeur", "serre")],
        call("voile_ote"),
    )
    F(
        "calme",  # no sabotage lasts through a meeting
        f"execute if score {n('noir')} matches 1 run {call('eclaire')}",
        f"execute if score {n('brouille')} matches 1 run {call('clair')}",
        f"execute if score {n('crise')} matches 1.. run {call('fin_crise')}",
        call("portes_fin"),
    )
    leg = lambda veil: (
        'item modify entity @s armor.legs {function:"minecraft:set_components",components:{"minecraft:equippable":'
        f'{{slot:"legs",asset_id:"{c.NS}:ninja",swappable:false,equip_sound:"minecraft:intentionally_empty"{veil}}}}}}}'
    )
    dressed = f'execute as {alive} if items entity @s armor.legs *[custom_data~{{im:"habit"}}] run '
    F("voile", dressed + leg(f',camera_overlay:"{c.NS}:misc/im_alarme"'))
    F("voile_ote", dressed + leg(""))
    F("alarme", sound(here, f"{c.NS}:kami.im_alarme", 0.6), call("voile"))
    F(
        "crise_tic",  # every tick, while it counts down
        f"scoreboard players remove {n('crise')} 1",
        f"execute {calm('crise')} run return run {call('gagne_crise')}",
        *[
            f"execute if score {n(k)} matches 1.. run scoreboard players remove {n(k)} 1"
            for k in ("m1", "m2")
        ],
        f"scoreboard players operation #v mj_n = {n('crise')}",
        "scoreboard players operation #v mj_n %= #40 mj_n",
        f"execute if score #v mj_n matches 0 run {call('alarme')}",
        f"execute if score #v mj_n matches 20 run {call('voile_ote')}",
    )
    glint = lambda place, cond, up=2.4: (
        f"execute {cond} as {alive} at @s run particle flame {c.spot(place, up)} 0.3 0.4 0.3 0.01 8 force @s"
    )
    F(
        "eclats_pannes",  # where to go, seen by everybody
        *[
            glint(f"main_{k}", f"if score {n('coeur')} matches 1 if score {n(f'm{k}')} matches 0")
            for k in (1, 2)
        ],
        *[
            glint(f"code_{k}", f"if score {n('serre')} matches 1 if score {n(f'k{k}')} matches 0")
            for k in (1, 2)
        ],
        glint("lumieres", f"if score {n('noir')} matches 1"),
        glint("appel", f"if score {n('brouille')} matches 1"),
    )
    name = navire.NAMES
    where = {
        "coeur": "les deux mains de pierre, au Cœur du dragon",
        "serre": f"un code à la {name['serre']}, un code à la {name['plan']}",
    }
    F(
        "alerte",
        f"scoreboard players operation #v mj_n = {n('crise')}",
        "scoreboard players operation #v mj_n /= #20 mj_n",
        *[
            f"execute if score {n(k)} matches 1 run "
            + bar(say("⚠ ", RED), c.number("#v", col="white"), say(" s   ", RED), say(words, "white"))
            for k, words in where.items()
        ],
    )
    c.load.append("scoreboard players set #40 mj_n 40")
    return (
        "sab",
        "noir",
        "brouille",
        "crise",
        "coeur",
        "serre",
        "portes",
        "m1",
        "m2",
        "k1",
        "k2",
        "code",
    ) + tuple(f"p{k}" for k, _ in shut)
