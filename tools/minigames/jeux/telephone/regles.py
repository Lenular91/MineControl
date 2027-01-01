"""The drawn telephone: the rules, as functions of the data pack (the canvas is toile.py, the house peintres.py).

Everybody writes a sentence, the next player draws it, the next one writes what they see, and so on until each
story went round the table. Then the theatre shows them all, step by step, and hearts go to the best ones.

There are as many stories and steps as players. At the step s, the player p has the story ((p - s) mod n) + 1:
their story is a new one each time, and they never see what came before the last step. Below three players, each
one has a free canvas. The place of a player who left stays empty: the story goes on without them.

Tags: mj_te_joue who plays, mj_te_auteur who made what the theatre shows, mj_te_classe who has a place.
"""

from jeux.telephone import idees
from moteur.commun import GR
from outils.regles import toile
from rendu.hud import pill, raw, row, seg

WRITE, DRAW, REVEAL = 1, 2, 3
MIN, MOST = 3, 8
FIRST, NEXT, PAINT = 60, 45, 120  # seconds: the first sentence, the others, a drawing
WARNING = 10  # seconds left when the book must be closed
OPENING, SENTENCE, PICTURE = 4, 5, 8  # seconds of the theatre: the name of the story, a sentence, a drawing
QUICK = {OPENING: 3, SENTENCE: 4, PICTURE: 6}  # with six players or more
LETTERS = 90  # of a sentence
CANVASES = 2  # the number of the first one for toile.py
READY, HEART = 1, 2  # our sticks
READY_SLOT = 7  # the last one leads back to the lobby
ROSE, GREY, YELLOW, GREEN, RED = "#ff9ecf", "gray", "#ffd65c", "#9be37a", "#ff7a7a"


def when(i):
    """What makes the bar change: the free canvas, then the theatre."""
    return f"if score #{i}_seul mj_n matches 1", f"if score #{i}_e mj_n matches {REVEAL}"


TYPING = ("mj_te_joue", "telephone/dicte")  # who may type a sentence, and what reads it


