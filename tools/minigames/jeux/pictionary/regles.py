"""Pictionary: the rules, as functions of the data pack (the canvas is toile.py, the theatre peintres.py).

Each player draws in turn, one of three words; the others type what they see with /d. The first ones to find get
the most points, and the one who draws gets some for each of them. Alone, the canvas is free.

Tags: mj_pi_joue who plays, mj_pi_dessine who draws, mj_pi_trouve who found, mj_pi_classe who has a place.
"""

from jeux.pictionary import mots
from moteur.commun import GR
from outils.regles import toile
from rendu.hud import pill, raw, row, seg

CHOOSE, DRAW, SHOW = 1, 2, 3
LAST = {CHOOSE: 12, DRAW: 90, SHOW: 6}  # seconds of each state
HINTS = (60, 30)  # seconds left when a letter or two show up
GAIN = (10, 8, 6, 5, 4, 3)  # of the first one to find, of the second...; the last value for all others
LESS = 2  # for each hint already given
REWARD = {1: 2, 2: 3, 3: 4}  # of who draws, for each one who finds, by difficulty
TURNS = ((2, 3), (4, 2), (99, 1))  # up to that many players: turns of each one
WORDS = (("Facile", "#9be37a"), ("Moyen", "#ffd65c"), ("Difficile", "#ff7a7a"))
SLOTS = (2, 4, 6)
CANVAS = 1  # its number for toile.py
canvases = lambda g: {CANVAS: g["canvas"][0]}
TYPING = ("mj_pi_joue", "pictionary/devine")  # who may type an answer, and what reads it
ROSE, GREY, YELLOW, GREEN = "#ff9ecf", "gray", "#ffd65c", "#9be37a"


