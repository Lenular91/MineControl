"""Hikabrain: the rules, as functions of the data pack. The map is drawn by passerelle.py.

Two teams, a wall of sandstone between them, one block wide. Touching the bed of the others is a point: everybody goes
back home, the wall is drawn again and a new round begins. Nothing is lost by dying, one comes back at once.
Alone, or with friends of the same team, it is a race against the clock to the bed on the other side.
"""

from outils.regles.duels import DIM, GREEN, TIME, Points, item, score_pills

GOAL = 5
MOST = 12 * 60  # seconds; then the next point wins if nobody leads
CLOSED = 3  # seconds behind the glass at the start of a round
GATE = "pink_stained_glass"
PAUSE = 2  # seconds to read who scored before the count


def pills(h, i):
    return score_pills(h, i, h.pill("pont", h.seg("Contre la montre", h.col)))


def rules(g, kit):
    d = Points(g, kit, goal=GOAL, wait=0)
    F, n, call, i, SNBT = d.F, d.n, d.call, d.i, d.SNBT
    d.zero += ["c", "chrono", "sec"]
    gate = lambda block: [
        f"execute in {DIM} run fill {' '.join(map(str, b['gate']))} {block}" for b in g["bases"]
    ]
    d.records("hika")

    F(
        "ouverture",
        *gate(GATE),
        f"scoreboard players set {n('c')} {20 * (CLOSED + PAUSE)}",
        *[
            f"execute {d.alone} {line[8:]}"
            for line in d.dare(
                "touche le lit d'en face le plus vite possible !",
                "touchez le lit d'en face le plus vite possible !",
            )
        ],
    )
    F(
        "dote",  # a whole set each time: nothing has to be found
        "clear @s",
        *[
            f"execute if score @s mj_eq matches {t.n} run item replace entity @s armor.{slot} with "
            + item(
                f"leather_{piece}",
                more=f'dyed_color={t.rgb},unbreakable={{}},enchantments={{"minecraft:binding_curse":1}},enchantment_glint_override=false',
            )
            for t in d.teams
            for slot, piece in (
                ("head", "helmet"),
                ("chest", "chestplate"),
                ("legs", "leggings"),
                ("feet", "boots"),
            )
        ],
        "item replace entity @s hotbar.0 with "
        + item(
            "iron_sword",
            more='unbreakable={},enchantments={"minecraft:sharpness":1},enchantment_glint_override=false',
        ),
        "item replace entity @s hotbar.1 with "
        + item(
            "iron_pickaxe",
            more='unbreakable={},enchantments={"minecraft:efficiency":2},enchantment_glint_override=false',
        ),
        "item replace entity @s hotbar.2 with " + item("golden_apple") + " 64",
        *[f"item replace entity @s hotbar.{k} with " + item("sandstone") + " 64" for k in range(3, 8)],
        "item replace entity @s inventory.0 with " + item("sandstone") + " 64",
        call("lit_sortie"),
    )
    for hook in ("butin", "perd"):
        F(hook, "# nothing is taken by a death")
    F(
        "manche",  # a new round: everybody home, the path as it was
        f"scoreboard players set {n('e')} 1",
        f"scoreboard players set {n('c')} {20 * (CLOSED + PAUSE)}",
        f"scoreboard players set {n('chrono')} 0",
        *gate(GATE),
        call("nettoie"),
        f"scoreboard players set {n('sale')} 1",
        f"execute as {d.up} at @s run {call('revient')}",
    )
    F("marque", call("manche"))
    beds = [
        "x={},y={},z={},dx=1,dy=1,dz=0".format(min(b["bed"][0][0], b["bed"][1][0]), *b["bed"][0][1:])
        for b in g["bases"]
    ]
    count = lambda k, col: [
        f"title {d.up} times 0 25 5",
        f'title {d.up} subtitle ""',
        f"title {d.up} title " + SNBT({"text": str(k), "color": col, "bold": True}),
        d.sound(d.up, "block.note_block.pling", 1, 0.8),
    ]
    F(
        "jeu",  # every tick
        f"execute if score {n('e')} matches 1 run return run {call('ferme')}",
        f"execute {d.alone} run scoreboard players add {n('chrono')} 1",
        *[
            f"execute if score {n('e')} matches 2 {d.game} in {DIM} as @a[tag=mj_{i},tag=mj_pv,scores={{mj_eq={t.n}}},{beds[2 - t.n]},limit=1] run tag @s add mj_but"
            for t in d.teams
        ],
        f"execute if entity @a[tag=mj_{i},tag=mj_but] run {call('buts')}",
        *[
            f"execute if score {n('e')} matches 2 {d.alone} in {DIM} as @a[tag=mj_{i},tag=mj_pv,scores={{mj_eq={t.n}}},{beds[2 - t.n]},limit=1] at @s run return run {call('touche')}"
            for t in d.teams
        ],
    )
    F(
        "buts",  # both beds may be touched in the same tick: a point goes to each team
        *[
            f"execute as @a[tag=mj_{i},tag=mj_but,scores={{mj_eq={t.n}}}] at @s run {call(f'point_{t.n}')}"
            for t in d.teams
        ],
        f"tag @a[tag=mj_{i}] remove mj_but",
    )
    F(
        "ferme",  # behind the glass
        *[
            f"execute if score {n('c')} matches {20 * k} run {line}"
            for k, col in ((3, "red"), (2, "gold"), (1, "yellow"))
            for line in count(k, col)
        ],
        f"scoreboard players remove {n('c')} 1",
        f"execute if score {n('c')} matches ..0 run {call('part')}",
    )
    F(
        "part",
        f"scoreboard players set {n('e')} 2",
        *gate("air"),
        *d.title(d.up, "c'est parti !", g["duel"]["goal"], GREEN, 20, 0),
        d.sound(d.up, "block.note_block.pling", 1, 1.6),
    )
    F(
        "touche",  # alone, or all in the same team: how long it took
        f"scoreboard players operation #u mj_n = {n('chrono')}",
        f"function {d.NS}:duel/temps",
        *d.title(d.here, "lit touché !", TIME, GREEN, 40),
        d.tell(d.here, d.me, d.text(" touche le lit en "), TIME, d.text(".")),
        f"execute as {d.P} run {call('record')}",
        d.sound(d.here, "entity.player.levelup", 0.8, 1.2),
        call("manche"),
    )
    F(
        "horloge",  # m and s: the time left, for the bar
        f"scoreboard players add {n('sec')} 1",
        call("presence"),
        *d.time_left(MOST),
    )
    d.second.insert(0, f"execute {d.on} run {call('horloge')}")
    return d.lines()


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return kit.fights + [
        f"{kit.won}if score @s mj_eq matches {t} if score #{g['id']}_pts_{3 - t} mj_n matches 0"
        f" run {kit.give('muraille')}"
        for t in (1, 2)
    ]