def canvases(g):
    """number -> canvas of toile.py"""
    return dict(enumerate(g["canvas"], CANVASES))


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i, col = g["id"], g["pill"][1]
    alone, reveal = when(i)
    steps = pill("combine", seg("Étape ", GR), raw("$(a)", col), seg("/", GR), raw("$(b)", GR))
    story = pill("combine", seg("Histoire ", GR), raw("$(c)", col), seg("/", GR), raw("$(b)", GR))
    return [
        ("", row(steps, kit.live)),
        (f"execute {reveal} run ", row(story)),
        (f"execute {alone} run ", row(pill("palette", seg("Toile libre", col)))),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM, T = f"{NS}:telephone", f"{NS}:arenes", f"{NS}:toile"
    here = f"@a[tag=mj_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    P = "@a[tag=mj_te_joue]"
    AUTHOR = "@a[tag=mj_te_auteur]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    alone, game = f"if score {n('seul')} matches 1", f"if score {n('seul')} matches 0"
    state = lambda k: f"if score {n('e')} matches {k}"
    say = lambda text, col=GREY: {"text": text, "color": col, "bold": False}
    me = {"selector": "@s", "color": "white", "bold": True}
    held = lambda path, col="white", **more: {
        "storage": ST,
        "nbt": path,
        "interpret": True,
        "color": col,
        "bold": False,
        **more,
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
    put = lambda key, score: (
        f"execute store result storage {ST} q.{key} int 1 run scoreboard players get {score}"
    )
    places = range(1, MOST + 1)
    box = lambda x, y, z: f"{x} {y} {z} {x + toile.WIDE - 1} {y + toile.HIGH - 1} {z}"

    def title(sel, big, small, col=ROSE, stay=50):
        big = big if isinstance(big, (dict, list)) else {"text": SC(big), "color": col, "bold": True}
        small = small if isinstance(small, (dict, list)) else {"text": small, "color": "white"}
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT(small),
            f"title {sel} title " + SNBT(big),
        ]

    def stick(key, picture, name, does, col):
        return (
            f'stick[item_model="{NS}:{picture}",max_stack_size=1,custom_name={{text:"{name}",color:"{col}",italic:false}},'
            f'lore=[{{text:"{does}",color:"gray",italic:false}}],custom_data={{te:{key}}},'
            'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
        )

    done = stick(READY, "fini", "J'ai fini", "Clic droit : prêt. Encore un clic : reprendre", GREEN)
    heart = stick(HEART, "coup_de_coeur", "Coup de cœur", "Clic droit : +1 point à son auteur", RED)
    book = (
        f'writable_book[custom_name={{text:"Ta phrase",color:"{YELLOW}",italic:false}},'
        'lore=[{text:"Écris sur la première page, puis « Terminé »",color:"gray",italic:false}]]'
    )

    # ------------------------------------------------------------------ start
    BOARDS = "@e[type=text_display,tag=mj_te_mot]"
    board = lambda k: f"@e[type=text_display,tag=mj_te_mot_{k}]"
    show = lambda k, what: f"execute in {DIM} as {board(k)} run data modify entity @s text set {what}"

    def sign(k, x, y, z, side):
        """The words over the canvas of a workshop."""
        middle, front = x + toile.WIDE / 2, z + 0.5 - 1.7 * side
        turn = 0 if side < 0 else 180
        return toile.sign(
            DIM, ["mj_te_mot", f"mj_te_mot_{k}"], middle, y + toile.HIGH + 0.3, front, turn, 6, 330
        )

    keep = ("t", "seul", "e", "c", "n", "pas", "id", "prets", "h", "k", "vite")
    F(
        "pret",
        *[f"scoreboard players set {n(k)} 0" for k in keep],
        f"schedule clear {NS}:{i}/sortie",
        f"data modify storage {ST} h set value {{}}",  # no sentence of a game stays after it
        f"data modify storage {ST} mot set value {{}}",
        f"execute in {DIM} run kill {BOARDS}",
        *[f"execute in {DIM} run function {NS}:toile/vide_{k}" for k in canvases(g)],
        f"execute in {DIM} run {call('ecran')}",
    )
    F("ecran", f"fill {box(*g['screen'][:3])} white_concrete")
    marks = ("joue", "auteur", "classe", "regarde")
    F("depart", call("pret"), *[f"tag @a remove mj_te_{k}" for k in marks])
    F(
        "tirage",
        toile.stage_sign(DIM, ["mj_te_mot", "mj_te_mot_0"], g["screen"], 9.6, 330),
        *[sign(k, *canvas) for k, canvas in enumerate(g["canvas"], 1)],
        f"execute as @a[tag=mj_vivant_{i},sort=random,limit={MOST}] run {call('entre')}",
        f"execute store result score {n('n')} if entity {P}",
        f"execute if score {n('n')} matches ..{MIN - 1} run return run {call('libre')}",
        f"execute if score {n('n')} matches 6.. run scoreboard players set {n('vite')} 1",
        # an idea for each story, should nobody write anything
        f"data modify storage {ST} reste set from storage {ST} idees",
        "scoreboard players set #p mj_n 0",
        call("idee"),
        f"scoreboard players set {n('pas')} 0",
        call("suivant"),
    )
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        f"scoreboard players operation @s mj_te_id = {n('id')}",
        "scoreboard players set @s mj_te_pts 0",
        *[f"scoreboard players set @s mj_te_{k} 0" for k in ("pret", "b", "ecrit", "peint")],
        "tag @s add mj_te_joue",
        "team join mj_course @s",  # nobody pushes anybody
        "effect give @s night_vision infinite 0 true",
        "effect give @s resistance infinite 4 true",
        call("atelier"),
    )
    F(
        "atelier",  # each one has their own
        *[
            f"execute if score @s mj_te_id matches {k} in {DIM} run tp @s {x} {y} {z} {yaw} 0"
            for k, (x, y, z, yaw) in enumerate(g["painters"], 1)
        ],
    )
    F(
        "gradin",  # their seat in the theatre
        *[
            f"execute if score @s mj_te_id matches {k} in {DIM} run tp @s {x} {y} {z} 180 -5"
            for k, (x, y, z) in enumerate(g["seats"][:MOST], 1)
        ],
    )
    F(
        "peint",
        "scoreboard players operation #toile mj_n = @s mj_te_id",
        f"scoreboard players add #toile mj_n {CANVASES - 1}",
        f"function {NS}:toile/prend",
    )
    F(
        "libre",  # not enough players yet
        f"scoreboard players set {n('seul')} 1",
        f"execute as {P} run {call('peint')}",
        *title(P, "toile libre", f"la partie commence à {MIN} joueurs", stay=60),
        tell(P, say(f"Dessine ce que tu veux. Il faut {MIN} joueurs pour commencer.", "white")),
    )
    F(
        "arrive",  # somebody enters while the game is on
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute {alone} if score {n('p')} matches 2 run return run {call('rejoint')}",
        "tag @s add mj_te_regarde",
        "gamemode spectator @s",
        *["execute in {} run tp @s {} {} {} 180 -5".format(DIM, *g["seats"][MOST])],
        *title("@s", "tu regardes", "tu joueras à la prochaine partie"),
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
        f"tag @s add mj_vivant_{i}",
        tell(here, me, say(" arrive !")),
        f"execute as {P} run function {NS}:toile/pose",
        call("depart"),
    )
    F("hasard", f"$execute store result storage {ST} q.i int 1 run random value 0..$(max)")
    F(
        "idee",
        "scoreboard players add #p mj_n 1",
        put("p", "#p mj_n"),
        f"execute store result score #a mj_n if data storage {ST} reste[]",
        f"execute store result storage {ST} q.max int 1 run scoreboard players remove #a mj_n 1",
        f"{call('hasard')} with storage {ST} q",
        f"{call('idee_un')} with storage {ST} q",
        f"execute if score #p mj_n < {n('n')} run {call('idee')}",
    )
    F(
        "idee_un",
        f"$data modify storage {ST} h.h$(p).t0 set from storage {ST} reste[$(i)]",
        f"$data remove storage {ST} reste[$(i)]",
    )

    # ------------------------------------------------------------------ a step: everybody writes, or everybody draws
    # q: p the player, h their story, s the step, a the plane of a drawing behind the canvas of the story
    F(
        "chacun",
        "scoreboard players set #p mj_n 0",
        f"scoreboard players operation #pair mj_n = {n('pas')}",
        "scoreboard players operation #pair mj_n %= #2 mj_n",
    )
    F(
        "lui",  # the numbers of #p for the step #sq
        "scoreboard players add #p mj_n 1",
        "scoreboard players operation #h mj_n = #p mj_n",
        "scoreboard players operation #h mj_n -= #sq mj_n",
        f"scoreboard players operation #h mj_n %= {n('n')}",  # never below 0
        "scoreboard players add #h mj_n 1",
        "scoreboard players operation #a mj_n = #sq mj_n",
        "scoreboard players operation #a mj_n /= #2 mj_n",
        put("p", "#p mj_n"),
        put("h", "#h mj_n"),
        put("s", "#sq mj_n"),
        put("a", "#a mj_n"),
    )
    each = lambda name: F(
        name,
        call("lui"),
        f"{call(name + '_un')} with storage {ST} q",
        f"execute if score #p mj_n < {n('n')} run {call(name)}",
    )
    F(
        "suivant",
        f"scoreboard players add {n('pas')} 1",
        f"execute if score {n('pas')} > {n('n')} run return run {call('theatre')}",
        f"scoreboard players set {n('prets')} 0",
        f"scoreboard players set {P} mj_te_pret 0",
        f"data modify storage {ST} mot set value {{}}",
        call("chacun"),
        f"scoreboard players operation #sq mj_n = {n('pas')}",
        f"execute if score #pair mj_n matches 1 run return run {call('ecrire')}",
        call("dessiner"),
    )
    F(
        "ecrire",
        f"scoreboard players set {n('e')} {WRITE}",
        f"scoreboard players set {n('c')} {20 * NEXT}",
        f"execute if score {n('pas')} matches 1 run scoreboard players set {n('c')} {20 * FIRST}",
        f"item replace entity {P} hotbar.0 with {book}",
        f"item replace entity {P} hotbar.{READY_SLOT} with {done}",
        f"execute if score {n('pas')} matches 1 run {call('premiere')}",
        f"execute if score {n('pas')} matches 2.. run {call('devinette')}",
        sound(P, "item.book.page_turn", 1, 1),
    )
    how = [say("écris dans le livre, ou tape ", "white"), say("/d ta phrase", YELLOW)]
    F(
        "premiere",
        *title(P, "écris une phrase", how, YELLOW, 80),
        *[
            f"execute as @a[tag=mj_te_joue,scores={{mj_te_id={k}}}] run "
            + tell("@s", say("Une idée, si tu n'en as pas : "), held(f"h.h{k}.t0", italic=True))
            for k in places
        ],
    )
    F(
        "devinette",  # the drawing of the last step, on their canvas
        *title(P, "que vois-tu ?", how, YELLOW, 60),
        *[show(k, f'value {{text:"Que vois-tu ?",color:"{YELLOW}"}}') for k in places],
        call("expose"),
    )
    each("expose")
    F(
        "expose_un",
        # its story may have no drawing: the one who had to make it left, or painted nothing
        "scoreboard players remove #sq mj_n 1",
        put("s", "#sq mj_n"),
        "scoreboard players add #sq mj_n 1",
        f"function {NS}:{i}/expose_deux with storage {ST} q",
    )
    F(
        "expose_deux",
        f"$execute if data storage {ST} h.h$(h).d$(s) in {DIM} run return run function {NS}:{i}/sort_$(h)_$(a) {{p:$(p)}}",
        f"$function {NS}:{i}/vide {{p:$(p)}}",
    )
    F(
        "vide",
        f'$execute in {DIM} as @e[type=text_display,tag=mj_te_mot_$(p)] run data modify entity @s text set value {{text:"Pas de dessin : invente !",color:"{YELLOW}"}}',
        *[
            f"execute if score #p mj_n matches {k} in {DIM} run function {NS}:toile/vide_{k + CANVASES - 1}"
            for k in places
        ],
    )
    F(
        "dessiner",
        f"scoreboard players set {n('e')} {DRAW}",
        f"scoreboard players set {n('c')} {20 * PAINT}",
        *[f"execute in {DIM} run function {NS}:toile/vide_{k}" for k in canvases(g)],
        f"execute as {P} run {call('peint')}",
        f"item replace entity {P} hotbar.{READY_SLOT} with {done}",
        *title(P, "dessine !", "la phrase est au-dessus de ta toile", YELLOW, 60),
        call("commande"),
        sound(P, "block.note_block.pling", 1, 1.6),
    )
    each("commande")
    F(
        "commande_un",  # the sentence to draw, over the canvas and in the chat
        "scoreboard players remove #sq mj_n 1",
        put("s", "#sq mj_n"),
        "scoreboard players add #sq mj_n 1",
        f"function {NS}:{i}/commande_deux with storage {ST} q",
    )
    F(
        "commande_deux",
        f"$data modify storage {ST} vu.p$(p) set from storage {ST} h.h$(h).t$(s)",
        f"$execute in {DIM} as @e[type=text_display,tag=mj_te_mot_$(p)] run data modify entity @s text set from storage {ST} vu.p$(p)",
        "$tellraw @a[tag=mj_te_joue,scores={mj_te_id=$(p)}] "
        + SNBT(["", {"text": "◆ ", "color": ROSE}, say("À dessiner : "), held("vu.p$(p)")]),
    )

    # ------------------------------------------------------------------ what they give back
    F(
        "bouton",  # as a player: one action each time the button goes down
        "execute unless score @s mj_to_use matches 1 run return run scoreboard players set @s mj_te_b 0",
        "execute unless entity @s[tag=mj_to] run scoreboard players set @s mj_to_use 0",
        "execute if score @s mj_te_b matches 1 run return 0",
        "scoreboard players set @s mj_te_b 1",
        f"execute if items entity @s weapon.mainhand *[custom_data~{{te:{READY}}}] run return run {call('fini')}",
        f"execute {state(REVEAL)} if items entity @s weapon.mainhand *[custom_data~{{te:{HEART}}}] run {call('aime')}",
    )
    F(
        "fini",
        f"execute if score @s mj_te_pret matches 1 run return run {call('reprend')}",
        f"execute {state(WRITE)} run {call('livre')}",
        f"execute {state(WRITE)} unless score @s mj_te_ecrit matches 1 run return run "
        + bar({"text": "Écris d'abord ta phrase !", "color": RED}),
        # taking the tools again forgets the strokes: remember that there are some
        f"execute {state(DRAW)} if score @s mj_to_h matches 1.. run scoreboard players set @s mj_te_peint 1",
        f"execute {state(DRAW)} run function {NS}:toile/pose",
        call("note"),
    )
    F(
        "note",
        "scoreboard players set @s mj_te_pret 1",
        "playsound entity.experience_orb.pickup master @s ~ ~ ~ 0.7 1.4",
        call("compte"),
    )
    F(
        "compte",
        f"execute store result score {n('prets')} if entity @a[tag=mj_te_joue,scores={{mj_te_pret=1}}]",
        # everybody is ready: no need to wait
        f"execute unless entity @a[tag=mj_te_joue,scores={{mj_te_pret=0}}] if score {n('c')} matches 31.. run scoreboard players set {n('c')} 30",
    )
    F(
        "reprend",
        "scoreboard players set @s mj_te_pret 0",
        # the drawing is as it was, but what could be undone is forgotten
        f"execute {state(DRAW)} run {call('peint')}",
        f"execute {state(DRAW)} run scoreboard players set @s mj_to_e {toile.DONE}",
        call("compte"),
    )
    F(
        "livre",  # as a player: what they wrote, if they did -> mot.p
        f"data remove storage {ST} lu",
        *[
            f'data modify storage {ST} lu set from entity @s Inventory[{{id:"minecraft:{kind}_book"}}].components."minecraft:{kind}_book_content".pages[0].raw'
            for kind in ("writable", "written")
        ],
        f"execute if data storage {ST} lu run {call('garde')}",
    )
    F(
        "garde",  # lu -> the sentence of this player
        f'execute if data storage {ST} {{lu:""}} run return 0',
        f"data modify storage {ST} lu set string storage {ST} lu 0 {LETTERS}",  # refused when it is shorter
        "scoreboard players set @s mj_te_ecrit 1",
        *[
            f"execute if score @s mj_te_id matches {k} run data modify storage {ST} mot.p{k} set from storage {ST} lu"
            for k in places
        ],
    )
    F(
        "dicte",  # as who typed it (toile/dit)
        f"execute {alone} run return run " + tell("@s", say("Pas encore de partie : tu dessines librement.")),
        f"execute unless {state(WRITE)[3:]} run return run "
        + tell("@s", say("Ce n'est pas le moment d'écrire.")),
        f'execute if data storage {T} {{dit:"{toile.NOTHING}"}} run return run '
        + tell("@s", say("Tape "), say("/d ta phrase", YELLOW), say(".")),
        f"data modify storage {ST} lu set from storage {T} dit",
        call("garde"),
        "execute unless score @s mj_te_ecrit matches 1 run return 0",
        "clear @s writable_book",
        "clear @s written_book",
        tell("@s", say("C'est noté : "), held("lu")),
        call("note"),
    )
    F(
        "fin_ecrire",
        f"execute as {P} run {call('livre_fin')}",
        call("chacun"),
        f"scoreboard players operation #sq mj_n = {n('pas')}",
        call("range"),
        f"clear {P} writable_book",
        f"clear {P} written_book",
        f"scoreboard players set {P} mj_te_ecrit 0",
        *[show(k, 'value ""') for k in places],
        call("suivant"),
    )
    F(
        "livre_fin",  # /d is what counts, for who used it
        f"execute if items entity @s container.* #{NS}:livres run {call('livre')}",
    )
    kit.data("tags/item/livres.json", {"values": ["minecraft:writable_book", "minecraft:written_book"]})
    each("range")
    F(
        "range_un",
        "scoreboard players remove #sq mj_n 2",
        put("d", "#sq mj_n"),  # the sentence before, for who wrote nothing
        "scoreboard players add #sq mj_n 2",
        f"execute if score {n('pas')} matches 1 run data modify storage {ST} q.d set value 0",
        f"function {NS}:{i}/range_deux with storage {ST} q",
    )
    F(
        "range_deux",
        f"$data modify storage {ST} h.h$(h).t$(s) set from storage {ST} h.h$(h).t$(d)",
        f"$data modify storage {ST} h.h$(h).t$(s) set from storage {ST} mot.p$(p)",
    )
    F(
        "fin_dessiner",
        "scoreboard players set @a[tag=mj_te_joue,scores={mj_to_h=1..}] mj_te_peint 1",
        *[
            f"execute if entity @a[tag=mj_te_joue,scores={{mj_te_id={k},mj_te_peint=1}}] run data modify storage {ST} mot.p{k} set value 1b"
            for k in places
        ],
        f"scoreboard players set {P} mj_te_peint 0",
        f"execute as {P} run function {NS}:toile/pose",
        call("chacun"),
        f"scoreboard players operation #sq mj_n = {n('pas')}",
        call("accroche"),
        *[show(k, 'value ""') for k in places],
        call("suivant"),
    )
    each("accroche")
    F(
        "accroche_un",
        f"$execute if data storage {ST} mot.p$(p) in {DIM} run function {NS}:{i}/pose_$(h)_$(a) {{p:$(p)}}",
        f"$execute if data storage {ST} mot.p$(p) run data modify storage {ST} h.h$(h).d$(s) set value 1b",
    )
    # the drawings of a story hang behind the canvas of its number
    kept = range(1, MOST // 2 + 1)
    at = {k: canvas for k, canvas in enumerate(g["canvas"], 1)}

    def spot(canvas):
        x, y, z, _ = canvas
        return (
            "{"
            + ",".join(
                f"{a}:{v}" for a, v in zip("xyzXYZ", (x, y, z, x + toile.WIDE - 1, y + toile.HIGH - 1, z))
            )
            + "}"
        )

    for h in places:
        x, y, z, side = at[h]
        for a in kept:
            plane = z + side * (toile.STATES + a)
            F(
                f"pose_{h}_{a}",  # from the canvas of p
                f"$data modify storage {ST} c set from storage {ST} toiles.p$(p)",
                f"function {NS}:{i}/copie_{h}_{a} with storage {ST} c",
            )
            F(f"copie_{h}_{a}", f"$clone $(x) $(y) $(z) $(X) $(Y) $(Z) {x} {y} {plane}")
            F(
                f"sort_{h}_{a}",  # to the canvas of p; the theatre is number 0
                f"$data modify storage {ST} c set from storage {ST} toiles.p$(p)",
                f"function {NS}:{i}/montre_{h}_{a} with storage {ST} c",
            )
            F(f"montre_{h}_{a}", f"$clone {box(x, y, plane)} $(x) $(y) $(z)")

    # ------------------------------------------------------------------ the theatre
    F(
        "theatre",
        f"scoreboard players set {n('e')} {REVEAL}",
        f"scoreboard players set {n('h')} 1",
        f"scoreboard players set {n('k')} -1",
        f"scoreboard players set {n('c')} 60",
        f"execute as {P} run {call('gradin')}",
        f"item replace entity {P} hotbar.{READY_SLOT} with air",
        f"item replace entity {P} hotbar.0 with {heart}",
        *title(here, "le théâtre", "regardez ce que vos phrases sont devenues", stay=50),
        tell(
            P,
            say("Ton "),
            say("coup de cœur", RED),
            say(" donne un point à l'auteur de ce qui est affiché : une fois par image."),
        ),
        sound(here, "block.bell.use", 1, 1),
    )
    F(
        "scene",  # what comes next on the stage
        "tag @a remove mj_te_auteur",
        f"scoreboard players set {P} mj_te_pret 0",
        f"scoreboard players add {n('k')} 1",
        f"execute if score {n('k')} > {n('n')} run scoreboard players add {n('h')} 1",
        f"execute if score {n('k')} > {n('n')} run scoreboard players set {n('k')} 0",
        f"execute if score {n('h')} > {n('n')} run return run {call('podium')}",
        # who made it: the player (story - 1 + step) mod n, n instead of 0
        f"scoreboard players operation #p mj_n = {n('h')}",
        f"scoreboard players operation #p mj_n += {n('k')}",
        f"execute if score {n('k')} matches 1.. run scoreboard players remove #p mj_n 1",
        f"scoreboard players operation #p mj_n %= {n('n')}",
        f"execute if score #p mj_n matches 0 run scoreboard players operation #p mj_n = {n('n')}",
        f"execute as {P} if score @s mj_te_id = #p mj_n run tag @s add mj_te_auteur",
        f"scoreboard players operation #a mj_n = {n('k')}",
        "scoreboard players operation #a mj_n /= #2 mj_n",
        f"scoreboard players operation #pair mj_n = {n('k')}",
        "scoreboard players operation #pair mj_n %= #2 mj_n",
        put("h", n("h")),
        put("s", n("k")),
        put("a", "#a mj_n"),
        f"execute if score {n('k')} matches 0 run return run {call('histoire')}",
        f"execute if score #pair mj_n matches 1 run return run function {NS}:{i}/phrase with storage {ST} q",
        f"function {NS}:{i}/image with storage {ST} q",
    )

    def lasts(k):
        return [
            f"scoreboard players set {n('c')} {20 * k}",
            f"execute if score {n('vite')} matches 1 run scoreboard players set {n('c')} {20 * QUICK[k]}",
        ]

    F(
        "histoire",
        *lasts(OPENING),
        f"execute in {DIM} run {call('ecran')}",
        show(0, 'value ""'),
        *title(
            here,
            [say("Histoire ", ROSE), count(f"#{i}_h", col=ROSE)],
            [say("commencée par ", "white"), {"selector": AUTHOR, "color": YELLOW}],
            stay=45,
        ),
        f"tellraw {here} "
        + SNBT(["", {"text": "\n◆ ", "color": ROSE}, say("Histoire ", ROSE), count(f"#{i}_h", col=ROSE)]),
        sound(here, "block.note_block.chime", 1, 1),
    )
    by = lambda verb: (
        f"title {here} actionbar " + SNBT([say(f"{verb} par "), {"selector": AUTHOR, "color": YELLOW}])
    )
    F(
        "phrase",
        *lasts(SENTENCE),
        f"$data modify storage {ST} vu.p0 set from storage {ST} h.h$(h).t$(s)",
        show(0, f"from storage {ST} vu.p0"),
        f"execute if entity {AUTHOR} run tellraw {here} "
        + SNBT(["", say("   ✎ "), {"selector": AUTHOR, "color": YELLOW}, say(" : "), held("vu.p0")]),
        f"execute if entity {AUTHOR} run {by('Écrit')}",
        sound(here, "item.book.page_turn", 1, 1),
    )
    F(
        "image",
        *lasts(PICTURE),
        f"$execute unless data storage {ST} h.h$(h).d$(s) run return run {call('passe')}",
        f"$execute in {DIM} run function {NS}:{i}/sort_$(h)_$(a) {{p:0}}",
        f"execute if entity {AUTHOR} run tellraw {here} "
        + SNBT(["", say("   ❀ "), {"selector": AUTHOR, "color": YELLOW}, say(" en a fait ce dessin")]),
        f"execute if entity {AUTHOR} run {by('Dessiné')}",
        sound(here, "entity.experience_orb.pickup", 0.7, 1.3),
    )
    F("passe", f"scoreboard players set {n('c')} 1")  # nothing was painted there
    F(
        "aime",
        f"execute if score {n('k')} matches ..0 run return 0",
        "execute if score @s mj_te_pret matches 1 run return run "
        + bar({"text": "Tu as déjà donné ton cœur.", "color": GREY}),
        "execute if entity @s[tag=mj_te_auteur] run return run "
        + bar({"text": "C'est le tien !", "color": GREY}),
        f"execute unless entity {AUTHOR} run return 0",
        "scoreboard players set @s mj_te_pret 1",
        f"scoreboard players add {AUTHOR} mj_te_pts 1",
        bar([{"text": "❤ ", "color": RED}, say("pour ", "white"), {"selector": AUTHOR, "color": YELLOW}]),
        "particle heart ~ ~2 ~ 0.4 0.3 0.4 0 5 force",
        sound(here, "entity.experience_orb.pickup", 0.5, 1.7),
    )
    F(
        "podium",
        f"scoreboard players set {n('e')} 0",
        show(0, 'value ""'),
        "scoreboard players set #a mj_n 0",
        f"scoreboard players operation #a mj_n > {P} mj_te_pts",
        # no heart at all: nobody has won, and it was fun all the same
        f"execute if score #a mj_n matches ..0 run {call('sans')}",
        f"execute if score #a mj_n matches 1.. run {call('gagne')}",
        call("fin"),
    )
    F("sans", *title(here, "fin du téléphone", "aucun coup de cœur, mais de beaux souvenirs", stay=90))
    F(
        "gagne",
        f"execute as {P} run {call('rang')}",
        f"tag {P} add mj_te_classe",
        *title(
            here,
            [{"selector": "@a[tag=mj_te_joue,scores={mj_place=1}]", "color": YELLOW, "bold": True}],
            "a eu le plus de coups de cœur !",
            stay=100,
        ),
        tell(here, say("Les coups de cœur :", YELLOW)),
        *[
            f"execute as @a[tag=mj_te_joue,scores={{mj_place={k}}}] run tellraw {here} "
            + SNBT(
                [
                    "",
                    say("   "),
                    count("@s", "mj_place", YELLOW),
                    say(". "),
                    me,
                    say("  "),
                    count("@s", "mj_te_pts"),
                    say(" ❤", RED),
                ]
            )
            for k in places
        ],
    )
    F(
        "rang",  # 1 + how many did better
        "scoreboard players operation #p mj_n = @s mj_te_pts",
        "scoreboard players set #b mj_n 1",
        f"execute as {P} if score @s mj_te_pts > #p mj_n run scoreboard players add #b mj_n 1",
        "scoreboard players operation @s mj_place = #b mj_n",
    )
    F(
        "fin",
        f"scoreboard players set {n('e')} 0",
        f"execute as {P} run function {NS}:toile/pose",
        f"clear {P} writable_book",
        f"clear {P} written_book",
        f"function {NS}:phase/{i}_3",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")
    F(
        "deserte",
        tell(here, say("Il n'y a plus assez de monde pour continuer.", "white")),
        call("sans"),
        call("fin"),
    )

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_te_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute as {P} at @s if entity @s[y=-64,dy={g['low'] + 64}] run {call('retour')}",
        f"execute if score {n('e')} matches 0 run return 0",
        f"execute as {P} at @s run {call('bouton')}",
        f"execute {state(WRITE)} if score {n('c')} matches {20 * WARNING} run {call('alerte')}",
        f"scoreboard players remove {n('c')} 1",
        *[
            f"execute if score {n('e')} matches {WRITE}..{DRAW} if score {n('c')} matches {20 * k} run "
            + sound(P, "block.note_block.hat", 1, 1.4)
            for k in (5, 4, 3, 2, 1)
        ],
        f"execute if score {n('c')} matches ..0 run {call('passage')}",
    )
    F(
        "passage",
        f"execute {state(WRITE)} run return run {call('fin_ecrire')}",
        f"execute {state(DRAW)} run return run {call('fin_dessiner')}",
        f"execute {state(REVEAL)} run {call('scene')}",
    )
    F(
        "alerte",
        "title @a[tag=mj_te_joue,scores={mj_te_pret=0}] actionbar "
        + SNBT(say(f"Plus que {WARNING} secondes : ferme ton livre avec « Terminé » !", RED)),
        sound("@a[tag=mj_te_joue,scores={mj_te_pret=0}]", "block.note_block.bell", 1, 0.8),
    )
    F("retour", f"execute {state(REVEAL)} run return run {call('gradin')}", call("atelier"))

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
        f"execute store result score {n('la')} if entity {P}",
        f"execute if score {n('e')} matches {WRITE}..{DRAW} as @a[tag=mj_te_joue,scores={{mj_te_pret=1}}] unless score @s mj_retour matches 1.. run "
        + bar(
            [
                say("✔ C'est prêt, on attend les autres : ", GREEN),
                count(f"#{i}_prets"),
                say("/"),
                count(f"#{i}_la"),
            ]
        ),
        *[
            f"execute {state(DRAW)} as @a[tag=mj_te_joue,scores={{mj_te_id={k},mj_te_pret=0}}] unless score @s mj_retour matches 1.. run "
            + bar([say("Dessine : "), held(f"vu.p{k}")])
            for k in places
        ],
        f"execute if score {n('e')} matches {WRITE}..{DRAW} run {call('compte')}",
        f"execute {game} if score {n('la')} matches ..1 run {call('deserte')}",
    )
    F(
        "oublie",  # out of the game, whatever the reason
        f"execute if entity @s[tag=mj_te_joue] run function {NS}:toile/pose",
        *[f"tag @s remove mj_te_{k}" for k in marks],
    )
    F("sort", call("oublie"), "effect clear @s", "scoreboard players reset @s mj_te_id")
    ideas = ",".join(SNBT(text) for text in idees.IDEAS)
    spots = [f"p{k}:{spot(c)}" for k, c in {**at, 0: g["screen"]}.items()]
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[
            f"scoreboard objectives add mj_te_{k} dummy" for k in ("id", "pts", "pret", "b", "ecrit", "peint")
        ]
        + [
            f"data modify storage {ST} idees set value [{ideas}]",
            f"data modify storage {ST} toiles set value {{{','.join(spots)}}}",
        ],
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_te_pts")]
