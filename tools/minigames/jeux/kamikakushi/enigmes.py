"""The puzzles of Kamikakushi. Each one is drawn by lot at every game, and is made to be solved by several people.

 the lock      three tickets in the bags, the platform of each station on a board at the end of some car
 the panel     three fuses for four sockets; the diagram is at the other end of the train
 the guardians four statues to turn; each verse of the rhyme is only whispered to one player
 the bells     a tune to play again, one note longer each time
 the stones    a doll for each name, from what its bearer sees of it
 the hearts    two rooms of the burrow, both held at the same time

« aide » is the only help: a group that stays long on the same puzzle hears more and more, and never stays for ever.
Scores: ``#kamikakushi_voie3``, ``_code1``... ; what an entity is, in its own ``mj_km_id``.
"""

import math
from types import SimpleNamespace

from jeux.kamikakushi.foret import FL, TZ
from jeux.kamikakushi.terrier import CELL, ENTRY, EXIT, walk
from outils.dessin.maisons import Y

HELP = (2400, 4800, 7200)  # ticks on the same puzzle: a hint, a better one, then the answer
BREATH, BACK = 100, 40  # ticks one can run in a row; from there on one runs again
STATIONS = ("Kirihara", "Sumizome", "Yobikoe", "Nemuri", "Kagemori", "Tsukiyo")
BOARDS = ((1, 4), (3, 6), (5, 2))  # the stations of the board of each car
TICKETS = ((1, 2), (3, 4), (5, 6))  # the two stations where each ticket may go
FUSES = (("rouge", "#ff5a5a"), ("bleu", "#6fa8ff"), ("jaune", "#ffd65c"))
SOCKETS = 4
RANKS = ("premier", "deuxième", "troisième", "quatrième")
TURNS = (  # where a guardian looks: its yaw, and how the rhyme says it
    (-90, "ne quitte pas le chemin des yeux"),
    (0, "regarde d'où tu viens"),
    (90, "s'est tourné vers les arbres"),
    (180, "regarde où tu vas"),
)
TUNES = (3, 4, 5)  # notes of each round of the bells
STEP = 14  # ticks between two notes
TONES = (0.6, 0.76, 0.95, 1.27)
MISSING = (  # name, year, what the stone says, what one sees of the doll, what is told once it is given back
    (
        "Kiyo, 9 ans",
        "1926",
        "Elle croyait jouer.",
        "un bandeau noué sur ses yeux, comme pour compter",
        "Kiyo, 9 ans, 1926. Elle croyait jouer à cache-cache.",
    ),
    (
        "Haru",
        "1951",
        "Il était revenu chercher la petite fille.",
        "une lampe-tempête dans son dos, une toute petite chaussure dans sa main",
        "Haru, 1951. Il était revenu chercher la petite fille.",
    ),
    (
        "Les jumeaux Aoki",
        "1963",
        "Partis ensemble.",
        "deux visages cousus sur une seule tête",
        "Les jumeaux Aoki, 1963. Une seule poupée pour deux.",
    ),
    (
        "Mme Tachibana",
        "1978",
        "Quelqu'un l'appelait maman.",
        "un prénom de garçon brodé à l'intérieur du col",
        "Mme Tachibana, 1978. Elle avait entendu la voix de son fils.",
    ),
    (
        "Un contrôleur",
        "1994",
        "Son train est reparti sans lui.",
        "une casquette, et une pince à billets",
        "Un contrôleur, 1994. Son train est reparti sans lui.",
    ),
    (
        "Deux campeurs",
        "2003",
        "On n'a retrouvé que la tente.",
        "une odeur de feu de bois, de la ficelle et un piquet",
        "Deux campeurs, 2003. On n'a retrouvé que la tente.",
    ),
    (
        "Une conductrice",
        "2011",
        "Elle voulait voir ce qu'il y avait sur la voie.",
        "un gant de cuir, et une clé de cabine au bout d'un ruban rouge",
        "Une conductrice, 2011. Elle était descendue voir ce qu'il y avait sur la voie.",
    ),
    (
        "",
        "",
        "La pierre est neuve.",
        "rien : aucun nom, aucune marque, et la laine est encore humide",
        "Pas de nom. La laine est encore humide.",
    ),
)
NAMELESS = len(MISSING)
AROUND = 6.5  # the stones, from the altar
HELD, SQUEEZE = 600, 100  # ticks a heart stays held by somebody alone; ticks for both together
PALE, GREY, RED, GOLD, BLUE = "#b9c8e8", "gray", "#ff5a5a", "#ffd65c", "#6fd0ff"
SCORES = (
    *(f"voie{s}" for s in range(1, 7)),
    *(f"{what}{k}" for what in ("bil", "code", "cad") for k in (1, 2, 3)),
    *(f"{what}{k}" for what in ("sch", "bor") for k in range(SOCKETS)),
    *(f"{what}{k}" for what in ("gar", "ver") for k in range(4)),
    *(f"not{k}" for k in range(max(TUNES))),
    *("gok", "apres", "cl", "mel", "rep", "tour", "err", "coe", "serre", "aide", "feu"),
)


