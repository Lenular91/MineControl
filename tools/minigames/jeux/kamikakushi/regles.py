"""Kamikakushi: the rules, as functions of the data pack (the train and the forest are in foret.py).

A story in scenes. ``#kamikakushi_e`` is the scene, ``_c`` its age in ticks: « acte_k » opens the scene k, then
« scene_k » runs every tick until the next one is opened. What only one player lives (steps, whispers, a face)
is drawn for each of them by « songe ». The puzzles are in enigmes.py.

 1 the train rides       5 out of the train                9 the glade and who counts
 2 tickets in the bags   6 the path                       10 silence, and the ground opens
 3 the driver's cab,     7 the path that repeats itself   11 the burrow (terrier.py)
   and three fuses       8 the blue fires                 12 the flight
 4 the headlights

From 13 to 21 (the village, the house of the doctor, the tree, the way back), see chapitres.py and bourg.py.

Three of them hunt: the inspector of the train sees who stands or has a light, the one who counts sees who
moves, what crawls in the burrow has no eyes and hears. The sounds are in sons.py, the faces in visages.py.
"""

import math
from types import SimpleNamespace

from jeux.kamikakushi import avis, chapitres, enigmes
from jeux.kamikakushi.foret import BUSH, FL, PERIOD, RIDE, TZ
from jeux.kamikakushi.visages import SERIES
from moteur.commun import GR
from outils.dessin.maisons import Y
from outils.regles import lampe, monstres
from outils.regles.efface import gone
from rendu.hud import pill, raw, row, seg

SHOCK = 34  # ticks of a face on the screen when one is caught
FREE = 70  # ticks to break the roots
DARK = 100  # ticks without a single lamp before the way opens
SHARE = ((1, 4), (2, 5), (4, 6), (6, 8))  # from n players: dolls to bring back
SEES, STOP = 26, 12  # how far who counts looks for a move, and the ticks one has to stop
LATE = 200  # ticks that the first of the group waits for the others
CLUES = 7
FUSES = 3  # one in each car
SPOOLS = ((1, 3), (3, 4), (5, 5))  # from n players: spools to cut in the burrow
RUN, WALK, HEARD = 21, 11, 40  # how far one is heard there, and the ticks one is remembered
PANIC = (45, 95)  # seconds between two frights that only one player lives
PALE, GREY, RED, GOLD, BLUE = "#b9c8e8", "gray", "#ff5a5a", "#ffd65c", "#6fd0ff"
STATES = (
    "vivant",
    "prise",
    "sorti",
    "classe",
    "regarde",
    "moi",
    "proie",
    "porteur",
    "ami",
    "tete",
    "dedans",
    "piste",
    "abri",
    "victime",
)
LAMP = 'goat_horn[custom_data~{mj:"lampe"}]'
MASK = 'paper[custom_data~{mj:"visage"}]'
DOLL = 'paper[custom_data~{mj:"kokeshi"}]'
NOTES = 'written_book[custom_data~{mj:"carnet"}]'
NUMBERS = ("un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit")
WHISPERS = (  # under the name of a friend, to one player only
    "attends moi",
    "t'es où ??",
    "viens voir ici",
    "c'est toi derrière moi ?",
    "pourquoi tu t'es arrêté",
    "j'entends quelqu'un pleurer",
    "ne te retourne pas",
    "je suis pas à côté de toi",
)
# « Kagome, kagome »: who stands behind you? In half tones from the lowest note
TUNE = (15, 15, 17, 15, None, 15, 15, 12, 10, 12, 15, 15, 12, 10, None, 12, 10, 8, 10, 12, 12, None)


