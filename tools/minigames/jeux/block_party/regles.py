"""Block Party: the rules, as functions of the data pack. The place is drawn by estrade.py, the floors by motifs.py.

The music plays, then stops: a colour is called, and the rest of the floor goes. Each round is shorter, on
floors where the colours are nearer. From the fifth one on, some rounds have a trap. Whoever falls is out;
those who fall together share a place. Alone, it is a training that keeps the best number of rounds.
"""

from jeux.block_party.estrade import carpet
from jeux.block_party.motifs import COLOURS, NAMES, SIDE, floors
from moteur.commun import GR
from rendu.hud import pill, raw, row, seg

DANCE, CALL, FALL = 1, 2, 3
WORD, INSIDE_OUT, QUICK = 1, 2, 3  # the traps
FIRST_TRAP = 5
HOLE = 44  # ticks without a floor
# From this round on: ticks to reach the colour
TIMES = ((1, 110), (3, 90), (5, 76), (7, 64), (9, 54), (11, 46), (13, 40), (16, 34))
REACT, STEP, ACROSS = 9, 0.28, 0.8  # a player starts after that, runs that fast, and cuts across the blocks
AGAIN = 2  # rounds played again when nobody is left
ROSE, GREY, YELLOW, GREEN, RED = "#ff9ecf", "gray", "#ffd65c", "#9be37a", "#ff7a7a"

# The tune: 64 steps, in the scale of the festivals (D E G A B). 0 is the lowest note of a note block.
_ = None
FLUTE = (
    [15, _, _, 15, 17, _, 15, _, 13, _, 10, _, 13, _, _, _]
    + [8, _, 10, _, 13, _, 15, _, 17, _, 15, 13, 10, _, _, _]
    + [20, _, _, 17, 15, _, 17, _, 20, _, 22, _, 20, _, 17, _]
    + [15, _, 13, 10, 8, _, 10, _, 13, _, 10, _, 8, _, _, 8]
)
BASS = [8, _, _, _, _, _, 8, _, 3, _, _, _, 5, _, _, _] * 2 + [
    1,
    _,
    _,
    _,
    _,
    _,
    1,
    _,
    3,
    _,
    _,
    _,
    5,
    _,
    3,
    _,
] * 2
STRINGS = [_, _, 13, _, _, _, 17, _, _, _, 15, _, _, _, 20, _]
DRUM = (0, 3, 6, 8, 11, 14)
RATTLE = (2, 4, 7, 10, 12, 13, 15)