def pairs(g):
    """Rooms for the two hearts: far from each other, and one alone still has the time to go."""
    away = lambda a, b: sum(
        math.dist(g["noeuds"][p], g["noeuds"][q])
        for p, q in zip(walk(g["suite"], a, b), walk(g["suite"], a, b)[1:])
    )
    found = [
        (a, b)
        for a in range(16)
        for b in range(a + 1, 16)
        if not {a, b} & {ENTRY, EXIT, CELL} and 42 <= away(a, b) <= 70
    ]
    out = []
    for a, b in found:
        if not {a, b} & {k for pair in out for k in pair}:
            out.append((a, b))
    assert len(out) >= 4, "too few pairs of rooms for the hearts"
    return out[:4]


def rules(g, k):
    """Writes the functions of the puzzles. k: the helpers of kamikakushi.py. Returns what its scenes call."""
    F, n, call, put, at, also = k.F, k.n, k.call, k.put, k.at, k.also
    alive, free, here, NS, ST, SNBT, cx = k.alive, k.free, k.here, k.NS, k.ST, k.SNBT, g["x"]
    sound, near, tell, title, ours, notice = k.sound, k.near, k.tell, k.title, k.ours, k.notice
    draw = lambda name, a, b: f"execute store result score {n(name)} run random value {a}..{b}"
    copy = lambda to, of: f"scoreboard players operation {n(to)} = {n(of)}"
    same = lambda *names: " ".join(f"if score {n(a)} = {n(b)}" for a, b in names)
    tag = lambda *tags: ",".join(f'"{t}"' for t in ("mj_km_ent", *tags))
    moi = "@a[tag=mj_km_moi,limit=1]"
    click = [
        k.clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
    ]
    done = "tag @a remove mj_km_moi"
    white = lambda text: {"text": text, "color": "white"}
    grey = lambda text: {"text": text, "color": GREY}

    def text(x, y, z, yaw, content, size=1.0, tags=(), light=9, view=0.35, more=""):
        return (
            f"summon text_display {x} {y} {z} {{Tags:[{tag(*tags)}],Rotation:[{yaw}f,0f],view_range:{view}f,"
            f"brightness:{{sky:0,block:{light}}},{more}"
            "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
            f"scale:[{size}f,{size}f,{size}f]}},text:{SNBT(content)}}}"
        )

    touch = lambda x, y, z, w, h, *tags: (
        f"summon interaction {x} {y} {z} {{Tags:[{tag(*tags)}],width:{w}f,height:{h}f,response:1b}}"
    )
    writes = lambda who, content: (
        f"data modify entity @e[type=text_display,tag={who},limit=1] text set value {SNBT(content)}"
    )

    def help_(name, *steps):
        """« aide_name », every tick of a puzzle: what is said the longer it lasts, then again and again."""
        assert len(steps) == len(HELP)
        F(
            f"aide_{name}",
            f"scoreboard players add {n('aide')} 1",
            *[
                f"execute if score {n('aide')} matches {t} run {call(f'aide_{name}_{j}')}"
                for j, t in enumerate(HELP, 1)
            ],
            f"execute if score {n('aide')} matches {HELP[-1]}.. run {put('aide', HELP[1])}",
        )
        for j, lines in enumerate(steps, 1):
            F(f"aide_{name}_{j}", *lines, sound(here, "block.bell.resonate", 0.5, 1.4))

    hint = lambda *parts: notice(here, "foret", *parts)

    # ------------------------------------------------------------------ the lock of the driver's cab
    wall, desk_side = cx + 15.03, cx + 13.97
    F(
        "prepare",  # with the train that has stopped: what will have to be found
        *[draw(f"voie{s}", 1, 9) for s in range(1, 7)],
        *[draw(f"bil{j}", *two) for j, two in enumerate(TICKETS, 1)],
        *[
            f"execute if score {n(f'bil{j}')} matches {s} run {copy(f'code{j}', f'voie{s}')}"
            for j, two in enumerate(TICKETS, 1)
            for s in two
        ],
        *[
            f"execute store result storage {ST} q.v{s} int 1 run scoreboard players get {n(f'voie{s}')}"
            for s in range(1, 7)
        ],
        f"{call('panneaux')} with storage {ST} q",
        *[
            line
            for j in (1, 2, 3)
            for z in (round(TZ + 0.85 + 0.55 * j, 2),)
            for line in (
                text(wall, FL + 2.15, z, -90, {"text": "0", "color": GOLD}, 1.9, [f"mj_km_cad{j}"]),
                touch(cx + 15.25, FL + 1.95, z, 0.5, 0.85, "mj_km_chiffre", f"mj_km_r{j}"),
                text(
                    wall,
                    round(FL + 2.95 - 0.27 * j, 2),
                    TZ - 1.2,
                    -90,
                    grey(f"n° {j}  ............"),
                    0.8,
                    [f"mj_km_bil{j}"],
                ),
            )
        ],
        call("prepare_tableau"),
        *[draw(f"ver{j}", 0, 3) for j in range(4)],
        # they all look back when the rhyme begins: that cannot be the answer
        f"execute if score {n('ver0')} matches 1 run {put('ver0', 3)}",
    )
    F(
        "panneaux",
        *[
            "$"
            + text(
                round(x1 - 0.03, 2),
                FL + 2.05,
                TZ - 1.5,
                90,
                [
                    {"text": "CORRESPONDANCES\n", "color": GOLD},
                    white(f"{STATIONS[a - 1]}  voie $(v{a})\n{STATIONS[b - 1]}  voie $(v{b})"),
                ],
                0.85,
                ["mj_km_panneau"],
            )
            for (_, x1), (a, b) in zip(g["cars"], BOARDS)
        ],
    )
    for j, two in enumerate(TICKETS, 1):
        F(
            f"billet_{j}",
            *[
                f"execute if score {n(f'bil{j}')} matches {s} run {line}"
                for s in two
                for line in (
                    notice(
                        here,
                        "indice",
                        white(f"Destination : {STATIONS[s - 1]}."),
                        label=[{"text": f"Billet n° {j}"}],
                    ),
                    writes(f"mj_km_bil{j}", white(f"n° {j}  {STATIONS[s - 1]}")),
                )
            ],
            sound(here, "item.book.page_turn", 1, 0.7),
        )
    F(
        "chiffre",  # as a wheel of the lock
        *click,
        done,
        *[f"execute if entity @s[tag=mj_km_r{j}] run {call(f'chiffre_r{j}')}" for j in (1, 2, 3)],
        near("block.lever.click", 0.6, 1.6),
    )
    F(
        "roue",
        "$data modify entity @e[type=text_display,tag=mj_km_cad$(j),limit=1] text set value "
        f'{{text:"$(v)",color:"{GOLD}"}}',
    )
    for j in (1, 2, 3):
        F(
            f"chiffre_r{j}",
            f"scoreboard players add {n(f'cad{j}')} 1",
            f"execute if score {n(f'cad{j}')} matches 10.. run {put(f'cad{j}', 0)}",
            f"data modify storage {ST} r set value {{j:{j}}}",
            f"execute store result storage {ST} r.v int 1 run scoreboard players get {n(f'cad{j}')}",
            f"{call('roue')} with storage {ST} r",
        )
    F(
        "cadenas",  # every tick, until the cab is open
        call("aide_cadenas"),
        f"execute if score {n('c')} matches 90.. {same(*[(f'cad{j}', f'code{j}') for j in (1, 2, 3)])}"
        f" positioned {g['cab'][0] + 0.5} {g['cab'][1]} {g['cab'][2] + 0.5} run {call('ouvre_cabine')}",
    )
    help_(
        "cadenas",
        [
            hint(
                white(
                    "trois billets, trois gares. Chaque gare a sa voie, affichée au fond d'un wagon. "
                    "Le premier billet donne le premier chiffre."
                )
            )
        ],
        [call(f"billet_{j}") for j in (1, 2, 3)],
        [
            hint(
                white("le cadenas s'ouvre avec "),
                *[
                    {
                        "score": {"name": n(f"code{j}").split()[0], "objective": "mj_n"},
                        "color": GOLD,
                        "bold": True,
                    }
                    for j in (1, 2, 3)
                ],
                white("."),
            )
        ],
    )

    # ------------------------------------------------------------------ the panel of the cab
    orders = [
        tuple(row)
        for hole in range(SOCKETS)
        for a, b, c in ((1, 2, 3), (1, 3, 2), (2, 1, 3), (2, 3, 1), (3, 1, 2), (3, 2, 1))
        for row in ([a, b, c][:hole] + [0] + [a, b, c][hole:],)
    ]
    shows = lambda c: {"text": "●", "color": FUSES[c - 1][1]} if c else {"text": "○", "color": "dark_gray"}
    says_ = lambda j, c: [
        white(f"{j + 1}  "),
        {"text": FUSES[c - 1][0], "color": FUSES[c - 1][1]} if c else grey("vide"),
    ]
    last = round(g["cars"][-1][1] - 0.03, 2)
    row = lambda j: round(TZ - 0.55 - 0.6 * j, 2)
    F(
        "prepare_tableau",
        "execute store result score #alea mj_n run random value 1..{}".format(len(orders)),
        *[
            f"execute if score #alea mj_n matches {m} run {put(f'sch{j}', c)}"
            for m, order in enumerate(orders, 1)
            for j, c in enumerate(order)
        ],
        text(last, FL + 2.85, TZ + 2.4, 90, {"text": "TABLEAU DE LA CABINE", "color": GOLD}, 0.75),
        *[
            f"execute if score {n(f'sch{j}')} matches {c} run "
            + text(last, round(FL + 2.6 - 0.24 * j, 2), TZ + 2.4, 90, says_(j, c), 0.8)
            for j in range(SOCKETS)
            for c in range(4)
        ],
        *[
            line
            for j in range(SOCKETS)
            for line in (
                text(desk_side, FL + 2.05, row(j), 90, shows(0), 2, [f"mj_km_b{j}"]),
                text(desk_side, FL + 2.62, row(j), 90, white(str(j + 1)), 0.7),
                touch(cx + 13.75, FL + 1.95, row(j), 0.55, 0.9, "mj_km_borne", f"mj_km_t{j}"),
            )
        ],
    )
    F(
        "borne",  # as a socket
        *click,
        f"execute if score {n('fus')} matches ..{len(FUSES) - 1} run return run {call('borne_vide')}",
        done,
        *[f"execute if entity @s[tag=mj_km_t{j}] run {call(f'borne_{j}')}" for j in range(SOCKETS)],
        near(ours("friture"), 0.7, 1.4),
    )
    F("borne_vide", *title(moi, "", "il manque des fusibles", PALE, 20), done)
    for j in range(SOCKETS):
        F(
            f"borne_{j}",  # the next fuse that is not in another socket, or none
            f"scoreboard players add {n(f'bor{j}')} 1",
            f"execute if score {n(f'bor{j}')} matches {len(FUSES) + 1}.. run {put(f'bor{j}', 0)}",
            *[
                f"execute if score {n(f'bor{j}')} matches 1.. {same((f'bor{j}', f'bor{o}'))} run return run {call(f'borne_{j}')}"
                for o in range(SOCKETS)
                if o != j
            ],
            *[
                f"execute if score {n(f'bor{j}')} matches {c} run {writes(f'mj_km_b{j}', shows(c))}"
                for c in range(len(FUSES) + 1)
            ],
        )
    F(
        "courant",  # as the desk: are the fuses where the diagram says?
        done,
        f"execute {same(*[(f'bor{j}', f'sch{j}') for j in range(SOCKETS)])} run return run {call('courant_revient')}",
        *title(alive, "", "court-circuit", RED, 25),
        near("block.fire.extinguish", 1, 0.6),
        near("entity.lightning_bolt.impact", 0.7, 1.4),
        f"effect give {alive} darkness 3 0 true",
        # the noise brings him
        f"execute if score {n('k')} matches 0 if score {n('kt')} matches 102.. run {put('kt', 101)}",
    )
    F(
        "courant_revient",
        "kill @s",
        "kill @e[type=interaction,tag=mj_km_borne]",
        put("aide", 0),
        call("acte_4"),
    )
    help_(
        "tableau",
        [hint(white("le schéma du tableau est affiché tout au fond du dernier wagon."))],
        [hint(white("quatre bornes, trois fusibles : une couleur par borne, et une borne reste vide."))],
        [
            f"execute if score {n(f'sch{j}')} matches {c} run "
            + notice(here, "foret", *says_(j, c), label=[{"text": "Le schéma du tableau"}])
            for j in range(SOCKETS)
            for c in range(4)
        ],
    )

    # ------------------------------------------------------------------ the four guardians
    turned = "@e[tag=mj_km_s{}]".format
    F(
        "pose_gardiens",
        *[
            f"execute if score {n(f'gar{j}')} matches {v} as {turned(j)} at @s run rotate @s {yaw} 0"
            for j in range(4)
            for v, (yaw, _) in enumerate(TURNS)
        ],
    )
    F(
        "gardien",  # as what surrounds one of them: a quarter of a turn
        *click,
        done,
        f"execute unless score {n('e')} matches 7 run return 0",
        *[
            f"execute if entity @s[tag=mj_km_j{j}] run scoreboard players add {n(f'gar{j}')} 1"
            for j in range(4)
        ],
        *[f"execute if score {n(f'gar{j}')} matches 4.. run {put(f'gar{j}', 0)}" for j in range(4)],
        call("pose_gardiens"),
        near("block.grindstone.use", 0.8, 0.6),
        f"execute {same(*[(f'gar{j}', f'ver{j}') for j in range(4)])} run {call('gardiens_ok')}",
    )
    verse = lambda j, v: f"« Le {RANKS[j]} {TURNS[v][1]}. »"
    for j in range(4):
        F(
            f"vers_{j}",  # as the only one who hears it
            *[
                f"execute if score {n(f'ver{j}')} matches {v} run "
                + notice(
                    "@s",
                    "secret",
                    grey("À ton oreille, une voix d'enfant : "),
                    {"text": verse(j, v), "color": PALE, "italic": True},
                )
                for v in range(4)
            ],
            f"playsound {ours(f'murmure{1 + j % 3}')} master @s ~ ~ ~ 1 1.1",
        )
    F(
        "vers",  # one more turn: one more verse, to somebody; from the fifth on, to everybody
        f"scoreboard players operation #q mj_n = {n('boucle')}",
        "scoreboard players remove #q mj_n 1",
        "scoreboard players operation #q mj_n %= #4 mj_n",
        *[
            f"execute if score {n('boucle')} matches {j + 1} run return run "
            + at(also(alive, "sort=random", "limit=1"), f"vers_{j}")
            for j in range(4)
        ],
        *[f"execute if score #q mj_n matches {j} run {at(alive, f'vers_{j}')}" for j in range(4)],
    )
    help_(
        "gardiens",
        [
            hint(
                white(
                    "quatre gardiens, quatre vers. Chacun n'est soufflé qu'à l'un de vous. "
                    "Un clic droit fait pivoter un gardien."
                )
            )
        ],
        [at(alive, f"vers_{j}") for j in range(4)],
        [
            f"execute if score {n('gok')} matches 0 run {line}"
            for line in (
                *[copy(f"gar{j}", f"ver{j}") for j in range(4)],
                call("pose_gardiens"),
                hint(white("ils ont tourné tout seuls.")),
                call("gardiens_ok"),
            )
        ],
    )

    # ------------------------------------------------------------------ the four bells
    hang = [(cx - 24.5, Y + 2.3, round(-25.9 + 1.5 * j, 1)) for j in range(4)]
    F(
        "cloches_pose",
        "kill @e[tag=mj_km_carillon]",
        put("cl", 1),
        *[put(name, 0) for name in ("rep", "tour", "err", "aide")],
        put("mel", -40),
        *[draw(f"not{j}", 0, 3) for j in range(max(TUNES))],
        *[
            line
            for j, (x, y, z) in enumerate(hang)
            for line in (
                f"summon item_display {x} {y} {z} " + k.figure(["mj_km_carillon"], "cloche", 1, 90),
                touch(x, y - 0.3, z, 1.15, 1.5, "mj_km_cloche", "mj_km_carillon", f"mj_km_n{j}"),
            )
        ],
    )
    for j, ((x, y, z), tone) in enumerate(zip(hang, TONES)):
        F(
            f"tinte_{j}",
            f"execute positioned {x} {y} {z} run " + near("block.note_block.bell", 2, tone),
            f"execute positioned {x} {y} {z} run " + near("block.bell.resonate", 0.8, round(tone + 0.2, 2)),
            f"particle soul_fire_flame {x} {y + 0.4:.1f} {z} 0.35 0.35 0.35 0.02 40 force",
        )
    F(
        "cloches",  # every tick of the scene of the blue fires
        f"execute if score {n('cl')} matches 1 if entity {also(alive, k.zone(-34, -34, -20, -14))} run {call('cloches_debut')}",
        f"execute unless score {n('cl')} matches 2 run return 0",
        call("aide_cloches"),
        f"scoreboard players add {n('mel')} 1",
        f"execute if score {n('mel')} matches 0 run {put('rep', 0)}",
        *[
            f"execute if score {n('mel')} matches {STEP * p}"
            + (f" if score {n('tour')} matches {p - TUNES[0] + 1}.." if p >= TUNES[0] else "")
            + f" if score {n(f'not{p}')} matches {j} run {call(f'tinte_{j}')}"
            for p in range(max(TUNES))
            for j in range(4)
        ],
        f"execute if score {n('mel')} matches {STEP * max(TUNES) + 120}.. run {put('mel', -1)}",
    )
    F(
        "cloches_debut",
        put("cl", 2),
        put("aide", 0),
        put("mel", -30),
        notice(
            here,
            "but",
            white("Une haie barre le chemin. Quatre cloches sonnent toutes seules, puis se taisent. "),
            {"text": "Elles attendent une réponse.", "color": GOLD},
        ),
    )
    F(
        "cloche",  # as a bell that somebody strikes
        *click,
        done,
        f"execute unless score {n('cl')} matches 2 run return 0",
        *[f"execute if entity @s[tag=mj_km_n{j}] run {call(f'tinte_{j}')}" for j in range(4)],
        put("mel", -90),
        f"scoreboard players operation #q mj_n = {n('rep')}",
        *[
            f"execute if score #q mj_n matches {p} if entity @s[tag=mj_km_n{j}] unless score {n(f'not{p}')} matches {j}"
            f" run return run {call('cloches_faux')}"
            for p in range(max(TUNES))
            for j in range(4)
        ],
        f"scoreboard players add {n('rep')} 1",
        *[
            f"execute if score {n('tour')} matches {t} if score {n('rep')} matches {size}.. run return run {call('cloches_tour')}"
            for t, size in enumerate(TUNES)
        ],
    )
    F(
        "cloches_faux",
        put("rep", 0),
        put("mel", -50),
        f"scoreboard players add {n('err')} 1",
        near("block.bell.use", 1.5, 0.5),
        sound(alive, ours("rire3"), 0.7),
        f"execute if score {n('err')} matches 3 run {at(also(free, 'sort=random', 'limit=1'), 'eclair_ombre')}",
        f"execute if score {n('err')} matches 6 run {at(also(free, 'sort=random', 'limit=1'), 'bondit')}",
    )
    F(
        "cloches_tour",
        put("rep", 0),
        put("mel", -50),
        put("aide", 0),
        f"scoreboard players add {n('tour')} 1",
        sound(alive, "block.amethyst_block.chime", 1, 0.7),
        f"execute if score {n('tour')} matches {len(TUNES)}.. run {call('cloches_ok')}",
    )
    F(
        "cloches_ok",
        put("cl", 3),
        "kill @e[type=interaction,tag=mj_km_cloche]",
        k.opened(g["hedges"]["behind"]),
        sound(alive, "block.azalea_leaves.break", 1, 0.5),
        sound(alive, "block.bell.use", 0.8, 0.6),
        tell(here, white("Les branches s'écartent. "), grey("Au bout du chemin, quelqu'un pleure.")),
    )
    help_(
        "cloches",
        [hint(white("écoutez l'air jusqu'au bout. Une flamme bleue montre la cloche qui sonne."))],
        [
            hint(white("frappez les cloches dans le même ordre, une à une, sans vous presser.")),
            put("mel", -20),
        ],
        [call("cloches_ok")],
    )

    # ------------------------------------------------------------------ the stones of the glade
    ax, ay, az = g["altar"]
    turns = [22.5 + 45 * j for j in range(8)]
    F(
        "steles_pose",
        *[
            f"summon marker {ax + 0.5 + AROUND * math.sin(math.radians(a)):.2f} {ay} "
            f"{az + 0.5 + AROUND * math.cos(math.radians(a)):.2f} "
            f"{{Tags:[{tag('mj_km_dalle')}],Rotation:[{-a:g}f,0f]}}"
            for a in turns
        ],
        *[
            f"execute as @e[type=marker,tag=mj_km_dalle,sort=random,limit=1] at @s run {call(f'stele_{m}')}"
            for m in range(1, len(MISSING) + 1)
        ],
    )
    for m, (name, year, words, _, _) in enumerate(MISSING, 1):
        content = [
            {"text": (name + "\n") if name else "\n", "color": GOLD},
            grey((year + "\n") if year else "\n"),
            {"text": words, "color": "white", "italic": True},
        ]
        F(
            f"stele_{m}",
            "summon item_display ~ ~ ~ " + k.figure(["mj_km_neuve"], "stele", 1.35),
            *[
                f"execute positioned ^ ^.55 ^{side} run "
                + text("~", "~", "~", 0, content, 0.5, [who], 8, 0.25, "line_width:76,background:0,")
                for side, who in ((0.21, "mj_km_devers"), (-0.21, "mj_km_revers"))
            ],
            "execute as @e[tag=mj_km_neuve] run rotate @s ~ 0",
            "execute as @e[tag=mj_km_devers] run rotate @s ~ 0",
            "execute as @e[tag=mj_km_revers] run rotate @s ~180 0",
            *[f"tag @e[tag=mj_km_{who}] remove mj_km_{who}" for who in ("neuve", "devers", "revers")],
            touch("~", "~", "~", 1.5, 2, "mj_km_stele", "mj_km_nee"),
            f"scoreboard players set @e[type=interaction,tag=mj_km_nee] mj_km_id {m}",
            "tag @e[type=interaction,tag=mj_km_nee] remove mj_km_nee",
            "kill @s",
        )
    stones = "@e[type=interaction,tag=mj_km_stele{}]".format
    F(
        "choisit",  # whose doll is the next one? The nameless one is always among them
        "scoreboard players set #poupee mj_n 0",
        f"execute unless entity {stones(',tag=mj_km_attendue')} as {stones(f',scores={{mj_km_id={NAMELESS}}}')} run return run {call('attend_une')}",
        f"execute as {stones(',tag=!mj_km_attendue,sort=random,limit=1')} run {call('attend_une')}",
    )
    F("attend_une", "tag @s add mj_km_attendue", "scoreboard players operation #poupee mj_n = @s mj_km_id")
    F(
        "stele",  # as the stone that somebody touches
        *click,
        f"execute unless entity {moi[:-1]},tag=mj_km_porteur] run return run {call('stele_seule')}",
        f"execute if score {moi} mj_km_poupee = @s mj_km_id run return run {call('stele_rend')}",
        *title(moi, "", "ce n'est pas la sienne", RED, 30),
        done,
        near(ours("pleurs1"), 1.5, 0.8),
        f"execute if score {n('h')} matches 0 if score {n('ht')} matches 46.. run {put('ht', 45)}",  # she heard
    )
    F("stele_seule", *title(moi, "", "elle attend quelque chose", PALE, 20), done)
    F(
        "stele_rend",
        "execute positioned ~ ~2 ~ run " + k.display(["mj_km_rendue"], "kokeshi", 0.7, 8),
        put("aide", 0),
        put("feu", 0),
        *[
            f"execute if score @s mj_km_id matches {m} run "
            + tell(here, {"text": told, "color": RED if m == NAMELESS else "white", "italic": True})
            for m, (*_, told) in enumerate(MISSING, 1)
        ],
        "particle soul_fire_flame ~ ~2 ~ 0.3 0.3 0.3 0.02 30",
        f"execute as {moi} at @s run {call('rend')}",
        done,
        "kill @s",
    )
    F(
        "decrit",  # what the bearer of a doll sees of it
        *[
            f"execute if score @s mj_km_poupee matches {m} run "
            + tell(
                "@s", grey("Tu regardes la poupée : "), {"text": seen + ".", "color": GOLD, "italic": True}
            )
            for m, (_, _, _, seen, _) in enumerate(MISSING, 1)
        ],
    )
    F(
        "compte_poupees",  # once a second: a doll that left with somebody is found again near the altar
        f"execute unless score {n('e')} matches 9 run return 0",
        f"execute as {stones(',tag=mj_km_attendue')} run {call('cherche')}",
    )
    F(
        "cherche",  # as the stone that waits for it
        "scoreboard players operation #poupee mj_n = @s mj_km_id",
        "scoreboard players set #vue mj_n 0",
        "execute as @e[type=item_display,tag=mj_km_perdue] if score @s mj_km_id = #poupee mj_n run scoreboard players set #vue mj_n 1",
        f"execute as {also(alive, 'tag=mj_km_porteur')} if score @s mj_km_poupee = #poupee mj_n run scoreboard players set #vue mj_n 1",
        "execute if score #vue mj_n matches 1 run return run scoreboard players set @s mj_km_attend 0",
        "scoreboard players add @s mj_km_attend 1",
        "execute unless score @s mj_km_attend matches 3.. run return 0",
        "scoreboard players set @s mj_km_attend 0",
        f"execute positioned {ax + 3.5} {ay} {az + 4.5} run {call('pose_poupee')}",
    )
    F(
        "montre_stele",
        f"scoreboard players operation #poupee mj_n = {also(alive, 'tag=mj_km_porteur', 'sort=random', 'limit=1')} mj_km_poupee",
        f"execute as {stones('')} if score @s mj_km_id = #poupee mj_n at @s run particle soul_fire_flame ~ ~1.9 ~ 0.3 0.2 0.3 0.01 60 force",
    )
    help_(
        "steles",
        [
            hint(
                white(
                    "chaque poupée porte la trace de quelqu'un. Lisez les pierres autour de l'autel, "
                    "et donnez à chacun la sienne."
                )
            )
        ],
        [
            hint(white("une flamme bleue brûle sur la pierre qui attend.")),
            put("feu", 1),
        ],
        [put("feu", 1)],
    )

    # ------------------------------------------------------------------ the two hearts of the burrow
    hearts = "@e[type=item_display,tag=mj_km_coeur{}]".format
    F(
        "coeurs",  # every spool is cut
        put("coe", 1),
        put("serre", 0),
        put("aide", 0),
        "execute store result score #alea mj_n run random value 1..4",
        *[
            f"execute if score #alea mj_n matches {m} positioned {x} {y + 0.7:.1f} {z} run summon item_display ~ ~ ~ "
            + k.figure(["mj_km_coeur"], "coeur", 1.1, 0, "brightness:{sky:0,block:11},")
            for m, two in enumerate(pairs(g), 1)
            for x, y, z in (g["noeuds"][r] for r in two)
        ],
        f"scoreboard players set {hearts('')} mj_km_attend 0",
        notice(
            here,
            "but",
            white("Le fil se tend, mais les racines tiennent bon. Deux cœurs battent dans le terrier. "),
            {"text": "Accroupissez-vous contre les deux, en même temps.", "color": GOLD},
        ),
        sound(here, "entity.warden.heartbeat", 1, 0.5),
    )
    F(
        "coeurs_tic",
        call("aide_coeurs"),
        f"execute store result score #seul mj_n if entity {alive}",
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #24 mj_n",
        at(hearts(""), "coeur"),
        f"execute store result score #tenus mj_n if entity {hearts(',scores={mj_km_attend=1..}')}",
        f"execute unless score #tenus mj_n matches 2.. run {put('serre', 0)}",
        f"execute if score #tenus mj_n matches 2.. run scoreboard players add {n('serre')} 1",
        f"execute if score {n('serre')} matches 1 run " + sound(alive, ours("montee"), 0.7),
        f"execute if score {n('serre')} matches {SQUEEZE}.. run {call('rouvre')}",
    )
    F(
        "coeur",  # as each of them
        "execute if score #q mj_n matches 0 run " + near("entity.warden.heartbeat", 1.8, 0.55),
        "execute if score @s mj_km_attend matches 1.. run scoreboard players remove @s mj_km_attend 1",
        "tag @a remove mj_km_moi",
        f"execute as {also(free, 'distance=..2.4', 'sort=nearest', 'limit=1')} if predicate {NS}:km_accroupi run tag @s add mj_km_moi",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        # somebody alone has the time to reach the other one; several have to be there
        "scoreboard players set @s mj_km_attend 5",
        f"execute if score #seul mj_n matches ..1 run scoreboard players set @s mj_km_attend {HELD}",
        "particle damage_indicator ~ ~.4 ~ 0.2 0.2 0.2 0.01 1",
        "execute if score #q mj_n matches 12 run " + near("block.creaking_heart.hurt", 1, 0.7),
        done,
    )
    help_(
        "coeurs",
        [hint(white("on les entend battre de loin. Restez accroupis tout contre, un joueur à chacun."))],
        [
            hint(
                white(
                    "celui qui est seul a une demi-minute pour aller d'un cœur à l'autre, sans se faire entendre."
                )
            )
        ],
        [call("rouvre")],
    )

    # ------------------------------------------------------------------ nobody runs for long
    F(
        "souffle",  # every four ticks, as each player; never while somebody hunts them
        "scoreboard players set #libre mj_n 0",
        *[
            f"execute if score {n('e')} matches {k} run scoreboard players set #libre mj_n 1"
            for k in (12, 19, 20)
        ],
        f"execute if score {n('h')} matches 4 if entity @s[tag=mj_km_proie] run scoreboard players set #libre mj_n 1",
        f"execute if score {n('r')} matches 3 if entity @s[tag=mj_km_piste] run scoreboard players set #libre mj_n 1",
        f"execute if score #libre mj_n matches 1 run return run {call('reprend')}",
        f"execute if predicate {NS}:km_court if predicate {NS}:km_bouge run return run {call('court')}",
        "execute if score @s mj_km_souffle matches ..-1 run scoreboard players set @s mj_km_souffle 0",
        f"execute if score @s mj_km_souffle matches ..{BREATH - 1} run scoreboard players add @s mj_km_souffle 2",
        f"execute if score @s mj_km_souffle matches {BACK}.. run attribute @s movement_speed modifier remove {NS}:km_souffle",
        call("jauge"),
    )
    F(
        "reprend",
        f"scoreboard players set @s mj_km_souffle {BREATH}",
        f"attribute @s movement_speed modifier remove {NS}:km_souffle",
        call("jauge"),
    )
    F(
        "court",
        "scoreboard players remove @s mj_km_souffle 4",
        call("jauge"),
        "execute if score @s mj_km_souffle matches 1.. run return 0",
        f"execute store success score #neuf mj_n run attribute @s movement_speed modifier add {NS}:km_souffle -0.3 add_multiplied_total",
        "execute if score #neuf mj_n matches 0 if score @s mj_km_souffle matches -39.. run return 0",
        "scoreboard players set @s mj_km_souffle 0",
        "playsound entity.player.breath player @a ~ ~ ~ 0.7 0.8",
    )
    F(
        "jauge",  # shown where the experience is
        "scoreboard players operation #n mj_n = @s mj_km_souffle",
        "scoreboard players operation #n mj_n /= #20 mj_n",
        *[f"execute if score #n mj_n matches {v} run xp set @s {v} points" for v in range(BREATH // 20 + 1)],
    )
    return SimpleNamespace(
        load=["scoreboard players set #4 mj_n 4", "scoreboard players set #24 mj_n 24"],
        help_=help_,
        seen={m: seen for m, (_, _, _, seen, _) in enumerate(MISSING, 1)},
    )
