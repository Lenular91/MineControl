"""Dé à coudre: the rules, as functions of the data pack. The place is drawn by bassin.py.

The players jump one after the other. Where one falls in the water, a block of their colour takes its
place; whoever misses loses a life, and starts with only one. A jump into a hole of a single block (a « dé à coudre ») gives one
back. The last one with a life wins; alone, it is a training.
"""

from moteur.commun import GR
from rendu.hud import pill, raw, row, seg

TURN, PAUSE = 1, 2
JUMP = 12  # seconds to jump
AIR = 5  # more seconds for the fall
REST = 24  # ticks between two jumps
MOST = 5  # lives
ROOM = ((2, 2), (6, 1), (99, 0))  # first pool, in the sizes of bassin.py
COLOURS = [
    f"{c}_concrete"
    for c in "red light_blue lime yellow magenta orange cyan pink blue green purple white brown gray black light_gray".split()
] + ["emerald_block", "lapis_block", "copper_block", "amethyst_block"]
TROPHY = "gold_block"
ROSE, GREY, YELLOW, GREEN, RED = "#ff9ecf", "gray", "#ffd65c", "#9be37a", "#ff7a7a"


def when(i):
    """What makes the bar change: training, then somebody about to jump."""
    return f"if score #{i}_seul mj_n matches 1", f"if score #{i}_e mj_n matches {TURN}"


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    alone, turn = when(i)
    lives = pill("coeur", *kit.left("#ff8a8a", " en vie"))
    jump = pill("sablier", seg("Saut dans ", GR), raw("$(s1)", "#ffd65c"))
    train = pill("goutte", seg("Entraînement", "#5fe0c8"))
    return [
        ("", row(lives)),
        (f"execute {turn} run ", row(lives, jump)),
        (f"execute {alone} run ", row(train)),
        (f"execute {alone} {turn} run ", row(train, jump)),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    DIM = f"{NS}:arenes"
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    P = "@a[tag=mj_dc_joue]"
    J = "@a[tag=mj_dc_saute]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    alone = f"if score {n('seul')} matches 1"
    game = f"if score {n('seul')} matches 0"
    say = lambda text, col=GREY: {"text": text, "color": col, "bold": False}
    me = {"selector": "@s", "color": "white", "bold": True}
    who = {"selector": J, "color": "white", "bold": True}
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )
    lives = [{"score": {"name": "@s", "objective": "mj_dc_vies"}, "color": RED, "bold": True}, say(" ♥", RED)]

    def title(sel, big, small, col=ROSE, stay=40):
        big = big if isinstance(big, (dict, list)) else {"text": SC(big), "color": col, "bold": True}
        small = small if isinstance(small, (dict, list)) else {"text": small, "color": "white"}
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT(small),
            f"title {sel} title " + SNBT(big),
        ]

    cx, y, deep = g["pool"]
    low = y - deep + 1
    bx, by, bz = g["board"]
    sizes = g["sizes"]
    pick = lambda table, what: [
        f"execute if score #n mj_n matches {a + 1}..{b} run scoreboard players set {what} {v}"
        for a, (b, v) in zip([0] + [b for b, _ in table], table)
    ]

    # ------------------------------------------------------------------ start
    keep = ("t", "seul", "e", "c", "tour", "id", "libre", "bassin")
    F("pret", *[f"scoreboard players set {n(k)} 0" for k in keep], f"schedule clear {NS}:{i}/sortie")
    F("depart", call("pret"), *[f"tag @a remove mj_dc_{k}" for k in ("joue", "saute", "classe", "regarde")])
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches 1 run scoreboard players set {n('seul')} 1",
        f"execute as @a[tag=mj_vivant_{i},sort=random] run {call('entre')}",
        f"scoreboard players set {P} mj_dc_vies 1",  # a single chance
        *pick(ROOM, n("bassin")),
        call("remplit"),
        *title(P, "dé à coudre", "saute dans l'eau, chacun son tour", stay=50),
        f"execute {alone} run "
        + tell(here, say("Entraînement : la partie commence dès qu'un ami arrive.", "white")),
        f"scoreboard players set {n('e')} {PAUSE}",
        f"scoreboard players set {n('c')} 60",
    )
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        f"scoreboard players operation @s mj_dc_id = {n('id')}",
        "scoreboard players set @s mj_dc_sauts 0",
        "tag @s add mj_dc_joue",
        "team join mj_course @s",  # nobody pushes anybody
        call("place"),
    )
    F(
        "place",  # each their own seat around the pool
        *[
            f"execute if score @s mj_dc_id matches {k} in {DIM} run tp @s {a} {b} {c} facing {cx + 0.5} {y} 0.5"
            for k, (a, b, c) in enumerate(g["seats"], 1)
        ],
    )
    F(
        "remplit",  # the pool of the moment, full of water again
        f"scoreboard players set {n('libre')} 0",
        *[
            f"execute if score {n('bassin')} matches {k} in {DIM} run {call(f'bassin_{k}')}"
            for k in range(len(sizes))
        ],
    )
    full = {}
    for x, z in sizes[0]:
        full.setdefault(z, []).append(x)
    for k, size in enumerate(sizes):
        rows = {}
        for x, z in size:
            rows.setdefault(z, []).append(x)
        F(
            f"bassin_{k}",
            *(
                [f"fill {min(xs)} {low} {z} {max(xs)} {y} {z} smooth_stone" for z, xs in full.items()]
                if k
                else []
            ),
            *[f"fill {min(xs)} {low} {z} {max(xs)} {y} {z} water" for z, xs in rows.items()],
            f"scoreboard players set {n('libre')} {len(size)}",
        )
    F(
        "arrive",  # somebody enters while the game is on
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute {alone} if score {n('p')} matches 2 run return run {call('rejoint')}",
        "tag @s add mj_dc_regarde",
        *title("@s", "tu regardes", "tu joueras à la prochaine partie"),
    )
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        tell(here, me, say(" arrive : la partie commence !")),
        call("depart"),
    )

    # ------------------------------------------------------------------ one turn
    F(
        "suivant",  # the next number, then the first again
        "tag @a remove mj_dc_saute",
        f"execute if score {n('libre')} matches ..0 run {call('plein')}",
        "scoreboard players set #a mj_n 99",
        f"execute as {P} if score @s mj_dc_id > {n('tour')} run scoreboard players operation #a mj_n < @s mj_dc_id",
        f"execute if score #a mj_n matches 99 run scoreboard players operation #a mj_n < {P} mj_dc_id",
        f"scoreboard players operation {n('tour')} = #a mj_n",
        f"execute as {P} if score @s mj_dc_id = #a mj_n run tag @s add mj_dc_saute",
        f"scoreboard players set {n('e')} {TURN}",
        f"scoreboard players set {n('c')} {20 * JUMP}",
        f"execute in {DIM} run tp {J} {bx} {by} {bz} 0 20",
        f"effect give {J} saturation 2 0 true",  # hungry players cannot sprint
        *title(J, "à toi !", "saute dans l'eau", GREEN, 25),
        sound(J, "block.note_block.pling", 1, 1.6),
    )
    F(
        "plein",
        f"execute unless score {n('bassin')} matches {len(sizes) - 1}.. run scoreboard players add {n('bassin')} 1",
        call("remplit"),
        tell(here, say("Le bassin est plein : on recommence, en plus petit !", YELLOW)),
        sound(here, "block.bell.use", 1, 1),
    )
    ground = 'predicate {condition:"entity_properties",entity:"this",predicate:{flags:{is_on_ground:true}}}'
    F(
        "saut",  # as the player who jumps
        "execute if block ~ ~ ~ water align xz positioned ~.5 ~ ~.5 run return run " + call("reussi"),
        f"execute if entity @s[y=-64,dy={by + 62}] if {ground} run return run {call('rate')}",
        f"execute if entity @s[y=-64,dy=90] run return run {call('rate')}",  # past the ground
        # still on the board when the time is up
        f"execute if score {n('c')} matches ..0 unless entity @s[y=-64,dy={by + 62}] run return run {call('tard')}",
        f"execute if score {n('c')} matches ..-{20 * AIR} run return run {call('rate')}",
    )
    F(
        "reussi",  # at the middle of the cell, somewhere in the water
        f"execute positioned ~ {y} ~ run {call('pose')}",
        "scoreboard players add @s mj_dc_sauts 1",
        f"scoreboard players remove {n('libre')} 1",
        call("fini"),
    )
    F(
        "pose",
        "scoreboard players set #de mj_n 0",
        "execute unless block ~1 ~ ~ water unless block ~-1 ~ ~ water unless block ~ ~ ~1 water unless block ~ ~ ~-1 water"
        " run scoreboard players set #de mj_n 1",
        *[
            f"execute if score @s mj_dc_id matches {k} run fill ~ {low} ~ ~ {y} ~ {block}"
            for k, block in enumerate(COLOURS, 1)
        ],
        "particle splash ~ ~1 ~ 0.4 0.3 0.4 0.1 60",
        "particle cherry_leaves ~ ~2 ~ 0.6 0.6 0.6 0 12",
        f"playsound entity.player.splash.high_speed master {here} ~ ~ ~ 1 1.1",
        "execute if score #de mj_n matches 0 run return run " + tell(here, me, say(" est dans l'eau.")),
        f"setblock ~ {y} ~ {TROPHY}",
        "particle firework ~ ~2 ~ 0.3 0.6 0.3 0.12 50",
        f"execute if score @s mj_dc_vies matches ..{MOST - 1} run scoreboard players add @s mj_dc_vies 1",
        *title(here, "dé à coudre !", [me, say(" gagne une vie", "white")], YELLOW),
        tell(here, me, say(" réussit un dé à coudre et gagne une vie !", YELLOW)),
        f"function {NS}:profil/succes/goutte",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.4),
    )
    F("tard", tell(here, me, say(" n'a pas sauté à temps.")), call("perd"))
    F("rate", tell(here, me, say(" a raté l'eau !", RED)), call("perd"))
    F(
        "perd",
        "scoreboard players remove @s mj_dc_vies 1",
        "particle poof ~ ~0.5 ~ 0.3 0.3 0.3 0.05 20",
        sound(here, "block.note_block.bass", 1, 0.7),
        "execute if score @s mj_dc_vies matches 1.. run " + tell("@s", say("Il te reste "), *lives),
        f"execute if score @s mj_dc_vies matches ..0 run {call('dehors')}",
        call("fini"),
    )
    F(
        "dehors",
        "tag @s remove mj_dc_joue",
        f"execute store result score @s mj_place if entity {P}",
        "scoreboard players add @s mj_place 1",
        f"execute {game} run tag @s add mj_dc_classe",
        *title("@s", "éliminé !", "tu peux suivre la fin ou quitter avec le lit", RED),
        f"execute {game} run " + tell(here, me, say(" est éliminé.", RED)),
    )
    F(
        "fini",  # the jump is over, whatever its end
        "tag @s remove mj_dc_saute",
        call("place"),
        f"scoreboard players set {n('e')} {PAUSE}",
        f"scoreboard players set {n('c')} {REST}",
    )

    # ------------------------------------------------------------------ the end
    F(
        "gagne",
        f"scoreboard players set {P} mj_place 1",
        f"tag {P} add mj_dc_classe",
        *title(here, [{"selector": P, "color": YELLOW, "bold": True}], "gagne le dé à coudre !", stay=90),
        f"execute as {P} at @s run particle firework ~ ~2 ~ 1 1 1 0.15 80",
        f"execute as {P} run "
        + tell(
            here,
            me,
            say(" gagne ! Sauts réussis : "),
            {"score": {"name": "@s", "objective": "mj_dc_sauts"}, "color": "white"},
            say("."),
        ),
        call("fin"),
    )
    F(
        "bilan",
        f"execute as {playing} run "
        + tell(
            "@s",
            say("Entraînement fini. Sauts réussis : "),
            {"score": {"name": "@s", "objective": "mj_dc_sauts"}, "color": YELLOW, "bold": True},
            say("."),
        ),
        call("fin"),
    )
    F(
        "fin",
        f"scoreboard players set {n('e')} 0",
        f"function {NS}:phase/{i}_3",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_dc_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute if score {n('e')} matches 0 run return 0",
        f"scoreboard players remove {n('c')} 1",
        # who jumps may leave in the middle of the fall
        f"execute if score {n('e')} matches {TURN} unless entity {J} run return run {call('absent')}",
        f"execute if score {n('e')} matches {TURN} as {J} at @s run return run {call('saut')}",
        f"execute if score {n('c')} matches ..0 run {call('passe')}",
    )
    F("absent", f"scoreboard players set {n('e')} {PAUSE}", f"scoreboard players set {n('c')} {REST}")
    F(
        "passe",
        f"execute store result score #n mj_n if entity {P}",
        f"execute if score #n mj_n matches 0 run return run {call('bilan')}",
        f"execute {game} if score #n mj_n matches 1 run return run {call('gagne')}",
        call("suivant"),
    )

    # ------------------------------------------------------------------ once a second
    F(
        "horloge",  # s: the time left to jump, for the bar
        "scoreboard players set #m mj_n 0",
        f"scoreboard players operation #s mj_n = {n('c')}",
        "execute if score #s mj_n matches ..0 run scoreboard players set #s mj_n 0",
        "scoreboard players add #s mj_n 19",
        "scoreboard players operation #s mj_n /= #20 mj_n",
        f"execute unless score {n('e')} matches {TURN} run return 0",
        f"execute if score {n('c')} matches 1..100 as {J} at @s run playsound block.note_block.hat master @s ~ ~ ~ 1 1.4",
        "execute as @a[tag=mj_dc_joue,tag=!mj_dc_saute] unless score @s mj_retour matches 1.. run "
        + bar(who, say(" saute"), say("   •   tes vies : "), *lives),
        f"execute as {J} unless score @s mj_retour matches 1.. run "
        + bar(say("À toi de sauter !   ", GREEN), *lives),
    )
    F("oublie", *[f"tag @s remove mj_dc_{k}" for k in ("joue", "saute", "classe", "regarde")])
    F(
        "sort",
        call("oublie"),
        "scoreboard players reset @s mj_dc_id",
        "scoreboard players reset @s mj_dc_vies",
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[f"scoreboard objectives add mj_dc_{k} dummy" for k in ("id", "vies", "sauts")],
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_dc_sauts")]