def when(i):
    """What makes the bar change: the dolls are to be brought back, then she runs after everybody."""
    return (
        f"if score #{i}_e mj_n matches 9",
        f"if score #{i}_e mj_n matches 12",
        f"if score #{i}_e mj_n matches 6..",
        f"if score #{i}_e mj_n matches 11",
        f"if score #{i}_e mj_n matches 13..14",
        f"if score #{i}_e mj_n matches 15..16",
        f"if score #{i}_e mj_n matches 17..18",
        f"if score #{i}_e mj_n matches 19..20",
        f"if score #{i}_e mj_n matches 21..",
    )


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    dolls, flight, forest, below, *later = (f"execute {c} run " for c in when(i))
    many_ = pill("gens", *kit.left("white", " voyageurs"))
    found = pill("sapin", raw("$(a)", "#ffd65c"), seg("/", GR), raw("$(b)", GR), seg(" poupées", GR))
    return [
        ("", row(pill("sapin", seg("Chapitre 1 : l'arrêt", "#b9c8e8")), many_)),
        (forest, row(pill("sapin", seg("Chapitre 2 : la forêt", "#b9c8e8")), many_)),
        (dolls, row(found, many_)),
        (below, row(pill("sapin", seg("Sous la clairière", "#ff8a8a")), many_)),
        (flight, row(pill("torii", seg("Fuyez !", "#ff8a8a")), many_)),
        *[
            (when_, row(pill("sapin", seg(f"Chapitre {c} : {name}", "#b9c8e8")), many_))
            for when_, c, name in zip(
                later,
                (3, 4, 5, 6, 6),
                ("le village", "le médecin", "l'arbre", "la fuite", "le dernier train"),
            )
        ],
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM, cx = f"{NS}:{g['id']}", f"{NS}:arenes", g["x"]
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    alive = "@a[tag=mj_km_vivant]"
    free = "@a[tag=mj_km_vivant,tag=!mj_km_prise,tag=!mj_km_sorti,scores={mj_km_choc=0}]"
    prey = "@a[tag=mj_km_proie,limit=1]"
    she = "@e[type=item_display,tag=mj_km_elle,limit=1]"
    hunter = "@e[type=item_display,tag=mj_km_chasseur,limit=1]"  # any of the three
    ours = lambda name: f"{NS}:kami.{name}"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    written = set()

    def F(name, *lines):
        assert name not in written, ("two functions with one name", name)
        written.add(name)
        kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")

    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    there = lambda name: f"execute in {DIM} run {call(name)}"
    put = lambda k, v: f"scoreboard players set {n(k)} {v}"
    age = lambda c, *lines: [f"execute if score {n('c')} matches {c} run {line}" for line in lines]
    also = lambda sel, *more: f"{sel[:-1]},{','.join(more)}]"
    who = {"selector": "@s", "color": "white"}
    pitch = lambda tone: round(2 ** ((tone - 12) / 12), 3)

    def zone(x1, z1, x2, z2):
        """What a selector needs to find who stands between two corners, whatever their height."""
        return f"x={cx + min(x1, x2)},y=60,z={min(z1, z2)},dx={abs(x2 - x1)},dy=120,dz={abs(z2 - z1)}"

    def title(sel, big, small, col=PALE, stay=50):
        return [
            f"title {sel} times 5 {stay} 15",
            f"title {sel} subtitle " + SNBT({"text": small, "color": "white"}),
            f"title {sel} title " + SNBT({"text": SC(big), "color": col, "bold": True}),
            f"scoreboard players set {sel} mj_km_lit {stay + 15}",  # a notice waits until it is gone
        ]

    sound = lambda sel, what, vol=1, pitch=1, where="~ ~ ~": (
        f"execute as {sel} at @s run playsound {what} master @s {where} {vol} {pitch}"
    )
    near = lambda what, vol=1, pitch=1, where="~ ~ ~": (
        f"playsound {what} hostile {here} {where} {vol} {pitch}"
    )
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": PALE}, *parts])

    # What matters is also shown in the middle of the screen, one notice after the other, and kept in a notebook:
    # the lists are in the storage, one for each player, whose number is « mj_km_id ».
    notices, received, heard = [], [], {}

    def flat(parts):
        """[(words or score, colour)]: what avis.py draws."""
        return [
            ({"score": p["score"]} if "score" in p else p["text"], p.get("color", "white")) for p in parts
        ]

    def number(label, rows, colour):
        """The notice with these words: « montre_k » draws it for one player."""
        if (label, rows, colour) not in notices:
            notices.append((label, rows, colour))
            k, stay = len(notices), avis.lasts(rows)
            F(
                f"montre_{k}",
                f"title @s times 4 {stay} 8",
                "title @s subtitle " + SNBT(avis.notice(label, rows, colour)),
                'title @s title ""',
                f"scoreboard players set @s mj_km_lit {stay + 14}",
            )
        return notices.index((label, rows, colour)) + 1

    def notice(sel, kind, *parts, short=None, label=None):
        """One command: says it in the chat, shows it as soon as the screen is free, writes it in the notebook.
        short: other words for the screen, when these name a player. label: what is written above, a paper mostly."""
        name, colour, ink = avis.KINDS[kind]
        told = parts
        if label:
            told = [{"text": "✎ ", "color": GOLD, "bold": True}]
            told += [w | {"color": GOLD, "bold": True} for w in label] + [{"text": "\n"}, *parts]
        title_ = [w for w, _ in flat(label)] if label else name and [name]
        shown = short or parts
        kept = shown if any("selector" in w for w in parts) else parts
        dark = {GOLD: "#8a5a00", RED: "#a02020", BLUE: "#1f5f8a"}
        head = [w | {"color": ink, "bold": True} for w in (label or [{"text": name or ""}])]
        page = [
            [
                *head,
                {"text": "\n\n"},
                *(
                    (w if isinstance(w, dict) else {"text": w}) | {"color": dark.get(c, "black")}
                    for w, c in leaf
                ),
            ]
            for leaf in avis.leaves("".join(w.get("text", "00") for w in head), flat(kept))
        ]
        ks = [number(title_, rows, colour) for rows in avis.pages(flat(shown), bool(title_))]
        if (ks, page) not in received:
            received.append((ks, page))
            r = len(received)
            F(
                f"recoit_{r}",
                f"data modify storage {ST} avis set value {{n:{ks[0]},"
                + ",".join(f"{key}:{SNBT(['', *leaf])}" for key, leaf in zip(("page", "suite"), page))
                + "}",
                *([call("note")] if title_ else []),  # what is only said is not kept
                *[call(f"montre_{k}") for k in ks[:1] if kind == "danger"],
                *[
                    line
                    for k in (ks[1:] if kind == "danger" else ks)
                    for line in (f"data modify storage {ST} avis.n set value {k}", call("en_file"))
                ],
            )
        r = received.index((ks, page)) + 1
        fn = f"avis_{r}_{heard.setdefault((sel, SNBT(list(told))), len(heard))}"
        if fn not in written:
            F(
                fn,
                tell(sel, *told),
                f"execute as {sel} if entity @s[tag=mj_km_vivant] run {call(f'recoit_{r}')}",
            )
        return call(fn)

    def says(sel, name, text, col="white"):
        """Somebody speaks: under the picture as in a film, unless something is already written there."""
        told = [{"text": f"{name} : ", "color": GREY}, {"text": text, "color": col, "italic": True}]
        [rows] = avis.pages(flat(told), label=False)
        k = number(None, rows, "white")
        fn = f"dit_{k}_{heard.setdefault(sel, len(heard))}"
        if fn not in written:
            F(
                fn,
                tell(sel, *told),
                f"execute as {sel} if score @s mj_km_lit matches ..0 run {call(f'montre_{k}')}",
            )
        return call(fn)

    number_of = f"execute store result storage {ST} avis.id int 1 run scoreboard players get @s mj_km_id"
    F(
        "en_file",  # as a player: the notice waits for its turn, a danger never does
        number_of,
        "scoreboard players add @s mj_km_file 1",
        f"{call('range')} with storage {ST} avis",
    )
    F("range", f"$data modify storage {ST} files.j$(id) append value $(n)")
    F(
        "note",  # as a player: written once in their notebook
        number_of,
        f"data remove storage {ST} avis.neuf",
        f"{call('ecrit')} with storage {ST} avis",
        f"execute if data storage {ST} avis.neuf run {call('carnet')}",
    )
    F(
        "ecrit",
        f"$execute if data storage {ST} lus.j$(id).n$(n) run return 0",
        f"$data modify storage {ST} lus.j$(id).n$(n) set value 1b",
        f"data modify storage {ST} avis.neuf set value 1b",
        f"$execute if data storage {ST} avis.suite run"
        f" data modify storage {ST} pages.j$(id) prepend from storage {ST} avis.suite",
        f"$data modify storage {ST} pages.j$(id) prepend from storage {ST} avis.page",
    )
    F(
        "herite",  # as who comes in late: what the friend beside them has already found
        number_of,
        f"execute store result storage {ST} avis.de int 1 run scoreboard players get #ami mj_n",
        f"{call('recopie')} with storage {ST} avis",
        call("carnet"),
    )
    F(
        "recopie",
        f"$data modify storage {ST} pages.j$(id) set from storage {ST} pages.j$(de)",
        f"$data modify storage {ST} lus.j$(id) set from storage {ST} lus.j$(de)",
    )
    F(
        "carnet",  # as a player: the notebook, the last thing found on its first page
        number_of,
        f"{call('relie')} with storage {ST} avis",
        f"execute if data storage {ST} livre.p[0] run {call('donne_carnet')} with storage {ST} livre",
    )
    F(
        "relie",
        f"data modify storage {ST} livre set value {{p:[]}}",
        f"$data modify storage {ST} livre.p set from storage {ST} pages.j$(id)",
    )
    F(
        "donne_carnet",
        '$item replace entity @s hotbar.1 with written_book[item_model="minecraft:writable_book",'
        f'custom_name={{text:"Carnet",color:"{GOLD}",italic:false}},enchantment_glint_override=false,'
        'lore=[{text:"Tout ce que tu as trouvé.",color:"gray",italic:false}],'
        'tooltip_display={hidden_components:["minecraft:written_book_content"]},custom_data={mj:"carnet"},'
        'written_book_content={title:"Carnet",author:"",pages:$(p)}]',
    )
    F(
        "suivant",  # as a player whose screen is free: the first of those that wait
        number_of,
        f"{call('prend')} with storage {ST} avis",
        f"{call('montre')} with storage {ST} avis",
    )
    F(
        "prend",
        "scoreboard players remove @s mj_km_file 1",
        f"$data modify storage {ST} avis.n set from storage {ST} files.j$(id)[0]",
        f"$data remove storage {ST} files.j$(id)[0]",
    )
    F("montre", f"$function {NS}:{i}/montre_$(n)")
    box = lambda c: " ".join(map(str, c))
    fill = lambda c, block: f"fill {box(c)} {block}"
    model = lambda name: f'components:{{"minecraft:item_model":"{NS}:npc/{name}"}}'
    display = lambda tags, what, size, block=0, more="": (
        f'summon item_display ~ ~ ~ {{Tags:["mj_km_ent",{",".join(json(t) for t in tags)}],teleport_duration:2,{more}'
        + (f"brightness:{{sky:0,block:{block}}}," if block else "")
        + f'item:{{id:"minecraft:paper",count:1,{model(what)}}},'
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
        f"scale:[{size}f,{size}f,{size}f]}}}}"
    )

    def body(tags, skin, size=1, yaw=0):
        """A character of the game: only for those who take the faces of the players."""
        return (
            f'{{Tags:["mj_km_ent",{",".join(json(t) for t in tags)}],immovable:1b,Invulnerable:1b,Silent:1b,'
            f"NoGravity:1b,hide_description:1b,Rotation:[{yaw}f,0f],"
            f'profile:{{texture:"{NS}:entity/npc/{skin}",model:"wide"}},'
            f'attributes:[{{id:"minecraft:scale",base:{size}}}]}}'
        )

    creature = lambda tags, name, size, yaw=0: monstres.creature(name, size, ["mj_km_ent", *tags], yaw)
    figure = lambda tags, name, size, yaw=0, more="": monstres.figure(
        name, size, ["mj_km_ent", *tags], yaw, more
    )
    guardians = [(j, (x, y, round(z + (j - 1.5) * 1.9, 2))) for x, y, z in g["ledge"] for j in range(4)]

    def traveller(k, seated=False):
        """The one opposite: a woman now and then."""
        if k % 3 == 1:
            return "femme_assise" if seated else "femme_debout"
        return "homme_assis" if seated else "homme_debout"

    of = lambda **what: {"condition": "minecraft:entity_properties", "entity": "this", "predicate": what}
    kit.data("predicate/km_bouge.json", of(movement={"horizontal_speed": {"min": 0.7}}))
    kit.data("predicate/km_court.json", of(flags={"is_sprinting": True}))
    kit.data("predicate/km_accroupi.json", of(flags={"is_sneaking": True}))
    kit.data("tags/block/km_creux.json", {"values": ["minecraft:air", "minecraft:light"]})
    soft = ("air", "light", "hanging_roots", "pale_hanging_moss", "cobweb")
    kit.data("tags/block/km_vide.json", {"values": [f"minecraft:{b}" for b in soft]})
    moves = f"if predicate {NS}:km_bouge"

    # ------------------------------------------------------------------ the place, as it was
    hedges, blind, bulb = g["hedges"], g["blind"], g["bulb"]
    shut = lambda c: fill(c, f"{BUSH} replace air")
    opened = lambda c: fill(c, "air replace azalea_leaves")
    at_ = lambda c: f"{c[0]} {c[1]} {c[2]}"
    lamps = lambda spots, lit: [f"setblock {at_(c)} {bulb}[lit={'true' if lit else 'false'}]" for c in spots]

    def iron(c, facing, open_):
        x, y, z = c
        return [
            f"setblock {x} {y + k} {z} iron_door[facing={facing},half={half},hinge=left,open={'true' if open_ else 'false'}]"
            for k, half in ((0, "lower"), (1, "upper"))
        ]

    rails = [(cx + x, Y + 3, TZ) for x in (-6, 1, 6)]  # where the headlights show her
    fires = [(x, y + 1, z) for x, y, z in g["fires"]]
    closing = [
        opened(hedges["back"]),
        shut(hedges["way"]),
        *map(shut, blind),
        opened(hedges["behind"]),
        shut(hedges["rope"]),
        fill(g["niche"]["gate"], "mangrove_roots"),
        fill(g["racines"], "mangrove_roots"),
        *lamps(g["bulbs"], False),
        *lamps(g["ride_bulbs"], True),
        *lamps(g["heads"], False),
        *iron(g["cab"], "east", False),
        *[line for c in g["exits"] for line in iron(c, "south", False)],
        *[f"setblock {at_(c)} air" for c in rails],
        *[f"fill {at_(c)} {at_(c)} air replace light" for c in fires],
    ]
    zero = [
        put(k, 0)
        for k in (
            *(
                "t",
                "e",
                "c",
                "id",
                "joue",
                "indices",
                "valise",
                "boucle",
                "noir",
                "passe",
                "clos",
                "pose",
                "but",
            ),
            *("h", "ht", "nb", "jusque", "rythme", "verrou", "sauves", "regle", "pris"),
            *("cab", "fus", "k", "kt", "kp", "ks", "panne", "r", "rt", "rb", "coupe", "bobines", "mus"),
            *enigmes.SCORES,
            *chapitres.SCORES,
        )
    ]
    clean = [
        f"execute as @e[type=marker,tag=mj_km_lum] at @s run {call('noir')}",
        gone("@e[tag=mj_km_ent]"),
        *zero,
        *[f"data remove storage {ST} {what}" for what in ("files", "pages", "lus")],
        there("ferme"),
    ]
    F("pret", *clean, f"schedule clear {NS}:{i}/sortie")
    F("depart", *clean, *[f"tag {playing} remove mj_km_{k}" for k in STATES], at(playing, "vide"))
    own = (
        "souffle",
        "poupee",
        "lampe",
        "choc",
        "songe",
        "suivi",
        "echo",
        "flash",
        "voix",
        "face",
        "image",
        "peur",
        "bruit",
        "vu",
        "nuit",
        "charge",
        "file",
        "lit",
    )
    F(
        "vide",
        f"clear @s {NOTES}",
        f"clear @s {LAMP}",
        f"clear @s {MASK}",
        f"clear @s {DOLL}",
        *[f"scoreboard players set @s mj_km_{k} 0" for k in own],
        "scoreboard players set @s mj_tir 0",
        f"attribute @s movement_speed modifier remove {NS}:km_choc",
        f"attribute @s jump_strength modifier remove {NS}:km_choc",
        f"attribute @s movement_speed modifier remove {NS}:km_poids",
        f"attribute @s movement_speed modifier remove {NS}:km_souffle",
        "xp set @s 0 levels",
        "xp set @s 0 points",
    )

    # ------------------------------------------------------------------ the players
    F(
        "tirage",
        f"execute store result score {n('joue')} if entity {playing}",
        *[
            f"execute if score {n('joue')} matches {least}.. run {put('but', dolls)}"
            for least, dolls in SHARE
        ],
        f"execute as {playing} at @s run {call('entre')}",
        call("acte_1"),
    )
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        call("vide"),
        f"scoreboard players operation @s mj_km_id = {n('id')}",
        "tag @s add mj_km_vivant",
        "team join mj_kami @s",
        "effect give @s resistance infinite 4 true",
        "scoreboard players set @s mj_km_songe 30",
        f"scoreboard players set @s mj_km_souffle {enigmes.BREATH}",
        f"scoreboard players set @s mj_km_charge {chapitres.CHARGE}",
        "execute store result score @s mj_km_peur run random value 25..60",
        "scoreboard players set @s mj_km_voix 25",
        *lampe.give("km"),
    )
    F(
        "arrive",
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute if score {n('e')} matches 1..20 if entity {alive} run return run {call('rejoint')}",
        "tag @s add mj_km_regarde",
        call("regarde"),
    )
    F(
        "rejoint",  # the story is long: one comes in beside a friend, at any time
        "tag @a remove mj_km_ami",
        f"tag {also(free, 'sort=random', 'limit=1')} add mj_km_ami",
        f"execute unless entity @a[tag=mj_km_ami] run tag {also(alive, 'limit=1')} add mj_km_ami",
        f"tag @s add mj_vivant_{i}",
        "tp @s @a[tag=mj_km_ami,limit=1]",
        "execute if entity @a[tag=mj_km_ami,tag=mj_km_prise] run tag @s add mj_km_prise",
        "scoreboard players operation #ami mj_n = @a[tag=mj_km_ami,limit=1] mj_km_id",
        "tag @a remove mj_km_ami",
        f"scoreboard players add {n('joue')} 1",
        f"execute at @s run {call('entre')}",
        call("herite"),
        f"execute if score {n('e')} matches 2.. run {call('allume')}",
        tell(here, who, {"text": " était dans un autre wagon.", "color": GREY}),
    )
    F(
        "regarde",
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        *title("@s", "tu regardes", "vole où tu veux, et ne dis rien aux joueurs"),
        f"function {NS}:spectre/aide",
    )
    lamp = lampe.item(NS, GOLD)
    F("allume", f"item replace entity @s hotbar.0 with {lamp}", "scoreboard players set @s mj_km_lampe 1")
    lampe.rules(F, call, NS, "km")
    F(
        "clic",
        "scoreboard players set @s mj_tir 0",
        "scoreboard players add @s mj_km_lampe 1",
        "execute if score @s mj_km_lampe matches 2.. run scoreboard players set @s mj_km_lampe 0",
        "playsound block.lever.click master @s ~ ~ ~ 0.4 1.8",
    )
    F(
        "lampe",
        "scoreboard players operation #id mj_n = @s mj_km_id",
        lampe.mine("km"),
        "scoreboard players operation #feu mj_n = @s mj_km_lampe",
        "execute unless score @s mj_km_choc matches 0 run scoreboard players set #feu mj_n 0",
        "execute store result score #alea mj_n run random value 1..7",
        f"execute if score #alea mj_n matches 1..2 if entity {also(hunter, 'distance=..12')} run scoreboard players set #feu mj_n 0",
        f"execute if score {n('panne')} matches 1.. run scoreboard players set #feu mj_n 0",
        f"execute if score {n('e')} matches 17 if score @s mj_km_charge matches ..0 run scoreboard players set #feu mj_n 0",
        "scoreboard players set #pas mj_n 0",
        f"execute if score #feu mj_n matches 0 run {call('eteint')}",
        f"execute if score #feu mj_n matches 1.. anchored eyes positioned ^ ^ ^ run {call('rayon')}",
        "tag @e[type=marker,tag=mj_km_ici] remove mj_km_ici",
    )

    # ------------------------------------------------------------------ faces, and who is seen for a moment
    mask = lambda k: (
        f'item replace entity @s armor.head with paper[item_model="{NS}:nuit",custom_name={{text:"...",italic:false}},'
        f'equippable={{slot:"head",camera_overlay:"{NS}:misc/kami_{k}",equip_sound:"minecraft:intentionally_empty"}},'
        'enchantments={"minecraft:binding_curse":1},enchantment_glint_override=false,custom_data={mj:"visage"}]'
    )
    for k, (name, frames) in enumerate(SERIES.items(), 1):
        starts = [sum(t for _, t in frames[:j]) for j in range(len(frames) + 1)]
        F(
            f"face_{name}",
            f"scoreboard players set @s mj_km_face {k}",
            "scoreboard players set @s mj_km_image 0",
            f"scoreboard players set @s mj_km_flash {starts[-1]}",
            mask(frames[0][0]),
        )
        F(
            f"image_{name}",
            *[
                f"execute if score @s mj_km_image matches {t} run {mask(frame)}"
                for t, (frame, _) in zip(starts[1:-1], frames[1:])
            ],
        )
    F(
        "flash",  # the pictures of a face, one after the other
        "scoreboard players remove @s mj_km_flash 1",
        "scoreboard players add @s mj_km_image 1",
        *[
            f"execute if score @s mj_km_face matches {k} run {call(f'image_{name}')}"
            for k, name in enumerate(SERIES, 1)
        ],
        f"execute if score @s mj_km_flash matches ..0 run clear @s {MASK}",
    )
    alone = lambda what, vol=1, tone=1, where="~ ~ ~": (
        f"playsound {ours(what)} master @s {where} {vol} {tone}"
    )
    calm = [
        "execute unless score @s mj_km_choc matches 0 run return 0",
        "execute if score @s mj_km_flash matches 1.. run return 0",
    ]
    fright = lambda name, face, cry, tone=1: F(
        name,
        *calm,
        call(f"face_{face}"),
        alone(cry, 1, tone),
        alone("choc"),
        "effect give @s darkness 3 0 true",
    )
    fright("eclair", "fille", "cri1")
    fright("eclair_pendu", "pendu", "cri3", 1.1)
    fright("eclair_controleur", "controleur", "cri2")
    fright("eclair_terrier", "terrier", "cri2", 0.85)
    F(
        "eclair_ombre",  # was there something? no cry, one blow
        *calm,
        call("face_ombre"),
        alone("choc", 0.8, 0.7),
        alone("murmure1", 1, 0.9),
    )
    F(
        "bondit",  # somebody rushes out of the dark at one player
        *calm,
        "scoreboard players set #pas mj_n 0",
        f"execute rotated ~ 0 positioned ~ ~.6 ~ run {call('bondit_loin')}",
    )
    F(
        "bondit_loin",
        "scoreboard players add #pas mj_n 1",
        f"execute if score #pas mj_n matches ..6 positioned ^ ^ ^1 if block ~ ~ ~ #{NS}:km_vide run return run {call('bondit_loin')}",
        f"execute if score #pas mj_n matches ..3 run return run {call('eclair_pendu')}",  # a wall: nearer still
        "execute positioned ~ ~-.6 ~ run summon item_display ~ ~ ~ "
        + creature(["mj_km_bond"], "compteuse", 0.8),
        "scoreboard players set @e[type=item_display,tag=mj_km_bond] mj_km_attend 16",
        "execute as @e[type=item_display,tag=mj_km_bond] at @s run " + call("retourne"),
        alone("cri2", 1, 1.15),
        alone("archet"),
    )
    F(
        "bond",  # as who rushes, every tick
        "scoreboard players remove @s mj_km_attend 1",
        f"execute facing entity {also(alive, 'sort=nearest', 'limit=1')} feet rotated ~ 0 run tp @s ^ ^ ^.45 ~ 0",
        f"execute unless score @s mj_km_attend matches ..0 unless entity {also(alive, 'distance=..0.9')} run return 0",
        f"function {NS}:efface",
    )
    F(
        "derriere",  # somebody stands behind one player, and only cries out when they turn round
        *calm,
        "execute if entity @e[type=item_display,tag=mj_km_dos] run return 0",
        f"execute rotated ~ 0 unless block ^ ^ ^-2 #{NS}:km_vide run return 0",
        f"execute rotated ~ 0 positioned ^ ^1 ^-2 unless block ~ ~ ~ #{NS}:km_vide run return 0",
        "execute rotated ~ 0 positioned ^ ^ ^-2 run summon item_display ~ ~ ~ "
        + creature(["mj_km_dos"], "compteuse", 0.8),
        "scoreboard players set @e[type=item_display,tag=mj_km_dos] mj_km_attend 170",
        "scoreboard players operation @e[type=item_display,tag=mj_km_dos] mj_km_id = @s mj_km_id",
        "execute as @e[type=item_display,tag=mj_km_dos] at @s run " + call("retourne"),
        "execute as @e[type=item_display,tag=mj_km_dos] run " + monstres.asks("compteuse", "guette"),
        alone("haleine", 1, 0.8, "^ ^1.5 ^-1.2"),
        "title @s times 5 30 10",
        "title @s subtitle " + SNBT({"text": "ne te retourne pas", "color": GREY, "italic": True}),
        'title @s title ""',
    )
    F(
        "dos",  # as who stands behind, every tick
        "scoreboard players remove @s mj_km_attend 1",
        "scoreboard players operation #id mj_n = @s mj_km_id",
        "tag @s add mj_km_la",
        "scoreboard players set #vue mj_n 0",
        f"execute as {alive} if score @s mj_km_id = #id mj_n at @s run {call('dos_vu')}",
        "tag @s remove mj_km_la",
        "execute if score @s mj_km_attend matches 70 run " + near(ours("haleine"), 0.9, 0.7),
        "execute if score #vue mj_n matches 0 if score @s mj_km_attend matches 1.. run return 0",
        f"function {NS}:efface",
    )
    F(
        "dos_vu",  # as the player: is it before their eyes?
        "execute unless entity @e[type=item_display,tag=mj_km_la,distance=..9] run return run scoreboard players set #vue mj_n 1",
        "execute facing entity @e[type=item_display,tag=mj_km_la,limit=1] feet positioned ^ ^ ^1 rotated as @s"
        f" positioned ^ ^ ^-1 if entity @s[distance=..0.62] run return run {call('dos_crie')}",
    )
    F("dos_crie", "scoreboard players set #vue mj_n 1", call("eclair"), alone("cri2", 0.8, 0.9))
    F(
        "appelle",  # your own name, very small, and mouths on both ears
        *calm,
        alone("foule"),
        "title @s times 10 25 15",
        "title @s subtitle " + SNBT({"selector": "@s", "color": "#8a2a2a", "italic": True}),
        'title @s title ""',
    )
    F("monte", *calm, "stopsound @s ambient", alone("montee"))  # it rises, it rises, and nothing comes
    F(
        "tourne_rire",
        *calm,
        alone("rire2"),
        "scoreboard players set @s mj_km_suivi 60",
    )
    frights = ("eclair", "eclair_pendu", "bondit", "bondit", "derriere", "derriere", "eclair_ombre", "appelle", "monte", "tourne_rire")  # fmt: skip
    F(
        "peur",  # by lot, each player in turn; never while somebody is hunted
        "execute store result score @s mj_km_peur run random value {}..{}".format(*PANIC),
        f"execute unless score {n('e')} matches 2..3 unless score {n('e')} matches 5..9 unless score {n('e')} matches 11 unless score {n('e')} matches 13..14 unless score {n('e')} matches 16..17 run return 0",
        f"execute unless score {n('h')} matches 0..1 run return run scoreboard players set @s mj_km_peur 6",
        f"execute if entity {also(hunter, 'distance=..16')} run return run scoreboard players set @s mj_km_peur 8",
        "execute if entity @s[tag=mj_km_prise] run return 0",
        f"execute store result score #alea mj_n run random value 1..{len(frights)}",
        *[
            f"execute if score #alea mj_n matches {k} run return run {call(name)}"
            for k, name in enumerate(frights, 1)
        ],
    )
    F(
        "apparait",  # the little girl, somewhere, for some ticks
        gone("@e[type=item_display,tag=mj_km_fille]"),
        "$execute positioned $(x) $(y) $(z) run summon item_display ~ ~ ~ "
        + creature(["mj_km_fille"], "fille", 0.9, "$(r)"),
        "$scoreboard players set @e[type=item_display,tag=mj_km_fille] mj_km_attend $(t)",
    )
    girl = lambda x, y, z, r, t: f"{call('apparait')} {{x:{cx + x},y:{y},z:{z},r:{r},t:{t}}}"
    F(
        "fille",  # as her, every tick
        "scoreboard players remove @s mj_km_attend 1",
        f"execute if score @s mj_km_attend matches 1.. if score {n('e')} matches ..4 run return 0",
        f"execute if score @s mj_km_attend matches 1.. if score {n('e')} matches 10 run return 0",
        "execute if score @s mj_km_attend matches 1.. unless entity @a[tag=mj_km_vivant,distance=..5] run return 0",
        "particle smoke ~ ~.7 ~ 0.2 0.5 0.2 0.01 20",
        near(ours("rire1"), 0.8, 0.9),
        f"function {NS}:efface",
    )
    F(
        "retourne",  # who stands there turns to the nearest player
        f"execute facing entity {also(alive, 'sort=nearest', 'limit=1')} feet run rotate @s ~ 0",
    )

    # ------------------------------------------------------------------ 1. the train rides
    scenery = [  # what the windows show: posts and trunks, that start again far behind
        f"execute in {DIM} run summon block_display {cx + 4 + 10 * k} {FL + RIDE - 4} {TZ + (-7.5 if k % 2 else 7)} "
        f'{{Tags:["mj_km_ent","mj_km_poteau"],teleport_duration:1,brightness:{{sky:0,block:{4 + k % 3}}},'
        f'block_state:{{Name:"minecraft:{"spruce_log" if k % 4 else "stripped_dark_oak_log"}"}},'
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
        f"scale:[{0.5 + 0.3 * (k % 3)}f,14f,{0.5 + 0.3 * (k % 3)}f]}}}}"
        for k in range(10)
    ]
    F(
        "acte_1",
        put("e", 1),
        put("c", 0),
        *[
            f"execute in {DIM} positioned {x} {y + RIDE} {z} run summon item_display ~ ~ ~ "
            + figure(["mj_km_gens"], traveller(k, seated=True), 1, yaw)
            for k, (x, y, z, yaw) in enumerate(g["people"])
        ],
        *scenery,
        *title(here, "Kamikakushi", "chapitre 1 : l'arrêt", PALE, 80),
        notice(
            here,
            "indice",
            {
                "text": "13 novembre, dernier train. Vous vous étiez endormis.",
                "color": "white",
                "italic": True,
            },
            label=[{"text": "Le dernier train"}],
        ),
    )
    F(
        "defile",
        "tp @s ~1.7 ~ ~",
        f"execute if entity @s[x={cx + 104},y=0,z=0,dx=40,dy=300,dz=200] run tp @s ~-100 ~ ~",
    )
    F(
        "passante",
        "tp @s ~1.7 ~ ~",
        f"execute if entity @s[x={cx + 95},y=0,z=0,dx=40,dy=300,dz=200] run function {NS}:efface",
    )
    speaker = lambda text, low=1: [
        sound(here, ours("annonce"), 0.7, low),
        says(here, "Haut-parleur", text),
    ]
    F("nuit_train", *lamps(g["ride_bulbs"], False), sound(here, "block.copper_bulb.turn_off", 1, 0.6))
    F("jour_train", *lamps(g["ride_bulbs"], True), sound(here, "block.copper_bulb.turn_on", 1, 0.7))
    F(
        "debout",  # in the dark they left their seats: the aisle is full of them
        gone("@e[tag=mj_km_gens]"),
        *[
            f"execute positioned {cx + 33 + 2.4 * k:.1f} {FL + 1 + RIDE} {TZ + (0.1 if k % 2 else 0.9)} run summon item_display ~ ~ ~ "
            + figure(["mj_km_gens"], traveller(k), 1)
            for k in range(len(g["people"]))
        ],
        at("@e[type=item_display,tag=mj_km_gens]", "retourne"),
    )
    ctrl = "@e[type=item_display,tag=mj_km_ctrl,limit=1]"
    inspector = lambda yaw=0: (
        "summon item_display ~ ~ ~ " + creature(["mj_km_ctrl", "mj_km_chasseur"], "controleur", 0.95, yaw)
    )
    inspects = lambda x: [
        gone("@e[tag=mj_km_ctrl]"),
        f"execute positioned {cx + x} {FL + 1 + RIDE} {TZ + 0.5} run {inspector()}",
        at("@e[type=item_display,tag=mj_km_ctrl]", "retourne"),
    ]
    F(
        "scene_1",
        at("@e[type=block_display,tag=mj_km_poteau]", "defile"),
        at("@e[type=item_display,tag=mj_km_fille]", "passante"),
        *age(110, *speaker("Prochain arrêt dans onze minutes.")),
        *age(230, *speaker("Merci de ne pas regarder par les fenêtres.")),
        *age(262, girl(8, FL + RIDE, TZ - 9, 0, 60)),
        *age(370, *speaker("Merci de ne pas descendre.", 0.9)),
        *age(402, girl(8, FL + RIDE + 1, TZ - 5.2, 0, 60)),
        *age(410, sound(here, "block.glass.hit", 1, 0.5)),
        *age(490, *speaker("Merci.", 0.7)),
        *age(540, call("nuit_train")),
        *age(546, at("@e[type=item_display,tag=mj_km_gens]", "retourne")),
        *age(554, call("jour_train"), sound(here, ours("murmure2"), 0.8)),
        # somebody wants the tickets; nearer each time the light comes back
        *age(600, *inspects(33.2), sound(here, "block.iron_door.open", 0.8, 0.6)),
        *age(612, says(here, "Contrôleur", "Billets, s'il vous plaît.")),
        *age(690, call("nuit_train"), sound(alive, ours("haleine"), 0.5, 0.7)),
        *age(694, *inspects(36.6)),
        *age(702, call("jour_train"), sound(here, ours("friture"), 0.5)),
        *age(730, says(here, "Contrôleur", "Il manque un billet.")),
        *age(790, call("nuit_train"), sound(here, "block.wood.step", 1, 0.5)),
        *age(794, *inspects(40)),
        *age(802, call("jour_train"), sound(here, ours("friture"), 0.6, 0.8)),
        *age(830, says(here, "Contrôleur", "Quelqu'un est monté sans billet.")),
        *age(890, call("nuit_train"), f"stopsound {here} ambient"),
        *age(892, gone("@e[tag=mj_km_ctrl]"), sound(alive, ours("foule"))),
        *age(972, at(alive, "eclair_controleur")),
        *age(1010, call("jour_train"), sound(here, ours("rire3"), 0.5)),
        *age(1080, call("nuit_train")),
        *age(1084, call("debout")),
        *age(1092, call("jour_train"), sound(here, ours("archet"))),
        *age(1128, call("nuit_train")),
        *age(1130, gone("@e[tag=mj_km_gens]")),
        *age(1140, call("jour_train"), *speaker("Terminus.", 0.6)),
        *age(1190, call("nuit_train"), sound(here, "block.grindstone.use", 1, 0.5)),
        *age(1194, sound(here, "entity.minecart.riding", 1, 1.6)),
        *age(1208, sound(here, "block.grindstone.use", 1, 0.6), sound(here, ours("cri_loin"), 1, 1.3)),
        *age(1215, f"effect give {alive} blindness 3 0 true", sound(here, ours("choc"))),
        *age(1240, at(alive, "descend"), call("acte_2")),
    )
    F(
        "descend",  # the same train, standing still among the trees
        f"tp @s ~ ~-{RIDE} ~",
        call("allume"),
    )

    # ------------------------------------------------------------------ 2. the train has stopped
    cab, desk = g["cab"], g["desk"]
    F(
        "acte_2",
        put("e", 2),
        put("c", 0),
        "kill @e[tag=mj_km_poteau]",
        gone("@e[tag=mj_km_gens]"),
        gone("@e[tag=mj_km_ctrl]"),
        gone("@e[tag=mj_km_fille]"),
        *[
            line
            for x, y, z in g["bags"]
            for line in (
                f"execute in {DIM} positioned {x} {y + 0.35:.2f} {z} run {display(['mj_km_bagage'], 'valise', 0.9)}",
                f'summon interaction {x} {y - 0.1:.2f} {z} {{Tags:["mj_km_ent","mj_km_valise"],width:1.05f,height:1f,response:1b}}',
            )
        ],
        f"summon interaction {cab[0] + 0.5} {cab[1]} {cab[2] + 0.5} "
        '{Tags:["mj_km_ent","mj_km_cabine"],width:1.1f,height:2f,response:1b}',
        call("prepare"),
        # those who hang from the branches, and the statues of the path
        *[
            f"execute in {DIM} positioned {x} {y} {z} run summon item_display ~ ~ ~ "
            + figure(["mj_km_pendue", f"mj_km_{group}"], f"pendue_{k % 2}", 0.85, (37 * k) % 360)
            for group, found in g["dolls"].items()
            for k, (x, y, z) in enumerate(found)
        ],
        *[
            f"execute in {DIM} positioned {x} {y} {z} run summon item_display ~ ~ ~ "
            + figure(["mj_km_statue", f"mj_km_s{j}"], "jizo", 1.05, -90)
            for j, (x, y, z) in guardians
        ],
        *[
            line
            for j, (x, y, z) in guardians
            for line in (
                f"summon interaction {x} {y - 0.4:.1f} {z} "
                f'{{Tags:["mj_km_ent","mj_km_gardien","mj_km_j{j}"],width:1.3f,height:1.7f,response:1b}}',
                f'summon text_display {x + 0.53:.2f} {y - 0.45:.2f} {z} {{Tags:["mj_km_ent"],Rotation:[-90f,0f],'
                f'view_range:0.3f,background:0,brightness:{{sky:0,block:8}},text:{{text:"{j + 1}",color:"{GREY}"}}}}',
            )
        ],
        *[
            line
            for k, (x, y, z) in enumerate(g["letters"], 1)
            for line in (
                f"execute in {DIM} positioned {x + 0.5} {y + 0.7} {z + 0.5} run {display(['mj_spin', f'mj_km_l{k}'], 'lettre', 0.6, 6)}",
                f"summon interaction {x + 0.5} {y} {z + 0.5} "
                f'{{Tags:["mj_km_ent","mj_km_lettre","mj_km_l{k}"],width:1.4f,height:1.4f,response:1b}}',
            )
        ],
        # the first one waits higher, among the needles
        "execute as @e[type=item_display,tag=mj_km_first] at @s if entity @s["
        + zone(-47, 60, -44, 63)
        + "] run tp @s ~ ~4 ~",
        *title(here, "", "le train s'est arrêté", PALE, 40),
        notice(
            here,
            "but",
            {
                "text": "Tout le monde a disparu. Un cadenas à trois chiffres ferme la cabine du conducteur.\n",
                "color": "white",
            },
            {
                "text": "   Fouillez les valises. Clic droit avec la lampe : l'allumer ou l'éteindre.",
                "color": GREY,
            },
        ),
    )
    clicked = (
        "execute on target if entity @s[tag=mj_km_vivant,scores={mj_km_choc=0}] run tag @s add mj_km_moi"
    )
    F(
        "valise",  # as the bag; what is in it depends on how many were opened before
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        f"scoreboard players add {n('valise')} 1",
        near("block.chest.open", 0.7, 1.3),
        *[
            f"execute if score {n('valise')} matches {k} as @a[tag=mj_km_moi,limit=1] at @s run {call(f'valise_{k}')}"
            for k in range(1, 7)
        ],
        "tag @a remove mj_km_moi",
        "kill @s",
    )
    found = lambda text: tell(
        here, who, {"text": " ouvre une valise. ", "color": GREY}, {"text": text, "color": "white"}
    )
    F(
        "valise_1",
        found("Des vêtements d'enfant, trempés. Un billet dans la poche."),
        call("billet_1"),
        "playsound entity.fishing_bobber.splash master @s ~ ~ ~ 0.4 0.6",
    )
    clue = lambda text: [
        f"scoreboard players add {n('indices')} 1",
        *[  # the number is written once for all: the notebook would show the last one everywhere
            f"execute if score {n('indices')} matches {v} run "
            + notice(here, "indice", *text, label=[{"text": f"Indice {v}/{CLUES}"}])
            for v in range(1, CLUES + 1)
        ],
        sound(here, "item.book.page_turn", 1, 0.7),
    ]
    read = lambda text: [{"text": text, "color": "white", "italic": True}]
    F(
        "valise_2",
        *clue(
            read(
                "Une photo de classe, 1926. Vingt élèves. Au dos, au crayon : "
                "« Vingt-et-un sur la photo. Qui a compté ? »"
            )
        ),
    )
    F(
        "valise_3",
        found("Un petit miroir. Quelqu'un est assis derrière."),
        call("eclair"),
    )
    F(
        "valise_4",
        found("Une boîte à musique. Elle joue toute seule, un billet coincé dedans."),
        call("billet_2"),
        near(ours("boite"), 1),
    )
    F(
        "valise_5",
        found("Elle est vide. Le cuir est tiède."),
        call("eclair_ombre"),
    )
    F(
        "valise_6",
        found("Un ruban rouge, noué autour d'un dernier billet."),
        call("billet_3"),
        call("acte_3"),
    )
    F(
        "cabine",  # as the door of the driver
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        near("block.chain.hit", 1, 0.6),
        *title("@a[tag=mj_km_moi]", "", "trois chiffres, trois billets", PALE, 20),
        "tag @a remove mj_km_moi",
    )
    steps = lambda first, xs: [  # somebody walks on the roof
        line
        for k, x in enumerate(xs)
        for line in age(
            first + 7 * k,
            f"execute positioned {cx + x} {FL + 7} {TZ} run " + near("entity.zombie.step", 1.6, 0.5),
        )
    ]
    knock = lambda c, x: [
        line
        for k in (0, 9, 18)
        for line in age(
            c + k, f"execute positioned {cx + x} {FL + 2} {TZ + 5} run " + near("block.glass.hit", 1.6, 0.6)
        )
    ]
    F(
        "scene_2",
        *steps(180, range(66, 12, -3)),
        *knock(520, 40),
        *age(700, sound(alive, "block.wood.break", 0.7, 0.6, "^ ^ ^-9")),
        *age(860, f"execute as {also(alive, 'sort=random', 'limit=1')} at @s run {call('fenetre')}"),
        *steps(1300, range(14, 60, 3)),
        *knock(1700, 58),
        *age(2100, f"execute as {also(alive, 'sort=random', 'limit=1')} at @s run {call('fenetre')}"),
        *age(1000, sound(here, ours("cri_loin"), 0.5)),
        *age(2400, put("c", 160)),
    )
    F(
        "fenetre",  # a face at the window beside a player; the ground is far too low for it
        "execute store result score #q mj_n run data get entity @s Pos[0]",
        f"execute store result storage {ST} f.x double 1 run scoreboard players get #q mj_n",
        f"data merge storage {ST} {{f:{{y:{FL + 0.9},z:{TZ - 4.5},r:0,t:26}}}}",
        f"{call('apparait')} with storage {ST} f",
        "playsound block.glass.hit master @s ~ ~ ~-3 1 0.5",
        alone("archet", 0.8),
    )

    # ------------------------------------------------------------------ 3. the cab
    F(
        "acte_3",
        put("e", 3),
        put("c", 0),
        "kill @e[type=interaction,tag=mj_km_valise]",
        put("aide", 0),
    )
    F(
        "releve",  # the light comes back: they are all there, in the aisle, looking at you
        *lamps(g["bulbs"], True),
        *[
            f"execute positioned {x} {FL + 1} {TZ + (0.1 if k % 2 else 0.9)} run summon item_display ~ ~ ~ "
            + figure(["mj_km_gens"], traveller(k), 1)
            for k, x in enumerate(x0 + a for x0, _ in g["cars"] for a in (5.5, 9.5, 13.5))
        ],
        at("@e[type=item_display,tag=mj_km_gens]", "retourne"),
        sound(here, "block.copper_bulb.turn_on", 1, 0.6),
    )
    F(
        "scene_3",
        *age(50, call("releve")),
        *age(66, gone("@e[tag=mj_km_gens]"), *lamps(g["bulbs"], False)),
        *age(66, sound(here, ours("cri2"), 0.9, 0.9)),
        *age(90, *title(here, "", "la cabine, à l'avant du train", PALE, 40)),
        *steps(500, range(60, 14, -3)),
        *age(1200, put("c", 400)),
        f"execute if score {n('cab')} matches 0 run {call('cadenas')}",
        f"execute if score {n('cab')} matches 1 if score {n('fus')} matches {FUSES}.. run {call('aide_tableau')}",
        f"execute if score {n('cab')} matches 1 run {call('ronde')}",
    )
    F(
        "ouvre_cabine",
        "kill @e[type=interaction,tag=mj_km_cabine]",
        "kill @e[type=interaction,tag=mj_km_chiffre]",
        put("aide", 0),
        *iron(cab, "east", True),
        put("cab", 1),
        put("k", 0),
        put("kt", 300),
        *[
            line
            for seats in g["fuses"]
            for line in (
                f"execute store result score #alea mj_n run random value 1..{len(seats)}",
                *[
                    f"execute if score #alea mj_n matches {k} in {DIM} positioned {x} {y} {z} run {what}"
                    for k, (x, y, z) in enumerate(seats, 1)
                    for what in (
                        display(["mj_spin", "mj_km_fus"], "fusible", 0.5, 7),
                        'summon interaction ~ ~-.4 ~ {Tags:["mj_km_ent","mj_km_fusible"],width:1.05f,height:1.1f,response:1b}',
                    )
                ],
            )
        ],
        near("block.iron_door.open", 1, 0.6),
        f'summon interaction {desk[0]} {desk[1]} {desk[2]} {{Tags:["mj_km_ent","mj_km_pupitre"],width:1.3f,height:1.6f,response:1b}}',
        notice(
            here,
            "indice",
            {
                "text": "« 13 novembre. Elle est encore sur la voie. Chaque année je freine, chaque année il n'y a "
                "personne sous les roues.\n",
                "color": "white",
                "italic": True,
            },
            {
                "text": "Mon père disait : quand le chemin se répète, éteins ta lumière. Les feux bleus "
                "connaissent la sortie.\n",
                "color": BLUE,
                "italic": True,
            },
            {"text": "Cette fois, je descends la chercher. »\n", "color": "white", "italic": True},
            {"text": "   Le pupitre est mort : il manque trois fusibles. Un par wagon.", "color": GREY},
            label=[{"text": "Carnet du conducteur"}],
        ),
        sound(here, "item.book.page_turn", 1, 0.7),
    )
    F(
        "pupitre",
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        f"execute if score {n('fus')} matches ..{FUSES - 1} run return run {call('pupitre_mort')}",
        call("courant"),
    )
    F(
        "pupitre_mort",
        *title("@a[tag=mj_km_moi]", "", "pas de courant : il manque des fusibles", PALE, 30),
        "tag @a remove mj_km_moi",
        near("block.lever.click", 1, 0.6),
    )
    F(
        "fusible",  # as the interaction around it
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        "kill @e[type=item_display,tag=mj_km_fus,distance=..1.5]",
        f"scoreboard players add {n('fus')} 1",
        tell(
            here,
            {"selector": "@a[tag=mj_km_moi]", "color": "white"},
            {"text": " a trouvé un fusible. ", "color": GREY},
            {"score": {"name": f"#{i}_fus", "objective": "mj_n"}, "color": GOLD, "bold": True},
            {"text": f"/{FUSES}", "color": GREY},
        ),
        near(ours("friture"), 1, 1.2),
        # the second one was held by somebody
        f"execute if score {n('fus')} matches 2 as @a[tag=mj_km_moi,limit=1] at @s run {call('eclair_pendu')}",
        f"execute if score {n('fus')} matches {FUSES} run {put('kt', 101)}",
        f"execute if score {n('fus')} matches {FUSES} run "
        + notice(
            here,
            "but",
            {"text": "Un rouge, un bleu, un jaune. ", "color": "white"},
            {"text": "Branchez-les sur le tableau de la cabine, puis essayez le pupitre.", "color": GOLD},
        ),
        f"execute if score {n('fus')} matches {FUSES} run {put('aide', 0)}",
        "tag @a remove mj_km_moi",
        "kill @s",
    )

    # The inspector of a train without passengers: 0 away, 1 walks from one end to the other
    west, east = 15.6, 69.2
    aisle = f"x={cx},y=60,z={TZ - 0.4},dx=90,dy=40,dz=0.8"
    F(
        "ronde",
        f"execute if score {n('k')} matches 0 run return run {call('ronde_attend')}",
        f"execute unless entity {ctrl} run return run {call('ronde_finie')}",
        f"execute as {ctrl} at @s run {call('ronde_marche')}",
    )
    F(
        "ronde_attend",
        f"scoreboard players remove {n('kt')} 1",
        *[
            f"execute if score {n('kt')} matches 100 run {line}"
            for line in (
                *speaker("Contrôle des billets.", 0.8),
                notice(
                    here,
                    "danger",
                    {"text": "Cachez-vous : ", "color": RED, "bold": True},
                    {
                        "text": "accroupis entre deux banquettes, lampe éteinte, et ne bougez plus.",
                        "color": "white",
                    },
                ),
            )
        ],
        f"execute if score {n('kt')} matches 40 run " + sound(here, "block.iron_door.open", 1, 0.5),
        f"execute if score {n('kt')} matches ..0 run {call('ronde_vient')}",
    )
    end_of = lambda x: f"x={cx + x - 9},y=60,z={TZ - 6},dx=18,dy=40,dz=12"
    F(
        "ronde_vient",  # by the end where nobody stands, if there is one
        put("k", 1),
        put("kp", 0),
        f"execute store result score {n('ks')} run random value 0..1",
        f"execute if entity {also(alive, end_of(west))} run {put('ks', 1)}",
        f"execute if entity {also(alive, end_of(east))} run {put('ks', 0)}",
        f"execute if score {n('ks')} matches 0 positioned {cx + west} {FL + 1} {TZ + 0.5} run {inspector(-90)}",
        f"execute if score {n('ks')} matches 1 positioned {cx + east} {FL + 1} {TZ + 0.5} run {inspector(90)}",
        f"execute at {ctrl} run " + near(ours("os"), 1.5, 0.8),
    )
    F(
        "ronde_marche",  # as him
        f"scoreboard players remove {n('kt')} 1",
        f"scoreboard players operation #q mj_n = {n('kt')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        f"execute as {also(free, 'distance=..9')} at @s run {call('ronde_voit')}",
        f"execute if score {n('kp')} matches 2 run " + monstres.asks("controleur", None),
        f"execute if score {n('kp')} matches 2.. run scoreboard players remove {n('kp')} 1",
        f"execute if score {n('kp')} matches 2.. run return 0",
        "execute if score #q mj_n matches 0 run " + near("block.wood.step", 1.6, 0.5),
        "execute if score #q mj_n matches 10 run " + near("block.wood.step", 1.6, 0.6),
        # he hums what the children sing
        *[
            f"execute if score {n('mus')} matches {12 * k} run "
            + near("block.note_block.flute", 0.7, pitch(tone))
            for k, tone in enumerate(TUNE)
            if tone is not None
        ],
        f"scoreboard players add {n('mus')} 1",
        f"execute if score {n('mus')} matches {12 * len(TUNE)}.. run {put('mus', 0)}",
        f"execute if score {n('ks')} matches 0 run tp @s ~.15 ~ ~ -90 0",
        f"execute if score {n('ks')} matches 1 run tp @s ~-.15 ~ ~ 90 0",
        f"execute if score {n('ks')} matches 0 if entity @s[x={cx + east},y=60,z={TZ - 5},dx=20,dy=40,dz=10] run {call('ronde_finie')}",
        f"execute if score {n('ks')} matches 1 if entity @s[x={cx + west - 20},y=60,z={TZ - 5},dx=20,dy=40,dz=10] run {call('ronde_finie')}",
    )
    F(
        "ronde_voit",  # as each player near him
        "scoreboard players set #vue mj_n 0",
        "execute if score @s mj_km_lampe matches 1 run scoreboard players set #vue mj_n 1",
        f"execute unless predicate {NS}:km_accroupi run scoreboard players set #vue mj_n 1",
        f"execute if entity @s[{aisle}] run scoreboard players set #vue mj_n 1",
        # hidden, and he stops there all the same: do not move
        f"execute if score #vue mj_n matches 0 if entity {also(ctrl, 'distance=..4')} {moves} run scoreboard players set #vue mj_n 1",
        f"execute if score #vue mj_n matches 0 if score {n('kp')} matches 0 if entity {also(ctrl, 'distance=..3.6')} run return run {call('ronde_flaire')}",
        "execute if score #vue mj_n matches 0 run return 0",
        f"execute if entity {also(ctrl, 'distance=..2.4')} run return run {call('attrape')}",
        # before him only, and not through the wall of a car
        f"execute at {ctrl} positioned ^ ^ ^3.6 if entity @s[distance=..3.7] run {call('attrape')}",
    )
    F(
        "ronde_flaire",
        put("kp", 46),
        f"execute as {ctrl} run " + monstres.asks("controleur", "flaire"),
        "tag @s add mj_km_moi",
        f"execute as {ctrl} at @s facing entity @a[tag=mj_km_moi,limit=1] feet run rotate @s ~ 0",
        "tag @s remove mj_km_moi",
        f"execute at {ctrl} run " + near(ours("haleine"), 1, 0.65),
        alone("murmure2"),
    )
    F(
        "ronde_finie",
        gone("@e[tag=mj_km_ctrl]"),
        near("block.iron_door.close", 1.2, 0.5),
        put("k", 0),
        f"execute store result score {n('kt')} run random value 420..620",
    )
    F(
        "renvoie",  # caught by him: back to a seat at the far end, behind his back
        f"execute if score {n('ks')} matches 0 run tp @s {cx + 16.5} {FL + 1} {TZ + 0.5} -90 0",
        f"execute if score {n('ks')} matches 1 run tp @s {cx + 68.5} {FL + 1} {TZ + 0.5} 90 0",
        "effect give @s blindness 3 0 true",
        "playsound block.iron_door.close master @s ~ ~ ~ 1 0.5",
        *title("@s", "", "il t'a remis à ta place", RED, 40),
    )

    # ------------------------------------------------------------------ 4. the headlights
    beam = lambda c: f"setblock {at_(c)} light[level=13]"
    dark = [*lamps(g["heads"], False), *[f"setblock {at_(c)} air" for c in rails]]
    off = lambda c: age(c, *dark, sound(here, "block.copper_bulb.turn_off", 1, 0.6))
    on = lambda c, k: age(
        c, *lamps(g["heads"], True), beam(rails[k]), sound(here, "block.copper_bulb.turn_on", 1, 0.7)
    )
    F(
        "acte_4",
        put("e", 4),
        put("c", 0),
        gone("@e[tag=mj_km_ctrl]"),
        gone("@e[tag=mj_km_fille]"),
        near("block.lever.click", 1, 0.7),
    )
    F(
        "scene_4",
        *on(10, 0),
        *age(10, girl(-5.5, Y + 1, TZ + 0.5, -90, 400)),
        *age(24, sound(here, "entity.enderman.stare", 0.4, 0.5)),
        *off(70),
        *age(78, girl(1.5, Y + 1, TZ + 0.5, -90, 400)),
        *on(86, 1),
        *off(118),
        *age(122, girl(6.5, Y + 1.4, TZ + 0.5, -90, 400)),
        *on(130, 2),
        *off(150),
        # against the glass
        *age(170, girl(9.3, FL + 1.1, TZ - 0.6, -90, 400)),
        *on(174, 2),
        *age(174, sound(here, ours("archet"))),
        *age(180, at(alive, "eclair")),
        *off(188),
        *age(188, gone("@e[tag=mj_km_fille]")),
        *on(230, 0),
        *age(300, call("acte_5")),
    )

    # ------------------------------------------------------------------ 5. out of the train
    F(
        "acte_5",
        put("e", 5),
        put("c", 0),
        *[line for c in g["exits"] for line in iron(c, "south", True)],
        sound(here, "block.iron_door.open", 1, 0.5),
        girl(-9.5, Y + 1, 87.5, -70, 12000),
        tell(
            here,
            {"text": "Les portes se sont ouvertes toutes seules. ", "color": "white"},
            {"text": "Dehors, quelqu'un rit.", "color": GREY},
        ),
    )
    F(
        "scene_5",
        *age(30, sound(alive, ours("rire1"), 0.8, 1, "^ ^ ^14")),
        *age(400, sound(alive, ours("rire1"), 0.8, 1, "^ ^ ^14")),
        *age(800, put("c", 100)),
        # she does not wait
        f"execute as @e[type=item_display,tag=mj_km_fille] at @s if entity {also(alive, 'distance=..13')} run scoreboard players set @s mj_km_attend 1",
        f"execute if entity {also(alive, zone(-24, 66, -12, 100))} run {call('acte_6')}",
    )

    # ------------------------------------------------------------------ 6. the path
    def gather(ahead, late):
        """Brings the last ones beside the first, once those waited long enough."""
        return [
            "tag @a remove mj_km_tete",
            f"tag {also(alive, 'tag=!mj_km_prise', ahead, 'limit=1')} add mj_km_tete",
            f"execute if entity @a[tag=mj_km_tete] as {also(alive, 'tag=!mj_km_prise', late)} at @s run {call('ramene')}",
            "tag @a remove mj_km_tete",
        ]

    F(
        "ramene",
        "effect give @s blindness 2 0 true",
        "tp @s @a[tag=mj_km_tete,limit=1]",
        "playsound block.creaking_heart.spawn master @s ~ ~ ~ 1 0.6",
        *title("@s", "", "la forêt t'a rapproché des autres", PALE, 20),
    )
    wait = (
        lambda ahead, late, then: [  # the first one passed: the others have a moment, unless they are all there
            f"execute if entity {also(alive, 'tag=!mj_km_prise', ahead)} run scoreboard players add {n('passe')} 1",
            f"execute if score {n('passe')} matches 1.. unless entity {also(alive, 'tag=!mj_km_prise', late)} run {put('passe', LATE)}",
            f"execute if score {n('passe')} matches {LATE}.. run {call(then)}",
        ]
    )
    F(
        "acte_6",
        put("e", 6),
        put("c", 0),
        put("passe", 0),
        gone("@e[type=item_display,tag=mj_km_fille]"),
        *title(here, "la forêt", "chapitre 2", PALE, 70),
        sound(here, "entity.creaking.ambient", 1, 0.5),
        sound(here, "ambient.cave", 1, 0.6),
    )
    F(
        "ferme_retour",  # nobody goes back to the train
        *gather(zone(-90, -112, -26, 86), zone(-25, 40, 90, 112)),
        shut(hedges["back"]),
        put("clos", 1),
        sound(alive, "block.azalea_leaves.place", 1, 0.5),
        sound(alive, "block.wood.break", 1, 0.5, "^ ^ ^-6"),
        says(here, "Une voix d'enfant", "Vous êtes venus nombreux."),
    )
    once = lambda k, where: (  # what happens when the first player comes to a place, only once
        f"execute if score {n('regle')} matches {k - 1} if entity {also(alive, where)} run {call(f'chemin_{k}')}"
    )
    F(
        "scene_6",
        f"execute if score {n('clos')} matches 0 run {call('attend_retour')}",
        once(1, zone(-40, 60, -24, 78)),
        once(2, zone(-49, 50, -42, 68)),
        once(3, zone(-70, 40, -52, 56)),
        f"execute if entity {also(alive, zone(-80, -20, -50, 38))} run {call('acte_7')}",
    )
    F("attend_retour", *wait(zone(-90, -112, -26, 86), zone(-25, 40, 90, 112), "ferme_retour"))
    F(
        "chemin_1",
        put("regle", 1),
        sound(alive, "block.wood.break", 1, 0.5, "^4 ^ ^-5"),
        girl(-46, Y + 1, 60.5, -60, 70),
    )
    drop = "@e[type=item_display,tag=mj_km_first,limit=1,sort=nearest,x={},y={},z={}]".format(
        cx - 45.5, Y + 6, 61.5
    )
    F(
        "chemin_2",  # it falls before their eyes and stays there, at the end of its chain
        put("regle", 2),
        f"execute as {drop} at @s run tp @s ~ ~-4 ~",
        f"execute as {drop} at @s run {call('retourne')}",
        sound(alive, "block.chain.break", 1, 0.5),
        sound(alive, ours("archet")),
        sound(alive, "block.chain.place", 1, 0.5),
    )
    F(
        "chemin_3",
        put("regle", 3),
        at(alive, "voix"),
        sound(alive, ours("rire2"), 0.7),
    )
    F(
        "lettre",  # as the interaction of a letter
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        "tag @a remove mj_km_moi",
        *[
            f"execute if entity @s[tag=mj_km_l{k}] run {call(f'lettre_{k}')}"
            for k in range(1, len(g["letters"]) + 1)
        ],
        "kill @s",
    )
    for k, text in enumerate(
        (
            read(
                "« Maman, j'ai trouvé une amie dans la forêt. Elle sait compter jusqu'à nous tous. » Kiyo, 9 ans."
            ),
            read(
                "Un carnet de camp, 1951 : « On était six autour du feu. J'ai servi sept bols. Personne n'a rien dit. »"
            ),
            [
                *read("Les tombes n'ont pas de nom, seulement un nombre. La dernière est fraîche. Dessus : "),
                {"score": {"name": f"#{i}_joue", "objective": "mj_n"}, "color": RED, "bold": True},
                {"text": ".", "color": "white"},
            ],
        ),
        1,
    ):
        F(f"lettre_{k}", f"kill @e[type=item_display,tag=mj_km_l{k}]", *clue(text))

    # ------------------------------------------------------------------ 7. the path that repeats itself
    statues = "@e[tag=mj_km_statue]"
    F(
        "acte_7",
        put("e", 7),
        put("c", 0),
        put("noir", 0),
        put("aide", 0),
        f"execute if score {n('clos')} matches 0 run {call('ferme_retour')}",
    )
    F(
        "scene_7",
        f"tag {also(alive, zone(-90, -120, -40, 28))} add mj_km_dedans",
        f"execute if score {n('boucle')} matches 0 if entity {also(alive, zone(-80, -120, -50, 8))} run {call('passage')}",
        f"execute if score {n('boucle')} matches 1 if entity {also(alive, zone(-80, -120, -50, -36))} run {call('passage')}",
        f"execute if entity {also(alive, zone(-90, -125, -50, -80))} run {call('tourne')}",
        f"execute if entity {also(alive, 'tag=mj_km_dedans', zone(-90, 38, -50, 60))} run {call('recule')}",
        f"execute if score {n('gok')} matches 0 if score {n('boucle')} matches 1.. run {call('aide_gardiens')}",
        # not one lamp: the way shows itself, once the guardians look where they should
        f"execute store result score #lampes mj_n if entity {also(alive, 'scores={mj_km_lampe=1}')}",
        f"execute if score #lampes mj_n matches 1.. run {put('noir', 0)}",
        f"execute if score #lampes mj_n matches 0 if score {n('gok')} matches 1 run {call('attend_noir')}",
        f"execute if score {n('noir')} matches {DARK}.. run {call('acte_8')}",
    )
    F(
        "tourne",  # the end of the third turn is the end of the second: nobody sees the difference
        gone("@e[type=item_display,tag=mj_km_fille]"),
        f"execute as {also(alive, zone(-90, -125, -20, -16))} at @s run tp @s ~ ~ ~{PERIOD}",
        *gather(zone(-90, -90, -20, 30), zone(-90, 31, -20, 90)),
        call("passage"),
    )
    F(
        "recule",  # the same for who turns back
        gone("@e[type=item_display,tag=mj_km_fille]"),
        f"execute as {also(alive, 'tag=mj_km_dedans', zone(-90, -28, -20, 60))} at @s run tp @s ~ ~ ~-{PERIOD}",
    )
    F(
        "attend_noir",
        f"scoreboard players add {n('noir')} 1",
        f"execute if score {n('noir')} matches 12 run stopsound {here} ambient",
        *[
            f"execute if score {n('noir')} matches {k} run "
            + sound(alive, "entity.warden.heartbeat", 0.8, 0.8)
            for k in (25, 45, 62, 76, 88)
        ],
        f"execute if score {n('noir')} matches 60 run " + sound(alive, ours("haleine"), 1, 0.7, "^ ^1.5 ^-1"),
    )
    F(
        "passage",  # once more by the same place; something changed
        f"scoreboard players add {n('boucle')} 1",
        f"execute if score {n('gok')} matches 1 run return run {call('apres')}",
        *[f"execute if score {n('boucle')} matches {k} run {call(f'passage_{k}')}" for k in range(1, 6)],
        call("vers"),
    )
    F(
        "passage_1",  # they all look where you come from
        *[put(f"gar{j}", 1) for j in range(4)],
        call("pose_gardiens"),
        sound(alive, "block.wood.break", 0.8, 0.5, "^-5 ^ ^-6"),
        notice(
            here,
            "but",
            {"text": "Sur le muret, quatre gardiens de pierre se sont tournés vers vous. ", "color": "white"},
            {"text": "Ils pivotent quand on les touche.", "color": GOLD},
        ),
    )
    F(
        "passage_2",
        sound(alive, ours("rire2"), 0.7),
        *title(here, "", "vous êtes déjà passés ici", PALE, 40),
        at(alive, "voix"),
        at(also(alive, "sort=random", "limit=1"), "bondit"),
    )
    F(
        "passage_3",  # they have your faces, and your bodies
        gone(statues),
        *[
            f"execute positioned {x} {y} {z} run summon mannequin ~ ~ ~ "
            + body(["mj_km_statue", f"mj_km_s{j}"], "statue", 0.55, -90)
            for j, (x, y, z) in guardians
        ],
        *[
            f"execute as {also(alive, 'sort=random', 'limit=1')} run {call('portrait')} {{j:{j}}}"
            for j in range(4)
        ],
        call("pose_gardiens"),
        sound(alive, "block.stone.place", 1, 0.5),
    )
    F(
        "portrait",
        "tag @s add mj_km_moi",
        "item replace entity @s weapon.offhand with player_head",
        'item modify entity @s weapon.offhand {function:"minecraft:fill_player_head",entity:"this"}',
        "$execute as @e[type=mannequin,tag=mj_km_s$(j)] run data modify entity @s profile set from entity "
        "@a[tag=mj_km_moi,limit=1] "
        'equipment.offhand.components."minecraft:profile"',
        "item replace entity @s weapon.offhand with air",
        "tag @s remove mj_km_moi",
    )
    F(
        "passage_4",  # stone again
        gone(statues),
        *[
            f"execute positioned {x} {y} {z} run summon item_display ~ ~ ~ "
            + figure(["mj_km_statue", f"mj_km_s{j}"], "jizo", 1.05, -90)
            for j, (x, y, z) in guardians
        ],
        call("pose_gardiens"),
        sound(alive, "block.stone.place", 1, 0.6),
    )
    F(
        "passage_5",
        at(also(alive, "sort=random", "limit=1"), "derriere"),
        sound(alive, "entity.creaking.activate", 1, 0.5, "^ ^ ^-7"),
    )
    F(
        "gardiens_ok",  # nobody on the ledge any more, but her
        put("gok", 1),
        put("apres", 0),
        put("noir", 0),
        "kill @e[type=interaction,tag=mj_km_gardien]",
        gone(statues),
        sound(alive, "block.stone.break", 1, 0.5),
        *[
            f"execute positioned {x} {y} {z} run summon item_display ~ ~ ~ "
            + creature(["mj_km_seule"], "fille", 0.9, -90)
            for x, y, z in g["ledge"]
        ],
        says(here, "Une voix d'enfant", "La lumière ment."),
        notice(
            here,
            "indice",
            {"text": "Le carnet du conducteur : ", "color": GREY},
            {"text": "« quand le chemin se répète, éteins ta lumière ».", "color": BLUE, "italic": True},
        ),
    )
    F(
        "apres",  # the turns that follow: first she comes nearer, then it is said plainly
        f"scoreboard players add {n('apres')} 1",
        *[f"execute if score {n('apres')} matches {k} run {call(f'apres_{k}')}" for k in (1, 2)],
        f"execute if score {n('apres')} matches 3.. run {call('apres_3')}",
    )
    F(
        "apres_1",  # she is behind
        gone("@e[type=item_display,tag=mj_km_seule]"),
        at(also(alive, "sort=random", "limit=1"), "eclair"),
        sound(alive, "entity.creaking.activate", 1, 0.5, "^ ^ ^-7"),
    )
    plain = lambda text: notice(here, "foret", {"text": text, "color": BLUE})
    F(
        "apres_2",
        plain("Les feux bleus ne se montrent que dans le noir. Éteignez vos lampes."),
        at(alive, "voix"),
    )
    F(
        "apres_3",
        plain("Éteignez toutes les lampes, sans exception, et attendez cinq secondes dans le noir."),
        sound(alive, "entity.warden.nearby_closest", 1, 0.7),
    )

    # ------------------------------------------------------------------ 8. the blue fires
    F(
        "bifurque",  # everybody in the second turn, the only one whose side way leads on
        f"execute as {also(alive, zone(-90, -125, -56, -52))} at @s run tp @s ~ ~ ~{PERIOD}",
        f"execute as {also(alive, zone(-90, 12, -40, 90))} at @s run tp @s ~ ~ ~-{PERIOD}",
    )
    F(
        "acte_8",
        put("e", 8),
        put("c", 0),
        put("passe", 0),
        gone("@e[type=item_display,tag=mj_km_fille]"),
        f"execute as {also(alive, zone(-90, -125, -40, -43))} at @s run tp @s ~ ~ ~{PERIOD}",
        f"execute as {also(alive, zone(-90, 3, -20, 90))} at @s run tp @s ~ ~ ~-{PERIOD}",
        opened(hedges["way"]),
        shut(hedges["behind"]),
        call("cloches_pose"),
        *[
            line
            for x, y, z in fires
            for line in (
                f"fill {x} {y} {z} {x} {y} {z} light[level=8] replace air",
                f'summon block_display {x + 0.1} {y - 0.6:.1f} {z + 0.1} {{Tags:["mj_km_ent","mj_km_feu"],'
                'brightness:{sky:15,block:15},block_state:{Name:"minecraft:soul_fire"},'
                "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
                "scale:[.8f,.8f,.8f]}}",
            )
        ],
        sound(alive, "block.soul_sand.place", 1, 0.5),
        sound(alive, "block.bell.resonate", 0.7, 0.6),
        notice(
            here,
            "but",
            {"text": "Des feux bleus s'allument sur le côté du chemin. ", "color": BLUE},
            {"text": "Gardez vos lampes éteintes.", "color": GREY},
        ),
    )
    F(
        "rallume",  # a lamp drives them away
        put("e", 7),
        put("noir", 0),
        put("passe", 0),
        shut(hedges["way"]),
        *[f"fill {at_(c)} {at_(c)} air replace light" for c in fires],
        "kill @e[type=block_display,tag=mj_km_feu]",
        "kill @e[tag=mj_km_carillon]",
        put("cl", 0),
        sound(alive, "block.fire.extinguish", 0.8, 0.6),
        tell(here, {"text": "La lumière a chassé les feux.", "color": GREY}),
    )
    F(
        "scene_8",
        call("bifurque"),
        "execute at @e[type=block_display,tag=mj_km_feu] run particle soul_fire_flame ~.4 ~.6 ~.4 0.2 0.3 0.2 0.01 1",
        f"execute store result score #lampes mj_n if entity {also(alive, 'scores={mj_km_lampe=1}')}",
        f"execute if score #lampes mj_n matches 1.. unless entity {also(alive, zone(-57, -50, 0, 0))} run return run {call('rallume')}",
        call("cloches"),
        *wait(zone(-18, -60, 70, 30), zone(-90, -125, -19, 90), "acte_9"),
    )

    # ------------------------------------------------------------------ 9. the glade
    ax, ay, az = g["altar"]
    hx, hy, hz = g["hollow"]
    spots = lambda tag, found: [
        f'summon marker {x + 0.5} {y} {z + 0.5} {{Tags:["mj_km_ent","{tag}"]}}' for x, y, z in found
    ]
    F(
        "acte_9",
        *gather(zone(-18, -60, 70, 30), zone(-90, -125, -19, 90)),
        put("e", 9),
        put("c", 0),
        put("passe", 0),
        put("regle", 0),
        put("h", 0),
        put("ht", 500),
        put("aide", 0),
        put("feu", 0),
        shut(hedges["behind"]),
        "kill @e[tag=mj_km_carillon]",
        call("steles_pose"),
        "kill @e[type=block_display,tag=mj_km_feu]",
        *[f"fill {at_(c)} {at_(c)} air replace light" for c in fires],
        *spots("mj_km_lieu", g["comes"]),
        *spots("mj_km_cache", g["lost"]),
        f"scoreboard players operation #n mj_n = {n('but')}",
        f"execute as @e[type=marker,tag=mj_km_cache,sort=random,limit=1] at @s run {call('cache_un')}",
        "kill @e[type=marker,tag=mj_km_cache]",
        *title(here, "la clairière", "écoutez : elles pleurent", PALE, 60),
        notice(
            here,
            "but",
            {"text": "Des poupées pleurent entre les arbres. ", "color": "white"},
            {"text": "Autour de l'autel, huit pierres attendent la leur.", "color": GOLD},
        ),
    )
    F(
        "cache_un",
        call("choisit"),
        call("pose_poupee"),
        "kill @s",
        "scoreboard players remove #n mj_n 1",
        f"execute if score #n mj_n matches 1.. as @e[type=marker,tag=mj_km_cache,sort=random,limit=1] at @s run {call('cache_un')}",
    )
    F(
        "pose_poupee",  # one of the lost dolls, here
        "execute positioned ~ ~.45 ~ run " + display(["mj_km_perdue", "mj_km_neuve"], "kokeshi", 0.75, 3),
        "scoreboard players operation @e[type=item_display,tag=mj_km_neuve] mj_km_id = #poupee mj_n",
        "tag @e[type=item_display,tag=mj_km_neuve] remove mj_km_neuve",
    )
    F(
        "regles",  # at the altar, on a plate; it is the only help
        put("regle", 1),
        notice(
            here,
            "indice",
            {"text": "« Quand elle compte, elle a le dos tourné.\n", "color": "white", "italic": True},
            {
                "text": "Quand elle se retourne, ne bouge plus, et n'aie pas de lumière. »",
                "color": RED,
                "italic": True,
            },
            label=[{"text": "Gravé sur l'autel"}],
        ),
        sound(here, "item.book.page_turn", 1, 0.7),
    )
    F(
        "scene_9",
        f"execute if score {n('regle')} matches 0 positioned {ax + 0.5} {ay} {az + 2} if entity {also(alive, 'distance=..9')} run {call('regles')}",
        f"execute if score {n('regle')} matches 0 if score {n('c')} matches 300 run {call('regles')}",
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        f"execute if score #q mj_n matches 12 if score {n('feu')} matches 1 if entity {also(alive, 'tag=mj_km_porteur')} run {call('montre_stele')}",
        f"execute if score #q mj_n matches 7 as @e[type=item_display,tag=mj_km_perdue] at @s run {call('pleure')}",
        f"execute if score #q mj_n matches 0 run {call('compte_poupees')}",
        *[
            f"execute if score #q mj_n matches {k} as {free} at @s run {call('mains')}"
            for k in (2, 6, 10, 14, 18)
        ],
        call("elle"),
        call("aide_steles"),
        f"execute if score {n('panne')} matches 1.. run {call('panne')}",
        at("@e[type=item_display,tag=mj_km_devant]", "devant_part"),
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('serrure')}",
        call("juge"),
        f"execute if score {n('pose')} >= {n('but')} run {call('acte_10')}",
    )
    F(
        "offre",  # each doll given back wakes something up
        *[
            f"execute if score {n('pose')} matches {k} run return run {call(name)}"
            for k, name in enumerate(
                (
                    "offre_rire",
                    "offre_noir",
                    "offre_elle",
                    "offre_bond",
                    "offre_ombre",
                    "offre_noir",
                    "offre_bond",
                ),
                1,
            )  # fmt: skip
        ],
    )
    hanging = "@e[type=item_display,tag=mj_km_glade]"
    F(
        "offre_rire",  # those of the branches come down a little, and look
        f"execute as {hanging} at @s run tp @s ~ ~-1 ~",
        at(hanging, "retourne"),
        f"execute at {hanging} run " + near("block.chain.break", 1.2, 0.6),
        sound(alive, ours("rire2")),
    )
    F(
        "offre_noir",  # not one lamp answers, for some seconds
        put("panne", 220),
        f"execute if score {n('h')} matches 0 if score {n('ht')} matches ..259 run {put('ht', 260)}",
        *title(alive, "", "les lampes s'éteignent", RED, 40),
        sound(alive, "block.copper_bulb.turn_off", 1, 0.5),
        sound(alive, ours("montee"), 0.7, 0.8),
    )
    F(
        "panne",
        f"scoreboard players remove {n('panne')} 1",
        f"execute if score {n('panne')} matches 140 run " + sound(alive, ours("foule")),
        f"execute if score {n('panne')} matches 60 run "
        + sound(alive, ours("haleine"), 1, 0.7, "^ ^1.5 ^-1"),
        f"execute if score {n('panne')} matches 14 run " + at(free, "devant"),
        f"execute if score {n('panne')} matches 0 run " + sound(alive, "block.copper_bulb.turn_on", 1, 0.6),
        f"execute if score {n('panne')} matches 0 run " + at(free, "crie_devant"),
    )
    F(
        "devant",  # when the lamps come back, she is there
        f"execute rotated ~ 0 positioned ^ ^ ^2.4 if block ~ ~ ~ #{NS}:km_vide if block ~ ~1 ~ #{NS}:km_vide run summon item_display ~ ~ ~ "
        + creature(["mj_km_devant"], "fille", 1.2),
        "scoreboard players set @e[type=item_display,tag=mj_km_devant] mj_km_attend 42",
        at("@e[type=item_display,tag=mj_km_devant]", "retourne"),
    )
    F("crie_devant", alone("cri1", 0.9, 1.1), alone("archet"))
    F(
        "devant_part",
        "scoreboard players remove @s mj_km_attend 1",
        f"execute if score @s mj_km_attend matches ..0 run function {NS}:efface",
    )
    F(
        "offre_elle",  # she comes back at once
        f"execute if score {n('h')} matches 0 run {put('ht', 45)}",
        sound(alive, ours("cri_loin"), 1, 0.9),
    )
    F("offre_bond", at(also(free, "sort=random", "limit=1"), "bondit"))
    F("offre_ombre", at(alive, "eclair_ombre"))
    F(
        "pleure",
        "execute store result score #alea mj_n run random value 1..4",
        f"execute if score #alea mj_n matches 1 if score {n('h')} matches 0..1 run playsound {ours('pleurs1')} neutral {here} ~ ~ ~ 1.5 1.1",
        f"execute if score #alea mj_n matches 2 if score {n('h')} matches 0..1 run playsound {ours('pleurs2')} neutral {here} ~ ~ ~ 1.5 1",
    )
    F(
        "mains",
        "execute if entity @s[tag=!mj_km_porteur] as @e[type=item_display,tag=mj_km_perdue,distance=..1.7,limit=1]"
        f" run {call('trouvee')}",
    )
    F(
        "trouvee",
        "scoreboard players operation #poupee mj_n = @s mj_km_id",
        f"execute as {also(free, 'sort=nearest', 'limit=1')} at @s run {call('ramasse')}",
        "kill @s",
    )
    F(
        "ramasse",
        "tag @s add mj_km_porteur",
        "scoreboard players operation @s mj_km_poupee = #poupee mj_n",
        f'item replace entity @s hotbar.4 with paper[item_model="{NS}:npc/kokeshi",custom_name={{text:"Poupée",'
        f'color:"{GOLD}",italic:false}},custom_data={{mj:"kokeshi"}},max_stack_size=1]',
        f"attribute @s movement_speed modifier add {NS}:km_poids -0.12 add_multiplied_total",
        "playsound entity.baby_wolf.whine master @s ~ ~ ~ 1 0.6",
        *title("@s", "", "elle serre ta main", GOLD, 40),
        call("decrit"),
        tell(here, who, {"text": " porte une poupée.", "color": GREY}),
    )
    F(
        "lache",  # it stays where its bearer was caught
        "execute unless entity @s[tag=mj_km_porteur] run return 0",
        "tag @s remove mj_km_porteur",
        f"clear @s {DOLL}",
        f"attribute @s movement_speed modifier remove {NS}:km_poids",
        "scoreboard players operation #poupee mj_n = @s mj_km_poupee",
        call("pose_poupee"),
    )
    F(
        "rend",
        "tag @s remove mj_km_porteur",
        f"clear @s {DOLL}",
        f"attribute @s movement_speed modifier remove {NS}:km_poids",
        f"scoreboard players add {n('pose')} 1",
        sound(here, "block.bell.use", 0.8, 0.5),
        f"execute if score {n('pose')} < {n('but')} run {call('offre')}",
    )
    # Who counts: 0 away, 1 comes, 2 counts, 3 looks, 4 runs at somebody, 5 breathes in a face
    F(
        "elle",
        f"execute if score {n('h')} matches 0 run return run {call('attend')}",
        f"execute unless entity {she} run return run {call('eloigne')}",
        f"execute if score {n('h')} matches 1 as {she} at @s run return run {call('approche')}",
        f"execute if score {n('h')} matches 2 as {she} at @s run return run {call('compte')}",
        f"execute if score {n('h')} matches 3 as {she} at @s run return run {call('regarde_tous')}",
        f"execute if score {n('h')} matches 4 as {she} at @s run return run {call('fond')}",
        f"execute if score {n('h')} matches 5 as {she} at @s run return run {call('respire')}",
    )
    F(
        "attend",
        f"scoreboard players remove {n('ht')} 1",
        f"execute if score {n('ht')} matches 40 run " + sound(alive, "block.bell.use", 0.5, 0.5),
        f"execute if score {n('ht')} matches ..0 if entity {free} run {call('revient')}",
    )
    counter = lambda size: creature(["mj_km_elle", "mj_km_chasseur"], "compteuse", size)
    F(
        "revient",
        f"execute at {free} run tag @e[type=marker,tag=mj_km_lieu,distance=..17] add mj_km_pres",
        f"execute as @e[type=marker,tag=mj_km_lieu,tag=!mj_km_pres,sort=random,limit=1] at @s run summon item_display ~ ~ ~ {counter(1)}",
        "tag @e[type=marker,tag=mj_km_pres] remove mj_km_pres",
        f"execute unless entity {she} run return run {put('ht', 40)}",
        put("h", 1),
        put("ht", 0),
        "tag @a remove mj_km_proie",
        # those who carry a doll first
        f"execute at {she} run tag {also(free, 'tag=mj_km_porteur', 'sort=nearest', 'limit=1')} add mj_km_proie",
        f"execute unless entity @a[tag=mj_km_proie] at {she} run tag {also(free, 'sort=nearest', 'limit=1')} add mj_km_proie",
        f"execute at {she} run " + near("entity.creaking.activate", 2, 0.5),
    )
    toward = lambda speed: f"execute facing entity {prey} feet rotated ~ 0 run tp @s ^ ^ ^{speed} ~ 0"
    lost_ = f"execute unless entity {also(free, 'tag=mj_km_proie')} run return run {call('eloigne')}"
    F(
        "approche",
        lost_,
        f"scoreboard players add {n('ht')} 1",
        toward(0.17),
        f"scoreboard players operation #q mj_n = {n('ht')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 0 run " + near("block.mangrove_roots.step", 1.2, 0.6),
        "execute if score #q mj_n matches 10 run " + near("block.hanging_roots.step", 1.2, 0.6),
        f"execute if entity {also(alive, 'tag=mj_km_proie', 'distance=..9')} run return run {call('commence')}",
        f"execute if score {n('ht')} matches 260.. run {call('commence')}",
    )
    F(
        "commence",  # up to one more than there are players
        put("h", 2),
        put("ht", 0),
        put("nb", 0),
        put("rythme", 24),
        f"execute store result score {n('jusque')} if entity {alive}",
        f"scoreboard players add {n('jusque')} 1",
        f"execute if score {n('jusque')} matches ..2 run {put('jusque', 3)}",
        f"execute if score {n('jusque')} matches {len(NUMBERS) + 1}.. run {put('jusque', len(NUMBERS))}",
        f"execute facing entity {prey} feet run rotate @s ~180 0",
        monstres.asks("compteuse", "compte"),
        sound(alive, "entity.warden.sniff", 0.7, 0.6),
    )
    F(
        "compte",
        f"scoreboard players add {n('ht')} 1",
        f"execute if score {n('ht')} < {n('rythme')} run return 0",
        put("ht", 0),
        f"execute store result score {n('rythme')} run random value 9..22",
        f"execute if score {n('nb')} >= {n('jusque')} run return run {call('se_tourne')}",
        f"scoreboard players add {n('nb')} 1",
        *[
            f"execute if score {n('nb')} matches {k} run {call(f'chiffre_{k}')}"
            for k in range(1, len(NUMBERS) + 1)
        ],
    )
    for k, word in enumerate(NUMBERS, 1):
        F(
            f"chiffre_{k}",
            f"title {alive} times 0 16 6",
            f"title {alive} subtitle " + SNBT({"text": word + "...", "color": PALE, "italic": True}),
            f'title {alive} title ""',
            near("entity.vex.ambient", 1.6, round(0.5 + 0.04 * k, 2)),
            sound(alive, "block.note_block.basedrum", 0.9, round(0.5 + 0.05 * k, 2)),
        )
    F(
        "se_tourne",
        put("h", 3),
        put("ht", 0),
        monstres.asks("compteuse", "guette"),
        f"execute facing entity {also(free, 'sort=nearest', 'limit=1')} feet run rotate @s ~ 0",
        f"title {alive} times 0 {STOP + 8} 10",
        f"title {alive} subtitle " + SNBT({"text": "ne bouge plus", "color": RED, "bold": True}),
        f'title {alive} title ""',
        near("entity.creaking.freeze", 2, 0.5),
        sound(alive, ours("archet"), 0.6, 0.8),
    )
    F(
        "regarde_tous",
        f"scoreboard players add {n('ht')} 1",
        f"execute if score {n('ht')} matches {STOP}.. as {also(free, f'distance=..{SEES}')} at @s run {call('regarde_un')}",
        f"execute unless score {n('h')} matches 3 run return 0",
        f"scoreboard players operation #q mj_n = {n('ht')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        # her head goes from one to the other
        f"execute if score #q mj_n matches 0 facing entity {also(free, 'sort=random', 'limit=1')} feet run rotate @s ~ 0",
        "execute if score #q mj_n matches 0 run " + near("entity.creaking.twitch", 1.6, 0.6),
        f"execute if score {n('ht')} matches 90.. run {call('se_penche')}",
    )
    F(
        "regarde_un",  # as each player in her sight
        f"execute unless score {n('h')} matches 3..5 run return 0",
        f"execute if score @s mj_km_lampe matches 1 run return run {call('vu')}",
        f"execute if predicate {NS}:km_bouge run {call('vu')}",
    )
    F(
        "vu",
        f"execute if score {n('h')} matches 4 run return 0",
        "tag @a remove mj_km_proie",
        "tag @s add mj_km_proie",
        put("h", 4),
        put("ht", 0),
        f"execute as {she} run " + monstres.asks("compteuse", None),
        "playsound entity.elder_guardian.curse master @s ~ ~ ~ 1 0.8",
        f"execute at {she} run " + near(ours("cri2"), 2),
    )
    F(
        "fond",
        lost_,
        f"scoreboard players add {n('ht')} 1",
        toward(0.75),
        f"execute at @s as {also(free, 'tag=mj_km_proie', 'distance=..1.6')} at @s run return run {call('par_elle')}",
        f"execute if score {n('ht')} matches 100.. run {call('eloigne')}",
    )
    F("par_elle", call("attrape"), call("eloigne"))
    F(
        "se_penche",  # nobody moved: she comes to look closer
        put("h", 5),
        put("ht", 0),
        monstres.asks("compteuse", "souffle"),
        "tag @a remove mj_km_proie",
        f"tag {also(free, f'distance=..{SEES}', 'sort=random', 'limit=1')} add mj_km_proie",
        f"execute unless entity @a[tag=mj_km_proie] run return run {call('eloigne')}",
        f"execute at {prey} rotated ~ 0 positioned ^ ^ ^1.5 facing entity {prey} feet run tp @s ~ ~ ~ ~ 0",
        f"execute as {prey} at @s run playsound {ours('haleine')} master @s ~ ~ ~ 1 0.7",
        f"execute as {prey} at @s run playsound entity.warden.nearby_closest master @s ~ ~ ~ 1 0.7",
    )
    F(
        "respire",
        lost_,
        f"scoreboard players add {n('ht')} 1",
        f"execute if score {n('ht')} matches {STOP}.. as {also(free, 'tag=mj_km_proie')} at @s run {call('regarde_un')}",
        f"execute if score {n('h')} matches 5 if score {n('ht')} matches 45.. run {call('eloigne')}",
    )
    F(
        "eloigne",
        f"execute at {she} run particle smoke ~ ~1.3 ~ 0.4 1 0.4 0.01 50",
        f"execute at {she} run " + near("entity.creaking.death", 1, 0.6),
        gone("@e[type=item_display,tag=mj_km_elle]"),
        "tag @a remove mj_km_proie",
        put("h", 0),
        f"execute store result score {n('ht')} run random value 200..340",
        f"scoreboard players operation #q mj_n = {n('pose')}",
        "scoreboard players operation #q mj_n *= #20 mj_n",
        f"scoreboard players operation {n('ht')} -= #q mj_n",
    )

    # ------------------------------------------------------------------ the puzzles, and the chapters that follow
    play = lambda found: [
        f"execute if score #alea mj_n matches {k} run return run playsound {what} master @s {where} {vol} {tone}"
        for k, (what, where, vol, tone) in enumerate(found, 1)
    ]
    shared = dict(
        **dict(
            F=F, n=n, call=call, put=put, at=at, also=also, alive=alive, free=free, here=here, ST=ST, NS=NS
        ),
        **dict(
            SNBT=SNBT, sound=sound, near=near, tell=tell, notice=notice, title=title, ours=ours, zone=zone
        ),
        **dict(clicked=clicked, figure=figure, display=display, opened=opened),
    )
    puzzles = enigmes.rules(g, SimpleNamespace(**shared))
    story = chapitres.rules(
        g,
        SimpleNamespace(
            **shared,
            **dict(
                says=says, age=age, creature=creature, fill=fill, gone=gone, alone=alone, wait=wait, play=play
            ),
            **dict(gather=gather, iron=iron, speaker=speaker, inspects=inspects, bar=bar, CLUES=CLUES),
            **dict(paysage=scenery, reopen=[opened(hedges["back"]), shut(hedges["way"]), *map(shut, blind)]),
            help_=puzzles.help_,
        ),
    )
    F(
        "ferme", *closing, *story.closes
    )  # everything that a game changes in the train, the forest and the village

    # ------------------------------------------------------------------ caught
    F(
        "attrape",
        "execute unless entity @s[tag=mj_km_vivant,tag=!mj_km_prise,scores={mj_km_choc=0}] run return 0",
        f"scoreboard players set @s mj_km_choc {SHOCK}",
        "scoreboard players add @s mj_pr_faute 1",  # for the achievements (profil.py)
        call("lache"),
        f"attribute @s movement_speed modifier add {NS}:km_choc -1 add_multiplied_total",
        f"attribute @s jump_strength modifier add {NS}:km_choc -1 add_multiplied_total",
        f"execute unless score {n('e')} matches 3 unless score {n('e')} matches 11 run {call('face_prise')}",
        f"execute if score {n('e')} matches 3 run {call('face_controleur_prise')}",
        f"execute if score {n('e')} matches 11 run {call('face_terrier_prise')}",
        alone("cri3", 1, 0.95),
        alone("choc"),
        alone("cri2", 0.8, 0.85),
        near(ours("cri1"), 2, 0.9),
        tell(here, who, {"text": " a disparu.", "color": RED}),
    )
    F(
        "choc",
        "scoreboard players remove @s mj_km_choc 1",
        "execute if score @s mj_km_choc matches 1.. run return 0",
        "scoreboard players set @s mj_km_flash 0",
        f"clear @s {MASK}",
        f"attribute @s movement_speed modifier remove {NS}:km_choc",
        f"attribute @s jump_strength modifier remove {NS}:km_choc",
        f"execute if score {n('e')} matches 3 run return run {call('renvoie')}",
        f"execute if score {n('e')} matches 11 run return run {call('niche')}",
        f"execute if score {n('e')} matches 15..16 run return run {call('reveille')}",
        f"execute if score {n('e')} matches 19 run return run {call('rattrape')}",
        call("cachot"),
    )
    kept = {f"{n('e')} matches {when_}": c for when_, c in story.prisons.items()}
    where_ = {"13..14": "dans la réserve aux murs blancs, à l'ouest de la rue", "17..18": "dans une cage de racines, au sud-est de l'arbre"}  # fmt: skip
    F(
        "cachot",  # in the dead tree, with those of before; in the storehouse; under the great tree
        "tag @s add mj_km_prise",
        f"execute if score {n('e')} matches ..12 run tp @s {hx + 0.5} {hy} {hz + 0.5} 0 0",
        *[f"execute if score {at__} run tp @s {at_(c['at'])} {c['yaw']} 0" for at__, c in kept.items()],
        "effect give @s blindness 3 0 true",
        "playsound block.mangrove_roots.break master @s ~ ~ ~ 1 0.5",
        *[
            f"execute if score {n('joue')} matches 2.. if score {n('e')} matches {scenes} run "
            + notice(
                here,
                "but",
                who,
                {"text": f" est {place_}. ", "color": "white"},
                {"text": "Restez devant pour ouvrir.", "color": GREY},
                short=[
                    {"text": f"Un voyageur est {place_}. ", "color": "white"},
                    {"text": "Restez devant pour ouvrir.", "color": GOLD},
                ],
            )
            for scenes, place_ in where_.items()
        ],
        f"execute if score {n('joue')} matches 2.. if score {n('e')} matches ..12 run "
        + notice(
            here,
            "but",
            who,
            {"text": " est dans l'arbre mort, au nord-est de la clairière. ", "color": "white"},
            {"text": "Restez devant ses racines pour les arracher.", "color": GREY},
            short=[
                {
                    "text": "Un voyageur est dans l'arbre mort, au nord-est de la clairière. ",
                    "color": "white",
                },
                {"text": "Restez devant ses racines pour les arracher.", "color": GOLD},
            ],
        ),
    )
    cell = g["niche"]
    F(
        "niche",  # the same, under the ground
        "tag @s add mj_km_prise",
        f"tp @s {at_(cell['at'])} 180 0",
        "effect give @s blindness 3 0 true",
        "playsound block.mangrove_roots.break master @s ~ ~ ~ 1 0.5",
        f"execute if score {n('joue')} matches 2.. run "
        + notice(
            here,
            "but",
            who,
            {"text": " a été emporté. ", "color": "white"},
            {"text": "Une niche fermée par des racines, au sud du terrier.", "color": GREY},
            short=[
                {"text": "Un voyageur a été emporté. ", "color": "white"},
                {"text": "Cherchez une niche fermée par des racines, au sud du terrier.", "color": GOLD},
            ],
        ),
    )
    F(
        "serrure",  # while somebody is in the tree, or in the niche
        f"execute if score {n('e')} matches 11 positioned {at_(cell['front'])} as {also(free, 'distance=..2.3', 'limit=1')} at @s run return run {call('force')}",
        *[
            f"execute if score {at__} positioned {at_(c['front'])} as {also(free, 'distance=..2.6', 'limit=1')} at @s run return run {call('force')}"
            for at__, c in kept.items()
        ],
        f"execute if score {n('e')} matches ..12 unless score {n('e')} matches 11 positioned {hx + 0.5} {hy} {hz + 5.2} as {also(free, 'distance=..2.6', 'limit=1')} at @s run return run {call('force')}",
        f"execute if score {n('verrou')} matches 1.. run scoreboard players remove {n('verrou')} 1",
    )
    F(
        "force",
        f"scoreboard players add {n('verrou')} 1",
        f"scoreboard players operation #q mj_n = {n('verrou')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 1 run " + near("block.mangrove_roots.break", 1, 0.6),
        bar({"text": "Tu forces le passage...", "color": GOLD}),
        f"execute if score {n('verrou')} matches {FREE}.. run {call('libere')}",
    )
    F(
        "libere",
        put("verrou", 0),
        *title(also(alive, "tag=mj_km_prise"), "libre", "et maintenant, sans bruit", GOLD, 40),
        f"execute if score {n('e')} matches 11 run tp {also(alive, 'tag=mj_km_prise')} {at_(cell['front'])} 180 0",
        f"execute if score {n('e')} matches ..12 unless score {n('e')} matches 11 run tp {also(alive, 'tag=mj_km_prise')} {hx + 0.5} {hy} {hz + 5.5} 0 0",
        *[
            f"execute if score {at__} run tp {also(alive, 'tag=mj_km_prise')} {at_(c['front'])} {c['yaw']} 0"
            for at__, c in kept.items()
        ],
        f"scoreboard players set {also(alive, 'tag=mj_km_prise')} mj_km_nuit 0",
        f"scoreboard players set {also(alive, 'tag=mj_km_prise')} mj_km_charge {chapitres.CHARGE}",
        f"execute at {also(alive, 'tag=mj_km_prise', 'limit=1')} run " + near("block.wood.break", 1.5, 0.5),
        "tag @a remove mj_km_prise",
    )
    F(
        "juge",  # they are all in the tree: once more
        f"execute if entity {free} run return 0",
        f"execute if entity {also(alive, 'scores={mj_km_choc=1..}')} run return 0",
        f"execute if entity {also(alive, 'tag=mj_km_sorti')} run return 0",
        f"execute if entity {alive} run {call('recommence')}",
    )
    fall = g["noeuds"][g["chute"]]
    glade, flight = (cx - 7.5, Y + 1, -21.5, -90), (cx + 57.5, Y + 1, -31.5, -110)
    F(
        "recommence",  # the dolls on the altar stay there
        "tag @a remove mj_km_prise",
        put("verrou", 0),
        gone("@e[type=item_display,tag=mj_km_elle]"),
        put("h", 0),
        put("ht", 300),
        f"effect give {alive} blindness 2 0 true",
        f"execute if score {n('e')} matches 9 run tp {alive} {' '.join(map(str, glade))} 0",
        f"execute if score {n('e')} matches 12 run tp {alive} {' '.join(map(str, flight))} 0",
        f"execute if score {n('e')} matches 12 run {put('ht', 50)}",
        f"execute if score {n('e')} matches 11 run {call('rampe_part')}",
        f"execute if score {n('e')} matches 11 run tp {alive} {at_(fall)} 0 0",
        *[
            f"execute if score {n('e')} matches {scenes} run tp {alive} {at_(c)} {yaw} 0"
            for scenes, (c, yaw) in story.again.items()
        ],
        f"execute if score {n('cg')} matches 1 run {call('cortege_passe')}",
        f"scoreboard players set {alive} mj_km_charge {chapitres.CHARGE}",
        f"scoreboard players set {alive} mj_km_nuit 0",
        *title(here, "", "encore", RED, 50),
        sound(alive, "block.bell.use", 1, 0.5),
        sound(alive, ours("rire3"), 0.8),
    )

    # ------------------------------------------------------------------ 10. silence, then the flight
    F(
        "acte_10",
        put("e", 10),
        put("c", 0),
        gone("@e[type=item_display,tag=mj_km_elle]"),
        "tag @a remove mj_km_proie",
        put("h", 0),
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('libere')}",
    )
    F(
        "tait",
        f"stopsound {here} ambient",
        f"stopsound {here} hostile",
        f"stopsound {here} neutral",
    )
    voice = lambda c, word, where: age(
        c,
        f"title {alive} times 0 14 6",
        f"title {alive} subtitle " + SNBT({"text": word, "color": RED, "italic": True}),
        f'title {alive} title ""',
        sound(alive, "entity.vex.ambient", 0.9, 0.5, where),
    )
    F(
        "scene_10",
        *age(1, call("tait")),
        *age(60, call("tait"), girl(26.5, Y + 1, -12.5, 180, 90)),
        *age(90, *title(alive, "", "merci", PALE, 30)),
        *voice(170, "un...", "^3 ^ ^-3"),
        *voice(192, "deux...", "^-3 ^ ^-3"),
        *voice(210, "trois...", "^ ^ ^-2"),
        *voice(224, "quatre", "^ ^ ^-1"),
        *voice(234, "cinq", "^ ^1 ^1"),
        *age(240, sound(here, "block.wood.break", 2, 0.5), sound(here, ours("cri3"))),
        *age(250, f"effect give {alive} blindness 3 0 true"),
        *age(258, sound(here, ours("choc"), 1, 0.8), call("acte_11")),
    )

    # ------------------------------------------------------------------ 11. the burrow
    crawl = "@e[type=item_display,tag=mj_km_rampe,limit=1]"
    nodes = "@e[type=marker,tag=mj_km_noeud]"
    toward_ = "@e[type=marker,tag=mj_km_vers,limit=1]"
    track = "@a[tag=mj_km_piste,limit=1]"
    x1, z1, x2, z2 = g["burrow"]
    exit_x = g["racines"][3] + 1
    below = lambda x1_, x2_: f"x={x1_},y=50,z={z1},dx={x2_ - x1_},dy=18,dz={z2 - z1}"
    F(
        "acte_11",
        put("e", 11),
        put("c", 0),
        put("h", 0),
        put("r", 0),
        put("rt", 0),
        put("coupe", 0),
        put("coe", 0),
        put("passe", 0),
        *[f"execute if score {n('joue')} matches {least}.. run {put('bobines', k)}" for least, k in SPOOLS],
        *[
            line
            for k, (x, y, z) in enumerate(g["noeuds"])
            for line in (
                f'summon marker {x} {y} {z} {{Tags:["mj_km_ent","mj_km_noeud","mj_km_neuf"]}}',
                f"scoreboard players set @e[type=marker,tag=mj_km_neuf] mj_km_id {k}",
                "tag @e[type=marker,tag=mj_km_neuf] remove mj_km_neuf",
            )
        ],
        f"data modify storage {ST} suite set value {{"
        + ",".join(f"z{a}_{b}:{c}" for a, row in enumerate(g["suite"]) for b, c in enumerate(row))
        + "}",
        *[  # the red thread, stretched from room to room
            f'summon block_display {x} {y + 1} {z} {{Tags:["mj_km_ent"],brightness:{{sky:0,block:7}},view_range:2f,'
            f"Rotation:[{math.degrees(math.atan2(x - x_, z_ - z)):.2f}f,0f],"
            'block_state:{Name:"minecraft:red_wool"},transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],'
            f"translation:[-0.02f,0f,0f],scale:[.04f,.04f,{math.dist((x, z), (x_, z_)):.2f}f]}}}}"
            for (x, y, z), (x_, _, z_) in g["fil"]
        ],
        *[f'summon marker {x} {y} {z} {{Tags:["mj_km_ent","mj_km_place"]}}' for x, y, z in g["bobines"]],
        f"scoreboard players operation #n mj_n = {n('bobines')}",
        f"execute as @e[type=marker,tag=mj_km_place,sort=random,limit=1] at @s run {call('pose_bobine')}",
        "kill @e[type=marker,tag=mj_km_place]",
        f"tp {alive} {at_(fall)} 0 20",
        *title(here, "", "le sol s'est ouvert", RED, 50),
    )
    F(
        "pose_bobine",
        "execute positioned ~ ~1.5 ~ run " + display(["mj_km_fil"], "bobine", 0.8, 5),
        'summon interaction ~ ~.5 ~ {Tags:["mj_km_ent","mj_km_bobine"],width:1.5f,height:1.7f,response:1b}',
        "kill @s",
        "scoreboard players remove #n mj_n 1",
        f"execute if score #n mj_n matches 1.. as @e[type=marker,tag=mj_km_place,sort=random,limit=1] at @s run {call('pose_bobine')}",
    )
    F(
        "bobine",  # as the interaction around it: it is cut, and that is heard
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        "kill @e[type=item_display,tag=mj_km_fil,distance=..2.5]",
        f"scoreboard players add {n('coupe')} 1",
        tell(
            here,
            {"selector": "@a[tag=mj_km_moi]", "color": "white"},
            {"text": " a coupé le fil. ", "color": GREY},
            {"score": {"name": f"#{i}_coupe", "objective": "mj_n"}, "color": GOLD, "bold": True},
            {"text": "/", "color": GREY},
            {"score": {"name": f"#{i}_bobines", "objective": "mj_n"}, "color": GREY},
        ),
        near("entity.leash_knot.break", 1.5, 0.5),
        near(ours("cri1"), 1.5, 0.8),
        f"execute as @a[tag=mj_km_moi,limit=1] at @s run {call('entendu')}",
        f"execute if score {n('coupe')} matches 2 as {also(alive, 'tag=!mj_km_moi', 'tag=!mj_km_prise', 'sort=random', 'limit=1')} at @s run {call('eclair_terrier')}",
        "tag @a remove mj_km_moi",
        f"execute if score {n('coupe')} >= {n('bobines')} run {call('coeurs')}",
        "kill @s",
    )
    F(
        "rouvre",
        put("coe", 2),
        gone("@e[type=item_display,tag=mj_km_coeur]"),
        fill(g["racines"], "air replace mangrove_roots"),
        notice(
            here,
            "but",
            {"text": "Quelque part, des racines lâchent. ", "color": "white"},
            {"text": "Suivez le fil rouge jusqu'au bout, et remontez.", "color": GOLD},
        ),
        sound(here, "block.mangrove_roots.break", 1, 0.5),
        sound(here, ours("cri_loin")),
    )
    F(
        "scene_11",
        *age(70, *title(here, "", "suivez le fil rouge", PALE, 40)),
        *age(
            130,
            notice(
                here,
                "indice",
                {
                    "text": "« Elle n'a pas d'yeux. Elle n'en a pas besoin.\n",
                    "color": "white",
                    "italic": True,
                },
                {
                    "text": "Cours, et elle t'entend de loin. Accroupis-toi, et tu n'existes plus. »\n",
                    "color": RED,
                    "italic": True,
                },
                {"text": "   Coupez les bobines de fil rouge pour rouvrir la sortie.", "color": GREY},
                label=[{"text": "Gravé dans une racine"}],
            ),
            sound(here, "item.book.page_turn", 1, 0.7),
        ),
        *age(240, call("rampe_vient")),
        f"execute if score {n('rb')} matches 1.. run scoreboard players remove {n('rb')} 1",
        f"execute if score {n('rb')} matches 1 run {call('rampe_vient')}",
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #5 mj_n",
        f"execute if score #q mj_n matches 0 as {free} at @s run {call('bruit')}",
        f"execute as {crawl} at @s run {call('rampe')}",
        f"execute if score {n('coe')} matches 1 run {call('coeurs_tic')}",
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('serrure')}",
        call("juge"),
        *wait(below(exit_x, x2), below(x1, exit_x - 2), "acte_12"),
    )

    # What crawls: 0 listens, 1 wanders, 2 goes to what it heard, 3 chases
    F(
        "rampe_vient",  # as far as possible from everybody
        gone("@e[type=item_display,tag=mj_km_rampe]"),
        f"execute at {alive} run tag @e[type=marker,tag=mj_km_noeud,distance=..22] add mj_km_pres",
        "execute as @e[type=marker,tag=mj_km_noeud,tag=!mj_km_pres,sort=random,limit=1] at @s run summon item_display ~ ~ ~ "
        + creature(["mj_km_rampe", "mj_km_chasseur"], "rampante", 1.1),
        f"execute unless entity {crawl} as @e[type=marker,tag=mj_km_noeud,sort=random,limit=1] at @s unless entity {also(alive, 'distance=..12')} run summon item_display ~ ~ ~ "
        + creature(["mj_km_rampe", "mj_km_chasseur"], "rampante", 1.1),
        "tag @e[type=marker] remove mj_km_pres",
        f"execute unless entity {crawl} run return run {put('rb', 40)}",
        "tag @e[type=marker] remove mj_km_vers",
        "tag @a remove mj_km_piste",
        put("r", 0),
        put("rt", 0),
        f"execute at {crawl} run " + near(ours("rampe"), 2, 0.9),
        sound(alive, ours("cri_loin"), 0.8, 0.8),
    )
    F(
        "rampe_part",
        gone("@e[type=item_display,tag=mj_km_rampe]"),
        f"stopsound {here} master {ours('poursuite')}",
        "tag @a remove mj_km_piste",
        "tag @e[type=marker] remove mj_km_vers",
        put("r", 0),
        put("rb", 200),
    )
    F(
        "bruit",  # as each player: how far are they heard?
        "execute if score @s mj_km_bruit matches 1.. run scoreboard players remove @s mj_km_bruit 5",
        f"execute unless {moves[3:]} run return 0",
        f"execute if predicate {NS}:km_accroupi run return 0",
        f"execute if predicate {NS}:km_court if entity {also(crawl, f'distance=..{RUN}')} run return run {call('entendu')}",
        f"execute if entity {also(crawl, f'distance=..{WALK}')} run {call('entendu')}",
    )
    F(
        "entendu",  # as who was heard
        f"scoreboard players set @s mj_km_bruit {HEARD}",
        f"execute if score {n('r')} matches 3 unless entity @s[tag=mj_km_piste] run return 0",
        "tag @a remove mj_km_piste",
        "tag @s add mj_km_piste",
        "execute store result score #lieu mj_n run scoreboard players get @e[type=marker,tag=mj_km_noeud,sort=nearest,limit=1] mj_km_id",
        f"scoreboard players operation {n('but2')} = #lieu mj_n",
        f"execute if score {n('r')} matches 2..3 run return 0",
        "tag @e[type=marker] remove mj_km_vers",
        put("r", 2),
        put("rt", 0),
        f"execute at {crawl} run " + near(ours("os"), 1.8, 0.8),
    )
    F(
        "rampe",  # as it, every tick
        f"scoreboard players add {n('rt')} 1",
        # whoever touches it, silent or not
        f"execute as {also(free, 'distance=..1.05', 'sort=nearest', 'limit=1')} at @s run return run {call('par_elle_rampe')}",
        f"execute if score {n('r')} matches 0 run return run {call('rampe_ecoute')}",
        f'data modify storage {ST} v.v set value "0.12"',
        f'execute if score {n("r")} matches 2 run data modify storage {ST} v.v set value "0.22"',
        f'execute if score {n("r")} matches 3 run data modify storage {ST} v.v set value "0.265"',
        f"scoreboard players operation #q mj_n = {n('rt')}",
        "scoreboard players operation #q mj_n %= #50 mj_n",
        "execute if score #q mj_n matches 1 run " + near(ours("rampe"), 1.5),
        f"execute if score {n('r')} matches 2..3 run {call('rampe_voit')}",
        f"execute if score {n('r')} matches 3 if score #vue mj_n matches 1 run return run {call('rampe_droit')} with storage {ST} v",
        f"execute unless entity {toward_} run {call('rampe_salle')}",
        f"execute if entity {also(toward_, 'distance=..0.45')} run {call('rampe_salle')}",
        f"{call('rampe_pas')} with storage {ST} v",
    )
    F(
        "rampe_pas",
        f"$execute if entity {toward_} facing entity {toward_} feet rotated ~ 0 run tp @s ^ ^ ^$(v) ~ 0",
    )
    F(
        "rampe_droit",
        "tag @e[type=marker] remove mj_km_vers",
        f"$execute facing entity {track} feet rotated ~ 0 run tp @s ^ ^ ^$(v) ~ 0",
    )
    F(
        "rampe_salle",  # in a room: which one is next?
        "scoreboard players operation #a mj_n = @e[type=marker,tag=mj_km_noeud,sort=nearest,limit=1] mj_km_id",
        f"execute unless entity @e[type=marker,tag=mj_km_noeud,distance=..0.6] run return run {call('rampe_rejoint')}",
        "tag @e[type=marker] remove mj_km_vers",
        f"execute if score #a mj_n = {n('but2')} run return run {call('rampe_arrive')}",
        f"execute store result storage {ST} s.a int 1 run scoreboard players get #a mj_n",
        f"execute store result storage {ST} s.b int 1 run scoreboard players get {n('but2')}",
        f"{call('rampe_suite')} with storage {ST} s",
        f"execute as {nodes} if score @s mj_km_id = #v mj_n run tag @s add mj_km_vers",
    )
    F(
        "rampe_rejoint",  # from the middle of a tunnel, the nearest room is straight ahead
        "tag @e[type=marker] remove mj_km_vers",
        "tag @e[type=marker,tag=mj_km_noeud,sort=nearest,limit=1] add mj_km_vers",
    )
    F("rampe_suite", f"$execute store result score #v mj_n run data get storage {ST} suite.z$(a)_$(b)")
    F(
        "rampe_arrive",  # nobody here; it listens
        f"execute if score {n('r')} matches 3 run {call('rampe_perd')}",
        put("r", 0),
        put("rt", 0),
        near(ours("os"), 1.4, 0.9),
    )
    F(
        "rampe_ecoute",
        f"execute if score {n('rt')} matches 14 run rotate @s ~65 0",
        f"execute if score {n('rt')} matches 30 run rotate @s ~-120 0",
        f"execute if score {n('rt')} matches 30 run " + near(ours("haleine"), 1.2, 0.6),
        f"execute if score {n('rt')} matches ..55 run return 0",
        put("r", 1),
        put("rt", 0),
        f"execute store result score {n('but2')} run random value 0..15",
        "execute store result score #alea mj_n run random value 1..2",
        # one time out of two, the room of somebody
        f"execute if score #alea mj_n matches 1 at {also(free, 'sort=random', 'limit=1')} run scoreboard players operation {n('but2')} = @e[type=marker,tag=mj_km_noeud,sort=nearest,limit=1] mj_km_id",
    )
    F(
        "rampe_voit",  # 2 or 3: is the way straight to who makes this noise?
        "scoreboard players set #vue mj_n 0",
        f"execute unless entity {also(free, 'tag=mj_km_piste')} run return run {call('rampe_perd')}",
        f"execute if score {n('r')} matches 3 if score {n('rt')} matches 10.. if score {track} mj_km_bruit matches ..0 run return run {call('rampe_perd')}",
        "scoreboard players set #pas mj_n 0",
        f"execute positioned ~ ~.8 ~ facing entity {track} feet store result score #vue mj_n run {call('ligne')}",
        f"execute if score {n('r')} matches 3 run return run {call('rampe_musique')}",
        f"execute if score #vue mj_n matches 1 if score {track} mj_km_bruit matches 1.. run {call('rampe_charge')}",
    )
    F(
        "ligne",
        "scoreboard players add #pas mj_n 1",
        f"execute if entity {also(track, 'distance=..1.5')} run return 1",
        f"execute if score #pas mj_n matches ..22 positioned ^ ^ ^.6 if block ~ ~ ~ #{NS}:km_vide run return run {call('ligne')}",
        "return 0",
    )
    F(
        "rampe_charge",
        put("r", 3),
        put("rt", 0),
        near(ours("cri2"), 2, 0.8),
        sound(alive, ours("poursuite"), 0.8),
        *title(track, "", "elle t'a entendu", RED, 20),
    )
    F(
        "rampe_musique",
        f"scoreboard players operation #q mj_n = {n('rt')}",
        "scoreboard players operation #q mj_n %= #160 mj_n",
        "execute if score #q mj_n matches 0 run " + sound(alive, ours("poursuite"), 0.8),
    )
    F(
        "rampe_perd",
        f"execute if score {n('r')} matches 3 run stopsound {here} master {ours('poursuite')}",
        "tag @a remove mj_km_piste",
        "tag @e[type=marker] remove mj_km_vers",
        put("r", 0),
        put("rt", 0),
    )
    F("par_elle_rampe", call("attrape"), call("rampe_part"))
    F(
        "acte_12",
        put("e", 12),
        put("c", 0),
        call("rampe_part"),
        put("h", 0),
        put("ht", 60),
        put("passe", 0),
        put("mus", 0),
        # out of the dead tree, before the gate
        "tag @a remove mj_km_prise",
        f"effect give {alive} blindness 1 0 true",
        f"tp {alive} {hx + 0.5} {hy} {hz + 5.5} -70 0",
        opened(hedges["rope"]),
        *title(here, "courez", "le torii, à l'est !", RED, 50),
        sound(here, ours("cri2")),
        sound(here, "entity.wither.spawn", 0.4, 0.6),
        says(here, "Une voix d'enfant", "À mon tour de chercher.", RED),
    )
    F(
        "scene_12",
        f"execute if score {n('mus')} matches 0 run " + sound(alive, ours("poursuite"), 0.9),
        f"scoreboard players add {n('mus')} 1",
        f"execute if score {n('mus')} matches 160.. run {put('mus', 0)}",
        f"execute if score {n('h')} matches 0 run scoreboard players remove {n('ht')} 1",
        f"execute if score {n('h')} matches 0 if score {n('ht')} matches ..0 run {call('surgit')}",
        f"execute if score {n('h')} matches 1 as {she} at @s run {call('poursuit')}",
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('serrure')}",
        # the dolls of the last way laugh when one passes
        f"execute as @e[type=item_display,tag=mj_km_flight] at @s if entity {also(alive, 'distance=..6')} run {call('rit')}",
        f"execute as {also(free, zone(-24, -112, 11, -84))} at @s run {call('atteint')}",
        f"execute if entity {also(alive, 'tag=mj_km_sorti')} run scoreboard players add {n('passe')} 1",
        call("juge"),
        f"execute if score {n('passe')} matches 1.. unless entity {free} unless entity {also(alive, 'scores={mj_km_choc=1..}')}"
        f" run return run {call('acte_13')}",
        f"execute if score {n('passe')} matches 600.. run {call('acte_13')}",
    )
    F(
        "surgit",  # from the far side of the glade
        put("h", 1),
        f"execute positioned {cx + 6.5} {Y + 1} -18.5 run summon item_display ~ ~ ~ {counter(1.25)}",
        f"execute at {she} run " + near(ours("cri2"), 3, 0.9),
    )
    F(
        "poursuit",
        "tag @a remove mj_km_proie",
        f"tag {also(free, 'sort=nearest', 'limit=1')} add mj_km_proie",
        "execute unless entity @a[tag=mj_km_proie] run return 0",
        # fast when far, a little slower than who runs when near
        f'data modify storage {ST} v.v set value "0.62"',
        *[
            f'execute if entity {also(alive, "tag=mj_km_proie", f"distance=..{far}")} run data modify storage {ST} v.v set value "{speed}"'
            for far, speed in ((24, 0.4), (14, 0.29), (6, 0.25))
        ],
        f"{call('foule')} with storage {ST} v",
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 0 run " + near("entity.creaking.attack", 2, 0.5),
        "execute if score #q mj_n matches 10 run " + near("block.wood.break", 2, 0.5),
        f"execute at @s as {also(free, 'distance=..1.7', 'limit=1')} at @s run {call('attrape')}",
    )
    F("foule", "$" + toward("$(v)"))
    F(
        "rit",
        "tag @s remove mj_km_flight",
        call("retourne"),
        near(ours("rire1"), 1.4, 1.1),
        near("block.chain.break", 1.2, 0.6),
        "tp @s ~ ~-.6 ~",
        "execute store result score #alea mj_n run random value 1..3",
        f"execute if score #alea mj_n matches 1 as {also(free, 'sort=nearest', 'limit=1')} at @s run {call('eclair_ombre')}",
    )
    F(
        "atteint",  # safe, but it is not over
        "tag @s add mj_km_sorti",
        *title("@s", "une lumière", "tu as traversé la forêt", GOLD, 40),
        sound("@s", "block.bell.use", 0.8, 0.8),
        tell(here, who, {"text": " a atteint les premières maisons.", "color": GOLD}),
    )
    F(
        "sauve",  # the end of the story, whichever it is
        "tag @s add mj_km_sorti",
        "tag @s add mj_km_classe",
        "scoreboard players set @s mj_place 1",
        f"scoreboard players add {n('sauves')} 1",
    )
    F(
        "fin",
        f"function {NS}:phase/{i}_3",
        put("e", 22),
        put("h", 0),
        f"execute as @e[type=marker,tag=mj_km_lum] at @s run {call('noir')}",
        gone("@e[tag=mj_km_ent]"),
        there("ferme"),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_km_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute unless score {n('e')} matches 1..21 run return 0",
        # everybody left
        f"execute if score {n('t')} matches 20.. unless entity {alive} run return run {call('fin')}",
        f"scoreboard players add {n('c')} 1",
        at(also(alive, "scores={mj_tir=1..}"), "clic"),
        *[
            f"execute as @e[type=interaction,tag=mj_km_{name}] if data entity @s interaction at @s run {call(name)}"
            for name in (
                *("valise", "cabine", "pupitre", "fusible", "lettre", "bobine"),
                *("chiffre", "borne", "gardien", "cloche", "stele"),
                *story.clicks,
            )
        ],
        at(also(alive, "scores={mj_km_choc=1..}"), "choc"),
        at(also(alive, "scores={mj_km_flash=1..}"), "flash"),
        f"scoreboard players remove {also(alive, 'scores={mj_km_lit=1..}')} mj_km_lit 1",
        f"execute as {also(alive, 'scores={mj_km_file=1..,mj_km_lit=..0,mj_km_flash=..0,mj_km_choc=0}')} run {call('suivant')}",
        at("@e[type=item_display,tag=mj_km_bond]", "bond"),
        at("@e[type=item_display,tag=mj_km_dos]", "dos"),
        at(also(alive, "scores={mj_km_suivi=1..}"), "suit"),
        f"execute if score {n('e')} matches 2.. as @e[type=item_display,tag=mj_km_fille] at @s run {call('fille')}",
        f"scoreboard players operation #q mj_n = {n('t')}",
        "scoreboard players operation #q mj_n %= #2 mj_n",
        f"execute if score #q mj_n matches 0 as {alive} at @s run {call('lampe')}",
        f"scoreboard players operation #q mj_n = {n('t')}",
        "scoreboard players operation #q mj_n %= #4 mj_n",
        f"execute if score #q mj_n matches 1 as {also(alive, 'scores={mj_km_choc=0}')} at @s run {call('souffle')}",
        f"scoreboard players operation #scene mj_n = {n('e')}",
        *[f"execute if score #scene mj_n matches {k} run {call(f'scene_{k}')}" for k in range(1, 22)],
    )

    # ------------------------------------------------------------------ what only one player hears
    F(
        "suit",  # steps behind, that stop a moment after yours
        "scoreboard players remove @s mj_km_suivi 1",
        "scoreboard players operation #q mj_n = @s mj_km_suivi",
        "scoreboard players operation #q mj_n %= #5 mj_n",
        "execute unless score #q mj_n matches 0 run return 0",
        f"execute {moves} run scoreboard players set @s mj_km_echo 2",
        "execute if score @s mj_km_echo matches 1.. rotated ~ 0 run playsound block.gravel.step master @s ^ ^ ^-3.5 0.9 0.7",
        "execute if score @s mj_km_echo matches 1.. run scoreboard players remove @s mj_km_echo 1",
        "execute if score @s mj_km_suivi matches 0 run playsound "
        + ours("haleine")
        + " master @s ^ ^1.5 ^-1 0.9 0.8",
    )
    dreams = [  # among the trees, under them, and in the train
        ("block.wood.break", "^4 ^ ^-6", 0.8, 0.5),
        ("entity.creaking.ambient", "^-7 ^2 ^-4", 0.9, 0.6),
        ("block.wood.break", "^-5 ^ ^-3", 0.9, 0.7),
        (ours("murmure1"), "~ ~ ~", 0.8, 1),
        (ours("murmure2"), "~ ~ ~", 0.8, 0.95),
        (ours("murmure3"), "~ ~ ~", 0.9, 1),
        (ours("rire1"), "^ ^ ^-12", 0.9, 1),
        (ours("rire3"), "^9 ^ ^9", 0.6, 0.9),
        ("block.creaking_heart.idle", "^6 ^1 ^4", 1, 0.6),
        ("entity.phantom.flap", "^ ^8 ^", 1, 0.5),
        (ours("cri_loin"), "^-10 ^ ^-10", 0.7, 1),
        (ours("pleurs2"), "^7 ^ ^-7", 0.7, 0.8),
        (ours("os"), "^-3 ^4 ^-3", 0.9, 1),
        ("block.chain.step", "^3 ^4 ^3", 1, 0.5),
        (ours("haleine"), "^ ^1.5 ^-1", 0.9, 1),
    ]
    under = [
        (ours("murmure1"), "~ ~ ~", 0.8, 0.85),
        (ours("murmure3"), "~ ~ ~", 0.8, 0.9),
        (ours("pleurs1"), "^8 ^ ^-8", 0.7, 0.75),
        (ours("os"), "^-6 ^1 ^-6", 0.8, 1.1),
        ("block.rooted_dirt.break", "^2 ^3 ^-2", 1, 0.6),
        ("block.hanging_roots.step", "^-2 ^2 ^-3", 1, 0.5),
        (ours("rire3"), "^ ^ ^-13", 0.6, 0.8),
        (ours("haleine"), "^ ^1 ^-1", 0.8, 0.75),
    ]
    aboard = [
        ("block.wood.step", "^ ^ ^-4", 1, 0.7),
        ("block.glass.hit", "^4 ^1 ^", 0.9, 0.6),
        ("block.iron_door.close", "^ ^ ^-12", 0.7, 0.6),
        (ours("murmure2"), "~ ~ ~", 0.7, 1),
        (ours("haleine"), "^ ^1.5 ^-1", 0.8, 0.9),
        ("block.chest.open", "^-6 ^ ^3", 0.6, 0.6),
        (ours("friture"), "^8 ^2 ^", 0.4, 0.8),
        (ours("rire1"), "^ ^ ^14", 0.7, 0.9),
    ]
    F(
        "songe",
        "execute store result score @s mj_km_songe run random value 5..13",
        f"execute if score {n('e')} matches 1..4 run return run {call('songe_train')}",
        f"execute if score {n('e')} matches 11 run return run {call('songe_terrier')}",
        f"execute if score {n('e')} matches 13..14 run return run {call('songe_bourg')}",
        f"execute if score {n('e')} matches 15..16 run return run {call('songe_clinique')}",
        f"execute if score {n('e')} matches 17..18 run return run {call('songe_arbre')}",
        f"execute if score {n('e')} matches 10.. run return 0",
        f"execute store result score #alea mj_n run random value 1..{len(dreams) + 5}",
        *play(dreams),
        f"execute if score #alea mj_n matches {len(dreams) + 1}..{len(dreams) + 2} run return run scoreboard players set @s mj_km_suivi 120",
        f"execute if score #alea mj_n matches {len(dreams) + 3} if score @s mj_km_voix matches 0 run return run {call('voix')}",
        "scoreboard players set #pas mj_n 0",
        f"execute if score {n('h')} matches 0 rotated ~ 0 positioned ~ ~1 ~ run {call('ombre')}",
    )
    F(
        "songe_terrier",
        f"execute store result score #alea mj_n run random value 1..{len(under)}",
        *play(under),
    )
    F(
        "songe_train",
        f"execute if score {n('e')} matches 1 run return 0",
        f"execute store result score #alea mj_n run random value 1..{len(aboard) + 1}",
        *play(aboard),
        "scoreboard players set @s mj_km_suivi 100",
    )
    F(
        "ombre",  # she stands at the edge of what one sees
        "scoreboard players add #pas mj_n 1",
        f"execute if score #pas mj_n matches ..13 positioned ^ ^ ^1 if block ~ ~ ~ #{NS}:km_creux run return run {call('ombre')}",
        "execute if score #pas mj_n matches ..8 run return 0",
        f"execute positioned ~ ~-1 ~ if block ~ ~ ~ #{NS}:km_creux unless block ~ ~-1 ~ #{NS}:km_creux run {call('silhouette')}",
    )
    F(
        "silhouette",
        gone("@e[type=item_display,tag=mj_km_fille]"),
        "summon item_display ~ ~ ~ " + creature(["mj_km_fille"], "fille", 0.9),
        "scoreboard players set @e[type=item_display,tag=mj_km_fille] mj_km_attend 34",
        f"execute as @e[type=item_display,tag=mj_km_fille] at @s run {call('retourne')}",
        "playsound entity.enderman.stare master @s ~ ~ ~ 0.5 0.5",
    )
    F(
        "voix",  # the forest writes to one player under the name of a friend; alone, under their own
        "scoreboard players set @s mj_km_voix 70",
        "tag @a remove mj_km_ami",
        "tag @s add mj_km_moi",
        f"tag {also(alive, 'tag=!mj_km_moi', 'sort=random', 'limit=1')} add mj_km_ami",
        "tag @s remove mj_km_moi",
        "execute unless entity @a[tag=mj_km_ami] run tag @s add mj_km_ami",
        f"execute store result score #alea mj_n run random value 1..{len(WHISPERS)}",
        *[
            f"execute if score #alea mj_n matches {k} run tellraw @s "
            + SNBT(["<", {"selector": "@a[tag=mj_km_ami,limit=1]"}, f"> {text}"])
            for k, text in enumerate(WHISPERS, 1)
        ],
        "tag @a remove mj_km_ami",
    )

    # ------------------------------------------------------------------ once a second
    goal = lambda k, *parts: f"execute if score {n('e')} matches {k} run return run " + bar(*parts)
    white = lambda text: {"text": text, "color": "white"}
    score_ = lambda k: {"score": {"name": f"#{i}_{k}", "objective": "mj_n"}, "color": GOLD, "bold": True}
    F(
        "role",
        "execute if score @s mj_retour matches 1.. run return 0",  # the way out is counting down
        f"execute if score {n('e')} matches 11 if entity @s[tag=mj_km_prise] run return run "
        + bar({"text": "Tu es pris dans les racines. Appelle à l'aide !", "color": RED}),
        f"execute if score {n('e')} matches 13.. if entity @s[tag=mj_km_prise] run return run "
        + bar({"text": "Tu es enfermé. Appelle à l'aide !", "color": RED}),
        "execute if entity @s[tag=mj_km_prise] run return run "
        + bar({"text": "Tu es dans l'arbre mort. Appelle à l'aide !", "color": RED}),
        goal(2, white("Fouillez les valises : que cachent-elles ?")),
        f"execute if score {n('e')} matches 3 if entity {ctrl} run return run "
        + bar({"text": "Accroupis entre deux banquettes, lampe éteinte", "color": RED}),
        f"execute if score {n('e')} matches 3 if score {n('fus')} matches {FUSES}.. run return run "
        + bar({"text": "Branchez les fusibles dans le bon ordre, puis le pupitre", "color": GOLD}),
        f"execute if score {n('e')} matches 3 if score {n('cab')} matches 1 run return run "
        + bar(white("Trouvez les fusibles : "), score_("fus"), white(f"/{FUSES}, un par wagon")),
        goal(3, white("Trouvez les trois chiffres du cadenas de la cabine")),
        goal(5, white("Descendez du train")),
        f"execute if score {n('e')} matches 7 if score {n('gok')} matches 1 run return run "
        + bar(white("Le chemin se répète")),
        f"execute if score {n('e')} matches 7 if score {n('boucle')} matches 1.. run return run "
        + bar(white("Tournez les quatre gardiens comme le dit la comptine")),
        f"execute if score {n('e')} matches 8 if score {n('cl')} matches 2 run return run "
        + bar(white("Rejouez l'air des cloches : "), score_("tour"), white(f"/{len(enigmes.TUNES)}")),
        goal("6..7", white("Suivez le chemin")),
        goal(8, {"text": "Suivez les feux bleus, sans lumière", "color": BLUE}),
        *[
            f"execute if score {n('e')} matches 9 if entity @s[tag=mj_km_porteur,scores={{mj_km_poupee={m}}}] run return run "
            + bar({"text": f"Sur la poupée : {seen}", "color": GOLD})
            for m, seen in puzzles.seen.items()
        ],
        f"execute if score {n('e')} matches 9 if score {n('h')} matches 0..1 run return run "
        + bar(white("Trouvez les poupées qui pleurent")),
        f"execute if score {n('e')} matches 11 if score {n('coe')} matches 1 run return run "
        + bar({"text": "Deux cœurs, serrés en même temps, accroupis", "color": RED}),
        f"execute if score {n('e')} matches 11 if score {n('coe')} matches 2 run return run "
        + bar({"text": "Suivez le fil rouge jusqu'au bout, et remontez", "color": GOLD}),
        goal(
            11,
            white("Coupez les bobines : "),
            score_("coupe"),
            white("/"),
            score_("bobines"),
            {"text": "   accroupi, elle ne t'entend pas", "color": GREY},
        ),
        goal(12, {"text": "Cours !", "color": RED, "bold": True}),
        *story.goals,
    )
    beat = lambda r, vol, tone, more="": (
        f"execute if entity {also(hunter, f'distance=..{r}')} run {more}"
        f"playsound entity.warden.heartbeat master @s ~ ~ ~ {vol} {tone}"
    )
    F(
        "chaque",
        call("role"),
        f"execute if score {n('e')} matches 2.. unless items entity @s container.* {LAMP} unless items entity @s weapon.offhand {LAMP}"
        f" run item replace entity @s hotbar.0 with {lamp}",
        f"execute unless items entity @s container.* {NOTES} unless items entity @s weapon.offhand {NOTES} run {call('carnet')}",
        *[
            f"execute if score @s mj_km_{k} matches 1.. run scoreboard players remove @s mj_km_{k} 1"
            for k in ("voix", "songe", "peur")
        ],
        f"execute if score @s mj_km_peur matches 0 run {call('peur')}",
        f"execute if score @s mj_km_songe matches 0 if score {n('h')} matches 0..1 run {call('songe')}",
        beat(8, 1, 1.3, "return run "),
        beat(16, 0.7, 1, "return run "),
        beat(26, 0.35, 0.8),
    )
    F(
        "horloge",
        f"effect give {alive} saturation 2 0 true",
        f"execute if score {n('e')} matches 1..21 as {alive} at @s run {call('chaque')}",
    )
    F("oublie", *[f"tag @s remove mj_km_{k}" for k in STATES])
    F(
        "sort",  # back in the lobby, or gone
        call("sans_lampe"),
        call("oublie"),
        "execute if entity @s[team=mj_kami] run team leave @s",
        "effect clear @s resistance",
        "effect clear @s blindness",
        call("vide"),
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 in {DIM} run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 in {DIM} run {call('horloge')}"],
        load=[
            *puzzles.load,
            *story.load,
            *(f"scoreboard objectives add mj_km_{k} dummy" for k in ("id", *own, "attend")),
            "team add mj_kami",
            "team modify mj_kami nametagVisibility never",  # a name would be read through the trees
            "team modify mj_kami collisionRule never",
        ],
    )


def json(text):
    return f'"{text}"'


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return kit.escaped("foret", "insaisissable")