def when(i):
    """What makes the bar change: the training, then a colour just called."""
    return f"if score #{i}_seul mj_n matches 1", f"if score #{i}_e mj_n matches {CALL}"


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    alone, called = when(i)
    rounds = pill("musique", seg("Manche ", GR), raw("$(a)", "#ff8fe0"))
    lives = pill("coeur", *kit.left("#ff8a8a", " en piste"))
    run = pill("sablier", seg("Cours ! ", GR), raw("$(s1)", "#ffd65c"))
    train = pill("coeur", seg("Entraînement", "#ff8fe0"))
    return [
        ("", row(rounds, lives)),
        (f"execute {called} run ", row(rounds, lives, run)),
        (f"execute {alone} run ", row(rounds, train)),
        (f"execute {alone} {called} run ", row(rounds, train, run)),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    DIM = f"{NS}:arenes"
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    P = "@a[tag=mj_bp_joue]"
    DOWN = "@a[tag=mj_bp_tombe]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    alone = f"if score {n('seul')} matches 1"
    game = f"if score {n('seul')} matches 0"
    say = lambda text, col=GREY: {"text": text, "color": col, "bold": False}
    me = {"selector": "@s", "color": "white", "bold": True}
    number = lambda score, who="@s", col="white": {
        "score": {"name": who, "objective": score},
        "color": col,
        "bold": True,
    }
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )

    def title(sel, big, small, col=ROSE, stay=40, soon=5):
        big = big if isinstance(big, (dict, list)) else {"text": SC(big), "color": col, "bold": True}
        small = small if isinstance(small, (dict, list)) else {"text": small, "color": "white"}
        return [
            f"title {sel} times {soon} {stay} 8",
            f"title {sel} subtitle " + SNBT(small),
            f"title {sel} title " + SNBT(big),
        ]

    x, y, z = g["floor_at"]
    whole = f"{x} {y} {z} {x + SIDE - 1} {y} {z + SIDE - 1}"
    until = lambda table, k: str(table[k + 1][0] - 1) if k + 1 < len(table) else ""
    by_round = lambda table: [
        (f"if score {n('manche')} matches {low}..{until(table, k)}", v) for k, (low, v) in enumerate(table)
    ]
    made = floors()
    for k, (_far, _i, pattern) in enumerate(made, 1):
        file = kit.structure(f"bal/{k}")
        file.write_bytes(carpet(pattern, NAMES))
    near = lambda ticks: sum(far * ACROSS <= (ticks - REACT) * STEP for far, *_ in made)
    assert all(near(ticks) >= 4 for _, ticks in TIMES), [near(t) for _, t in TIMES]
    for k, name in enumerate(NAMES, 1):
        kit.data(
            f"tags/block/bal/sauf_{name}.json",
            {"values": [f"minecraft:{o}_concrete" for o in NAMES if o != name]},
        )

    # ------------------------------------------------------------------ start
    keep = ("t", "seul", "e", "c", "manche", "coul", "ruse", "motif", "rejoue", "id", "note", "temps")
    F(
        "pret",
        *[f"scoreboard players set {n(k)} 0" for k in keep],
        f"schedule clear {NS}:{i}/sortie",
        f"execute in {DIM} run {call('ecran_0')}",
        f"execute in {DIM} run place template {NS}:bal/{len(made)} {x} {y} {z}",
    )
    F("depart", call("pret"), *[f"tag @a remove mj_bp_{k}" for k in ("joue", "tombe", "classe", "regarde")])
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches 1 run scoreboard players set {n('seul')} 1",
        f"execute as @a[tag=mj_vivant_{i},sort=random] run {call('entre')}",
        f"scoreboard players set {n('bat')} 3",
        *title(P, "block party", "danse, puis cours sur la bonne couleur !", stay=60),
        f"execute {alone} run "
        + tell(here, say("Entraînement : la partie commence dès qu'un ami arrive.", "white")),
        call("danse"),
        f"scoreboard players add {n('c')} 40",
    )
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        f"scoreboard players operation @s mj_bp_id = {n('id')}",
        "scoreboard players set @s mj_bp_manche 0",
        "tag @s add mj_bp_joue",
        "team join mj_course @s",  # nobody pushes anybody
        *[
            f"execute if score @s mj_bp_id matches {k} in {DIM} run tp @s {a} {b} {c} facing {x + SIDE // 2} {y + 2} 0"
            for k, (a, b, c) in enumerate(g["dance"], 1)
        ],
    )
    F(
        "place",  # out: on the gallery, among the stalls
        *[
            f"execute if score @s mj_bp_id matches {k} in {DIM} run tp @s {a} {b} {c} facing {x + SIDE // 2} {y} 0"
            for k, (a, b, c) in enumerate(g["seats"], 1)
        ],
    )
    F(
        "arrive",  # somebody enters while the game is on
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute {alone} if score {n('p')} matches 2 run return run {call('rejoint')}",
        "tag @s add mj_bp_regarde",
        *title("@s", "tu regardes", "tu danseras à la prochaine partie"),
    )
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        tell(here, me, say(" arrive : la partie commence !")),
        call("depart"),
    )

    # ------------------------------------------------------------------ one round
    F(
        "sol",
        *[
            f"execute {test} store result score {n('motif')} run random value 1..{near(ticks)}"
            for test, ticks in by_round(TIMES)
        ],
        *[
            f"execute if score {n('motif')} matches {k} run place template {NS}:bal/{k} {x} {y} {z}"
            for k in range(1, len(made) + 1)
        ],
    )
    F(
        "danse",
        f"scoreboard players add {n('manche')} 1",
        f"execute if score {n('manche')} matches 8.. run scoreboard players set {n('bat')} 2",
        f"execute in {DIM} run {call('sol')}",
        f"execute in {DIM} run {call('ecran_0')}",
        f"scoreboard players set {n('ruse')} 0",
        f"effect clear {P} speed",
        *[f"item replace entity {P} hotbar.{k} with air" for k in range(8)],
        f"scoreboard players set {n('e')} {DANCE}",
        f"execute store result score {n('c')} run random value 60..130",
    )
    F(
        "choisit",  # the music stops
        f"execute store result score {n('coul')} run random value 1..{len(NAMES)}",
        f"execute if score {n('manche')} matches {FIRST_TRAP}.. store result score {n('ruse')} run random value 1..7",
        f"execute if score {n('ruse')} matches 4.. run scoreboard players set {n('ruse')} 0",
        *[f"execute {test} run scoreboard players set {n('c')} {ticks}" for test, ticks in by_round(TIMES)],
        f"execute if score {n('ruse')} matches {QUICK} run {call('vite')}",
        f"scoreboard players set {n('e')} {CALL}",
        *[
            f"execute if score {n('ruse')} matches {test} if score {n('coul')} matches {k} in {DIM} run {call(f'{kind}_{k}')}"
            for test, kind in ((0, "couleur"), (WORD, "piege"), (INSIDE_OUT, "envers"), (QUICK, "couleur"))
            for k in range(1, len(NAMES) + 1)
        ],
        sound(here, "block.bell.use", 1, 1.2),
        sound(here, "block.note_block.pling", 1, 1.6),
    )
    F(
        "vite",  # faster legs, less time
        f"scoreboard players operation {n('c')} *= #3 mj_n",
        f"scoreboard players operation {n('c')} /= #4 mj_n",
        f"effect give {P} speed 6 1 true",
        tell(here, say("Plus vite !", YELLOW)),
    )
    shows = lambda block: [f"fill {' '.join(map(str, box))} {block}" for box in g["screens"]]
    F("ecran_0", *shows("gray_concrete"))
    for k, name in enumerate(NAMES, 1):
        word, col = COLOURS[name]
        other = COLOURS[NAMES[(k + 3) % len(NAMES)]][1]
        F(
            f"couleur_{k}",
            *title(here, word, "sur cette couleur !", col, 60, 0),
            *[
                f'item replace entity {P} hotbar.{s} with {name}_concrete[custom_name={{text:"{word}",color:"{col}",italic:false}}]'
                for s in range(8)
            ],
            *shows(f"{name}_concrete"),
        )
        F(f"piege_{k}", *title(here, word, "lis le mot, pas sa couleur !", other, 60, 0))
        F(
            f"envers_{k}",
            *title(
                here, word, [say("à l'envers : ", RED), say("celle-ci va disparaître !", "white")], col, 60, 0
            ),
            *shows(f"{name}_concrete"),
        )
    F(
        "chute",
        *[
            f"execute unless score {n('ruse')} matches {INSIDE_OUT} if score {n('coul')} matches {k} run"
            f" fill {whole} air replace #{NS}:bal/sauf_{name}"
            for k, name in enumerate(NAMES, 1)
        ],
        *[
            f"execute if score {n('ruse')} matches {INSIDE_OUT} if score {n('coul')} matches {k} run"
            f" fill {whole} air replace minecraft:{name}_concrete"
            for k, name in enumerate(NAMES, 1)
        ],
        f"scoreboard players set {n('e')} {FALL}",
        f"scoreboard players set {n('c')} {HOLE}",
        sound(here, "entity.breeze.wind_burst", 0.8, 0.8),
        sound(here, "block.piston.contract", 1, 0.7),
    )
    F(
        "tombe",
        "tag @s remove mj_bp_joue",
        "tag @s add mj_bp_tombe",
        "particle cherry_leaves ~ ~6 ~ 0.6 0.6 0.6 0 20",
        call("place"),
        "effect clear @s speed",
        *[f"item replace entity @s hotbar.{k} with air" for k in range(8)],
        tell(here, me, say(" est tombé !", RED)),
        sound(here, "block.note_block.bass", 1, 0.7),
    )
    F(
        "juge",  # the floor comes back: who is still there?
        f"execute store result score #n mj_n if entity {P}",
        f"scoreboard players operation {P} mj_bp_manche = {n('manche')}",
        f"execute {alone} if score #n mj_n matches 0 run return run {call('bilan')}",
        f"execute {game} if score #n mj_n matches 0 if score {n('rejoue')} matches ..{AGAIN - 1} if entity {DOWN} run return run {call('rejoue')}",
        f"execute {game} if score #n mj_n matches 0 run return run {call('ensemble')}",
        call("classe"),
        f"execute {game} if score #n mj_n matches 1 run return run {call('gagne')}",
        f"scoreboard players set {n('rejoue')} 0",
        call("danse"),
    )
    F(
        "classe",
        f"scoreboard players operation {DOWN} mj_place = #n mj_n",
        f"scoreboard players add {DOWN} mj_place 1",
        f"execute {game} run tag {DOWN} add mj_bp_classe",
        f"execute {game} if entity {DOWN} run {call('elimine')}",
        f"tag {DOWN} remove mj_bp_tombe",
    )
    F("elimine", *title(DOWN, "éliminé !", "tu peux suivre la fin ou quitter avec le lit", RED))
    F(
        "rejoue",  # nobody left: those who fell last come back
        f"scoreboard players add {n('rejoue')} 1",
        *title(here, "tous tombés !", "les derniers rejouent la manche", YELLOW),
        f"tag {DOWN} add mj_bp_joue",
        f"tag {DOWN} remove mj_bp_tombe",
        f"scoreboard players remove {n('manche')} 1",
        call("danse"),
        f"execute as {P} run {call('revient')}",
        f"scoreboard players add {n('c')} 30",
    )
    F(
        "revient",
        *[
            f"execute if score @s mj_bp_id matches {k} in {DIM} run tp @s {a} {b} {c}"
            for k, (a, b, c) in enumerate(g["dance"], 1)
        ],
    )

    # ------------------------------------------------------------------ the end
    rounds = lambda: number("mj_bp_manche")
    F(
        "gagne",
        f"scoreboard players set {P} mj_place 1",
        f"tag {P} add mj_bp_classe",
        *title(here, [{"selector": P, "color": YELLOW, "bold": True}], "gagne la Block Party !", stay=90),
        f"execute as {P} at @s run particle firework ~ ~2 ~ 1 1 1 0.15 80",
        f"execute as {P} run " + tell(here, me, say(" gagne après "), rounds(), say(" manches !")),
        call("fin"),
    )
    F(
        "ensemble",  # they fell together once too often
        f"scoreboard players set {DOWN} mj_place 1",
        f"tag {DOWN} add mj_bp_classe",
        *title(here, "ex aequo !", [{"selector": DOWN, "color": YELLOW, "bold": True}], stay=90),
        call("fin"),
    )
    F(
        "bilan",
        f"execute as {playing} run {call('note_finale')}",
        call("fin"),
    )
    F(
        "note_finale",
        tell(
            "@s", say("Entraînement fini. Manches réussies : "), number("mj_bp_manche", col=YELLOW), say(".")
        ),
        *title(
            "@s",
            "fin de l'entraînement",
            [say("manches réussies : ", "white"), number("mj_bp_manche", col=YELLOW)],
            stay=80,
        ),
    )
    F(
        "fin",
        f"scoreboard players set {n('e')} 0",
        f"function {NS}:phase/{i}_3",
        f"effect clear {P} speed",
        *[f"item replace entity {here} hotbar.{k} with air" for k in range(8)],
        # who won stands on a whole floor again
        f"execute in {DIM} run place template {NS}:bal/{len(made)} {x} {y} {z}",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")

    # ------------------------------------------------------------------ the music
    play = lambda what, note, vol: (
        f"playsound minecraft:block.note_block.{what} record @s ~ ~ ~ {vol} {2 ** ((note - 12) / 12):.4f}"
    )
    for k in range(64):
        s = k % 16
        F(
            f"note/{k}",
            *([play("flute", FLUTE[k], 0.9)] if FLUTE[k] is not None else []),
            *([play("bit", FLUTE[k], 0.25)] if FLUTE[k] is not None and k >= 32 else []),
            *([play("bass", BASS[k], 0.9)] if BASS[k] is not None else []),
            *([play("guitar", STRINGS[s], 0.5)] if STRINGS[s] is not None else []),
            *([play("basedrum", 6 if s in (0, 8) else 10, 1)] if s in DRUM else []),
            *([play("hat", 14 if s % 4 else 18, 0.5)] if s in RATTLE else []),
            *([play("cow_bell", 17 if s % 8 else 22, 0.3)] if s % 4 == 0 else []),
        )
    F(
        "musique",
        f"scoreboard players remove {n('temps')} 1",
        f"execute if score {n('temps')} matches 1.. run return 0",
        f"scoreboard players operation {n('temps')} = {n('bat')}",
        f"execute store result storage {NS}:{i} a.n int 1 run scoreboard players get {n('note')}",
        f"function {NS}:{i}/joue_note with storage {NS}:{i} a",
        f"scoreboard players add {n('note')} 1",
        f"execute if score {n('note')} matches 64.. run scoreboard players set {n('note')} 0",
        # the whole festival beats time
        f"execute if score {n('note')} matches 1 as {P} at @s run particle note ~ ~2.3 ~ 0.3 0.1 0.3 1 3",
    )
    F("joue_note", f"$execute as {here} at @s run function {NS}:{i}/note/$(n)")

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_bp_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute if score {n('e')} matches 0 run return 0",
        f"execute if score {n('e')} matches {DANCE} run {call('musique')}",
        f"execute as {P} at @s if entity @s[y=-64,dy={g['low'] + 64}] run {call('tombe')}",
        f"scoreboard players remove {n('c')} 1",
        f"execute if score {n('c')} matches 1.. run return 0",
        f"execute if score {n('e')} matches {DANCE} run return run {call('choisit')}",
        f"execute if score {n('e')} matches {CALL} in {DIM} run return run {call('chute')}",
        call("juge"),
    )

    # ------------------------------------------------------------------ once a second
    F(
        "horloge",  # s: the time left to reach the colour, for the bar
        "scoreboard players set #m mj_n 0",
        f"scoreboard players operation #s mj_n = {n('c')}",
        "execute if score #s mj_n matches ..0 run scoreboard players set #s mj_n 0",
        "scoreboard players add #s mj_n 19",
        "scoreboard players operation #s mj_n /= #20 mj_n",
        f"effect give {P} saturation 2 0 true",  # hungry players cannot sprint
        f"execute if score {n('e')} matches {CALL} run " + sound(here, "block.note_block.hat", 1, 1.4),
        "execute as @a[tag=mj_bp_joue] unless score @s mj_retour matches 1.. run "
        + bar(say("Manche ", "white"), number("mj_n", f"#{i}_manche", ROSE)),
    )
    F("oublie", *[f"tag @s remove mj_bp_{k}" for k in ("joue", "tombe", "classe", "regarde")])
    F("sort", call("oublie"), "effect clear @s speed", "scoreboard players reset @s mj_bp_id")
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[f"scoreboard objectives add mj_bp_{k} dummy" for k in ("id", "manche")],
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_bp_manche")]