def when(i):
    """What makes the bar change: the free canvas, then the states."""
    return f"if score #{i}_seul mj_n matches 1", {k: f"if score #{i}_e mj_n matches {k}" for k in LAST}


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i, col = g["id"], g["pill"][1]
    alone, states = when(i)
    turns = pill("palette", seg("Dessin ", GR), raw("$(a)", col), seg("/", GR), raw("$(b)", GR))
    return [
        ("", row(turns, kit.live)),
        (
            f"execute {states[CHOOSE]} run ",
            row(turns, pill("sablier", seg("Choix du mot", GR))),
        ),
        (f"execute {states[SHOW]} run ", row(turns)),
        (f"execute {alone} run ", row(pill("palette", seg("Toile libre", col)))),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM, T = f"{NS}:pictionary", f"{NS}:arenes", f"{NS}:toile"
    here = f"@a[tag=mj_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    P = "@a[tag=mj_pi_joue]"
    HAND = "@a[tag=mj_pi_dessine]"
    SEEK = "@a[tag=mj_pi_joue,tag=!mj_pi_dessine]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    alone, game = f"if score {n('seul')} matches 1", f"if score {n('seul')} matches 0"
    state = lambda a, b=None: f"if score {n('e')} matches {a}" + (f"..{b}" if b else "")
    say = lambda text, col=GREY: {"text": text, "color": col, "bold": False}
    me = {"selector": "@s", "color": "white", "bold": True}
    artist = {"selector": HAND, "color": "white", "bold": True}
    held = lambda path, col=YELLOW: {
        "storage": ST,
        "nbt": path,
        "interpret": True,
        "color": col,
        "bold": True,
    }
    count = lambda name, obj="mj_n", col="white": {
        "score": {"name": name, "objective": obj},
        "color": col,
        "bold": True,
    }
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )
    link = {
        "text": "/d ta réponse",
        "color": YELLOW,
        "bold": True,
        "click_event": {"action": "suggest_command", "command": "/d "},
        "hover_event": {"action": "show_text", "value": "Clique pour écrire ta réponse"},
    }

    def title(sel, big, small, col=ROSE, stay=50):
        big = big if isinstance(big, (dict, list)) else {"text": SC(big), "color": col, "bold": True}
        small = small if isinstance(small, (dict, list)) else {"text": small, "color": "white"}
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT(small),
            f"title {sel} title " + SNBT(big),
        ]

    BOARD = "@e[type=text_display,tag=mj_pi_mot]"

    # ------------------------------------------------------------------ start
    keep = ("t", "seul", "e", "c", "id", "tour", "tours", "manches", "trouve", "niveau", "cherche")
    F(
        "pret",
        *[f"scoreboard players set {n(k)} 0" for k in keep],
        f"schedule clear {NS}:{i}/sortie",
        f"execute in {DIM} run kill {BOARD}",
        f"execute in {DIM} run function {NS}:toile/vide_{CANVAS}",
    )
    marks = ("joue", "dessine", "trouve", "classe", "regarde", "dernier")
    F("depart", call("pret"), *[f"tag @a remove mj_pi_{k}" for k in marks])
    F(
        "tirage",
        toile.stage_sign(DIM, ["mj_pi_mot"], g["canvas"][0], 12, 900),
        f"execute as @a[tag=mj_vivant_{i},sort=random] run {call('entre')}",
        f"execute store result score #n mj_n if entity {P}",
        f"execute if score #n mj_n matches ..1 run return run {call('libre')}",
        *[
            f"execute if score #n mj_n matches {low}..{most} run scoreboard players set {n('manches')} {turns}"
            for low, (most, turns) in zip((0, *(m + 1 for m, _ in TURNS)), TURNS)
        ],
        tell(
            here,
            say("Pour répondre, tape "),
            link,
            say(" dans le chat. Accents et majuscules ne comptent pas."),
        ),
        call("suivant"),
    )
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        f"scoreboard players operation @s mj_pi_id = {n('id')}",
        "scoreboard players set @s mj_pi_pts 0",
        "scoreboard players set @s mj_pi_fait 0",
        call("installe"),
    )
    F(
        "installe",
        "tag @s add mj_pi_joue",
        "team join mj_course @s",  # nobody pushes anybody
        "effect give @s night_vision infinite 0 true",  # the canvas is as bright everywhere
        "effect give @s resistance infinite 4 true",
        call("place"),
    )
    F(
        "place",
        "scoreboard players operation #q mj_n = @s mj_pi_id",
        "scoreboard players remove #q mj_n 1",
        f"scoreboard players operation #q mj_n %= #{len(g['seats'])} mj_n",
        *[
            f"execute if score #q mj_n matches {k} in {DIM} run tp @s {a} {b} {c} 180 -5"
            for k, (a, b, c) in enumerate(g["seats"])
        ],
    )
    px, py, pz, yaw = g["painters"][0]
    F(
        "estrade",  # who draws, in front of the canvas
        f"execute in {DIM} run tp @s {px} {py} {pz} {yaw} 0",
        f"scoreboard players set #toile mj_n {CANVAS}",
    )
    F(
        "libre",  # nobody to play with yet
        f"scoreboard players set {n('seul')} 1",
        f"execute as {P} run {call('estrade')}",
        f"execute as {P} run function {NS}:toile/prend",
        *title(P, "toile libre", "dessine ce que tu veux", stay=60),
        tell(P, say("La partie commence dès qu'un ami arrive.", "white")),
    )
    F(
        "arrive",  # somebody enters while the game is on
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"tag @s add mj_vivant_{i}",
        f"execute {alone} run return run {call('rejoint')}",
        "scoreboard players set #min mj_n 99",
        f"scoreboard players operation #min mj_n < {P} mj_pi_fait",
        call("entre"),
        "scoreboard players operation @s mj_pi_fait = #min mj_n",  # as many turns as the others still have
        call("compte"),
        *title("@s", "tu arrives", "devine le dessin avec /d", YELLOW),
        tell(here, me, say(" entre dans la partie.")),
    )
    F(
        "regarde",  # who comes to watch, called by the arena: walls hide the canvas from the entrance
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        *title("@s", "tu regardes", "vole où tu veux, et ne souffle rien aux joueurs"),
        f"function {NS}:spectre/aide",
    )
    F(
        "rejoint",
        tell(here, me, say(" arrive : la partie commence !")),
        f"execute as {P} run function {NS}:toile/pose",
        call("depart"),
    )

    # ------------------------------------------------------------------ whose turn
    enter = lambda k: [
        f"scoreboard players set {n('e')} {k}",
        f"scoreboard players set {n('c')} {20 * LAST[k]}",
    ]
    F(
        "compte",  # turns in all: those done, and those to come
        f"scoreboard players operation {n('tours')} = {n('tour')}",
        f"scoreboard players remove {n('tours')} 1",
        f"execute as {P} run {call('compte_un')}",
    )
    F(
        "compte_un",
        f"scoreboard players operation {n('tours')} += {n('manches')}",
        f"scoreboard players operation {n('tours')} -= @s mj_pi_fait",
    )
    F(
        "suivant",
        "tag @a remove mj_pi_dernier",
        f"tag {HAND} add mj_pi_dernier",
        "tag @a remove mj_pi_dessine",
        "tag @a remove mj_pi_trouve",
        f"scoreboard players set {n('trouve')} 0",
        "scoreboard players set #min mj_n 99",
        f"scoreboard players operation #min mj_n < {P} mj_pi_fait",
        f"execute if score #min mj_n >= {n('manches')} run return run {call('podium')}",
        f"scoreboard players add {n('tour')} 1",
        call("compte"),
        # one of those who drew the least, but not twice the same one in a row
        f"execute as {P} if score @s mj_pi_fait = #min mj_n run tag @s add mj_pi_peut",
        "tag @a[tag=mj_pi_peut,tag=!mj_pi_dernier,sort=random,limit=1] add mj_pi_dessine",
        f"execute unless entity {HAND} run tag @a[tag=mj_pi_peut,limit=1] add mj_pi_dessine",
        "tag @a remove mj_pi_peut",
        f"scoreboard players add {HAND} mj_pi_fait 1",
        *enter(CHOOSE),
        f"execute in {DIM} run function {NS}:toile/vide_{CANVAS}",
        f'execute in {DIM} as {BOARD} run data modify entity @s text set value ""',
        *[call(f"pioche_{k}") for k in (1, 2, 3)],
        f"execute as {HAND} run {call('estrade')}",
        f"execute as {HAND} run {call('propose')} with storage {ST} choix",
        f"scoreboard players set {HAND} mj_to_use 0",
        *title(HAND, "à toi de dessiner !", "choisis un mot dans ta barre, puis clic droit", YELLOW, 60),
        *title(SEEK, [artist], "choisit un mot...", stay=50),
        sound(here, "block.note_block.chime", 1, 1.2),
    )
    for k in (1, 2, 3):
        F(
            f"pioche_{k}",  # no word comes back before all the others
            f"execute unless data storage {ST} reste{k}[0] run data modify storage {ST} reste{k} set from storage {ST} mots{k}",
            f"execute store result score #a mj_n if data storage {ST} reste{k}[]",
            f"execute store result storage {ST} a.max int 1 run scoreboard players remove #a mj_n 1",
            f"{call('hasard')} with storage {ST} a",
            f"{call(f'prend_{k}')} with storage {ST} a",
        )
        F(
            f"prend_{k}",
            f"$data modify storage {ST} choix.m{k} set from storage {ST} reste{k}[$(i)]",
            f"data modify storage {ST} choix.n{k} set from storage {ST} choix.m{k}.n",
            f"$data remove storage {ST} reste{k}[$(i)]",
        )
    F("hasard", f"$execute store result storage {ST} a.i int 1 run random value 0..$(max)")
    F(
        "propose",
        *[
            f'$item replace entity @s hotbar.{slot} with stick[item_model="{NS}:mot",max_stack_size=1,custom_model_data={{colors:[{int(col[1:], 16)}]}},'
            f'custom_name={{text:"$(n{k})",color:"{col}",bold:true,italic:false}},'
            f'lore=[{{text:"{word} : +{REWARD[k]} points par joueur qui trouve",color:"gray",italic:false}}],'
            f"custom_data={{pi:{k}}},"
            'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
            for k, (slot, (word, col)) in enumerate(zip(SLOTS, WORDS), 1)
        ],
        tell(
            "@s",
            say("Tes mots : "),
            *[
                part
                for k, (_, col) in enumerate(WORDS, 1)
                for part in ([say("  •  ")] if k > 1 else [])
                + [{"text": f"$(n{k})", "color": col, "bold": True}]
            ],
        ).replace("tellraw", "$tellraw", 1),
    )
    F(
        "choix",  # a right click, while there is a word to choose
        "scoreboard players set @s mj_to_use 0",
        *[
            f"execute if items entity @s weapon.mainhand *[custom_data~{{pi:{k}}}] run return run {call(f'pris_{k}')}"
            for k in (1, 2, 3)
        ],
    )
    for k in (1, 2, 3):
        F(
            f"pris_{k}",
            f"data modify storage {ST} mot set from storage {ST} choix.m{k}",
            f"scoreboard players set {n('niveau')} {k}",
            call("commence"),
        )
    F(
        "commence",
        # every way to write it, with its articles: a key for each, so that an answer is only looked for
        f"data modify storage {ST} ok set value {{}}",
        f"data modify storage {ST} a.l set from storage {ST} mot.a",
        call("accepte"),
        f"data modify storage {ST} mot.vu set from storage {ST} mot.m[0]",
        *enter(DRAW),
        *[f"item replace entity {HAND} hotbar.{slot} with air" for slot in SLOTS],
        *title(
            HAND,
            held("mot.n"),
            "garde le clic droit pour dessiner, vise les pots pour changer de couleur",
            stay=60,
        ),
        *title(SEEK, "devine !", [say("tape ", "white"), say("/d ta réponse", YELLOW)], GREEN),
        call("montre"),
        sound(here, "block.note_block.pling", 1, 1.6),
    )
    F("outils", f"scoreboard players set #toile mj_n {CANVAS}", f"function {NS}:toile/prend")
    F(
        "accepte",
        f"data modify storage {ST} a.k set from storage {ST} a.l[0]",
        f"function {NS}:{i}/accepte_un with storage {ST} a",
        f"data remove storage {ST} a.l[0]",
        f"execute if data storage {ST} a.l[0] run {call('accepte')}",
    )
    F(
        "accepte_un",
        *[
            f"$data modify storage {ST} ok.{before}$(k){after} set value 1b"
            for before, after in [
                ("", ""),
                ("", "s"),
                ("", "x"),
                ("les", "s"),
                ("des", "s"),
                ("les", "x"),
                ("des", "x"),
            ]
            + [(a, "") for a in ("un", "une", "le", "la", "l", "les", "des", "du", "de", "dela", "d")]
        ],
    )
    F(
        "montre",  # over the stage, and in the bar of who seeks
        f"execute in {DIM} as {BOARD} run data modify entity @s text set from storage {ST} mot.vu",
    )

    # ------------------------------------------------------------------ an answer
    F(
        "devine",  # as who typed it (toile/dit)
        f"execute {alone} run return run " + tell("@s", say("Pas de mot à deviner : tu dessines librement.")),
        f"execute unless {state(DRAW)[3:]} run return run " + tell("@s", say("Attends le prochain dessin.")),
        "execute if entity @s[tag=mj_pi_dessine] run return run "
        + tell("@s", say("Tu dessines : laisse les autres chercher !")),
        "execute if entity @s[tag=mj_pi_trouve] run return run "
        + tell("@s", say("Tu as déjà trouvé.", GREEN)),
        f'execute if data storage {T} {{dit:"{toile.NOTHING}"}} run return run '
        + tell("@s", say("Tape "), link, say(".")),
        f"function {NS}:toile/net",
        f'execute if data storage {T} net{{s:""}} run return 0',
        f"execute store success score #ok mj_n run function {NS}:{i}/juste with storage {T} net",
        f"execute if score #ok mj_n matches 1 run return run {call('trouve')}",
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "✎ ", "color": GREY},
                me,
                say(" : "),
                {"storage": T, "nbt": "dit", "interpret": True, "color": "white"},
            ]
        ),
        f"execute store success score #ok mj_n run function {NS}:{i}/proche with storage {T} net",
        f"data modify storage {T} net.d set string storage {T} net.s 0 4",
        f'execute if score #ok mj_n matches 0 if data storage {ST} mot.d unless data storage {ST} mot{{d:""}}'
        f" store success score #ok mj_n run {call('debut')} with storage {T} net",
        "execute if score #ok mj_n matches 1 run "
        + bar({"text": "Tu chauffes !", "color": "#ffb35c", "bold": True}),
        "execute if score #ok mj_n matches 1 run playsound block.note_block.bit master @s ~ ~ ~ 1 1.5",
    )
    found = lambda name, test: F(name, f"$execute if data storage {ST} {test} run return 1", "return fail")
    found("juste", "ok.$(s)")
    found("proche", "mot.p.$(s)")
    found("debut", 'mot{d:"$(d)"}')
    F(
        "trouve",
        "tag @s add mj_pi_trouve",
        f"scoreboard players add {n('trouve')} 1",
        *[
            f"execute if score {n('trouve')} matches {k}{'..' if k == len(GAIN) else ''} run scoreboard players set #g mj_n {gain}"
            for k, gain in enumerate(GAIN, 1)
        ],
        # each hint makes it easier
        *[
            f"execute if score {n('c')} matches ..{20 * left} run scoreboard players remove #g mj_n {LESS}"
            for left in HINTS
        ],
        "execute if score #g mj_n matches ..0 run scoreboard players set #g mj_n 1",
        "scoreboard players operation @s mj_pi_pts += #g mj_n",
        *[
            f"execute if score {n('niveau')} matches {k} run scoreboard players add {HAND} mj_pi_pts {gain}"
            for k, gain in REWARD.items()
        ],
        tell(here, me, say(" a trouvé ! ", GREEN), say("+", YELLOW), count("#g", col=YELLOW)),
        *title("@s", "trouvé !", [say("c'était ", "white"), held("mot.n")], GREEN, 40),
        "particle happy_villager ~ ~2 ~ 0.5 0.4 0.5 0 14",
        sound(here, "entity.experience_orb.pickup", 0.8, 1.2),
        "playsound entity.player.levelup master @s ~ ~ ~ 0.7 1.4",
        # everybody found: no need to wait
        f"execute unless entity {SEEK[:-1]},tag=!mj_pi_trouve] run scoreboard players set {n('c')} 20",
    )

    # ------------------------------------------------------------------ the end of a turn
    F(
        f"fin_{CHOOSE}",  # no choice made: the pack chooses
        f"execute unless entity {HAND} run return run {call('suivant')}",
        "execute store result score #a mj_n run random value 1..3",
        *[f"execute if score #a mj_n matches {k} run return run {call(f'pris_{k}')}" for k in (1, 2, 3)],
    )
    F(
        f"fin_{DRAW}",
        *enter(SHOW),
        f"execute as {HAND} run function {NS}:toile/pose",
        f"data modify storage {ST} mot.vu set from storage {ST} mot.n",
        call("montre"),
        f"execute store result score {n('cherche')} if entity {SEEK}",
        *title(
            here,
            held("mot.n"),
            [
                count(f"#{i}_trouve"),
                say(" sur ", "white"),
                count(f"#{i}_cherche"),
                say(" ont trouvé", "white"),
            ],
            stay=70,
        ),
        tell(here, say("Le mot était "), held("mot.n"), say(".")),
        sound(here, "block.note_block.bell", 1, 1),
    )
    F(
        f"fin_{SHOW}",
        f"execute as {HAND} run {call('place')}",
        call("suivant"),
    )
    F(
        "podium",
        f"scoreboard players set {n('e')} 0",
        "scoreboard players set #a mj_n 0",
        f"scoreboard players operation #a mj_n > {P} mj_pi_pts",
        f"execute if score #a mj_n matches ..0 run return run {call('sans')}",
        f"execute as {P} run {call('rang')}",
        f"tag {P} add mj_pi_classe",
        f'execute in {DIM} as {BOARD} run data modify entity @s text set value ""',
        *title(
            here,
            [{"selector": "@a[tag=mj_pi_joue,scores={mj_place=1}]", "color": YELLOW, "bold": True}],
            "gagne le Pictionary !",
            stay=100,
        ),
        tell(here, say("Le classement :", YELLOW)),
        *[
            f"execute as @a[tag=mj_pi_joue,scores={{mj_place={k}}}] run tellraw {here} "
            + SNBT(
                [
                    "",
                    say("   "),
                    count("@s", "mj_place", YELLOW),
                    say(". "),
                    me,
                    say("  "),
                    count("@s", "mj_pi_pts"),
                    say(" points"),
                ]
            )
            for k in range(1, 11)
        ],
        call("fin"),
    )
    F(
        "sans",
        f'execute in {DIM} as {BOARD} run data modify entity @s text set value ""',
        *title(here, "fin du pictionary", "personne n'a trouvé de mot, personne ne gagne", stay=90),
        call("fin"),
    )
    F(
        "rang",  # 1 + how many did better
        "scoreboard players operation #p mj_n = @s mj_pi_pts",
        f"execute store result score #a mj_n if entity {P}",
        "scoreboard players set #b mj_n 1",
        f"execute as {P} if score @s mj_pi_pts > #p mj_n run scoreboard players add #b mj_n 1",
        "scoreboard players operation @s mj_place = #b mj_n",
    )
    F(
        "fin",
        f"scoreboard players set {n('e')} 0",
        f"execute as {P} run function {NS}:toile/pose",
        f"function {NS}:phase/{i}_3",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")
    F("deserte", tell(here, say("Il n'y a plus assez de monde pour continuer.", "white")), call("podium"))

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i}] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute as {P} at @s if entity @s[y=-64,dy={g['low'] + 64}] run {call('place')}",
        f"execute if score {n('e')} matches 0 run return 0",
        f"execute {state(CHOOSE)} as @a[tag=mj_pi_dessine,scores={{mj_to_use=1..}}] at @s run {call('choix')}",
        f"scoreboard players remove {n('c')} 1",
        # not at once: the button that chose the word would already paint
        f"execute {state(DRAW)} if score {n('c')} matches {20 * LAST[DRAW] - 10} as {HAND} run {call('outils')}",
        *[
            f"execute {state(DRAW)} if score {n('c')} matches {20 * left} run {call(f'indice_{k}')}"
            for k, left in enumerate(HINTS, 1)
        ],
        *[
            f"execute {state(DRAW)} if score {n('c')} matches {20 * k} run "
            + sound(here, "block.note_block.hat", 1, 1.4)
            for k in (5, 4, 3, 2, 1)
        ],
        f"execute if score {n('c')} matches ..0 run {call('passe')}",
    )
    for k in range(1, len(HINTS) + 1):
        F(
            f"indice_{k}",
            f"data modify storage {ST} mot.vu set from storage {ST} mot.m[{k}]",
            call("montre"),
            sound(SEEK, "block.amethyst_block.chime", 1, 1.3),
        )
    F("passe", *[f"execute {state(k)} run return run {call(f'fin_{k}')}" for k in LAST])

    # ------------------------------------------------------------------ once a second
    F(
        "horloge",  # m and s: the time left, for the bar
        "scoreboard players set #m mj_n 0",
        f"scoreboard players operation #s mj_n = {n('c')}",
        "execute if score #s mj_n matches ..0 run scoreboard players set #s mj_n 0",
        "scoreboard players add #s mj_n 19",
        "scoreboard players operation #s mj_n /= #20 mj_n",
        "scoreboard players operation #m mj_n = #s mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"execute if score {n('e')} matches 0 run return 0",
        *[
            f"execute {state(DRAW)} as {who} unless score @s mj_retour matches 1.. run {bar(*what)}"
            for who, what in (
                (HAND, [say("Ton mot : "), held("mot.n")]),
                ("@a[tag=mj_pi_trouve]", [say("✔ ", GREEN), held("mot.n", GREEN)]),
                (f"{SEEK[:-1]},tag=!mj_pi_trouve]", [held("mot.vu", "white"), say("     /d ta réponse")]),
            )
        ],
        f"execute store result score #a mj_n if entity {P}",
        f"execute {game} if score #a mj_n matches ..1 run {call('deserte')}",
    )
    F(
        "oublie",  # out of the game, whatever the reason
        # nobody left to draw: on to the next one
        f"execute if entity @s[tag=mj_pi_dessine] {state(CHOOSE, DRAW)} run scoreboard players set {n('c')} 1",
        f"function {NS}:toile/pose",
        *[f"tag @s remove mj_pi_{k}" for k in marks],
    )
    F("sort", call("oublie"), "effect clear @s", "scoreboard players reset @s mj_pi_id")
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[f"scoreboard objectives add mj_pi_{k} dummy" for k in ("id", "pts", "fait")]
        + [f"scoreboard players set #{len(g['seats'])} mj_n {len(g['seats'])}"]
        + [
            line
            for k, level in enumerate(mots.LEVELS, 1)
            for line in [f"data modify storage {ST} mots{k} set value []"]
            + [f"data modify storage {ST} mots{k} append value {SNBT(word)}" for word in level]
        ],
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_pi_pts")]
