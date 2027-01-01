"""Build Battle: the rules, as functions of the data pack (the garden is in jardins.py).

Everybody builds the same theme in creative mode, each in their own closed room, then all are taken from room to room
and give a mark. A creative player could break anything within reach: the walls are repaired from their copy, a few items
and most entities vanish at once, and out of the building time their arms are too short to touch a block.
"""

from jeux.build_battle.jardins import DEEP, GAP, PLOT, ROOF, Y
from moteur.commun import GR
from rendu import hud
from rendu.hud import pill, raw, row, seg

THREE = 3  # players; below, everybody builds for fun
FREE = 1800  # seconds
THEME, BUILD, PAUSE, VOTE, SHOW = range(1, 6)
LAST = {THEME: 8, BUILD: 300, PAUSE: 4, VOTE: 15, SHOW: 4}  # seconds of each state
ROSE, GREY, YELLOW, GREEN = "#ff9ecf", "gray", "#ffd65c", "#9be37a"
WALK = 1  # how far from their plot players go: up to the wall
SKY = 20  # how high they fly: what they place stays under the top of the walls
# Item, word, colour: worth 1 to 5
MARKS = [
    ("coal", "Nul", "#b0b0b8"),
    ("copper_ingot", "Moyen", "#ffab7a"),
    ("iron_ingot", "Bien", "#ffffff"),
    ("gold_ingot", "Très bien", "#ffd65c"),
    ("diamond", "Superbe", "#7fe3ff"),
]
SILENT = 3  # what a player who gives no mark is counted for
# Only letters that the pills know (hud.py)
THEMES = """
Un dragon|Une pagode|Un cerisier|Un sushi|Un samurai|Un torii|Un poisson|Un bateau pirate|Une fusée|Un robot
Un volcan|Une maison hantée|Un donut|Une glace|Un champignon|Un phare|Une voiture|Un train|Un avion|Un igloo
Une cabane|Une plage|Un moulin|Un pont|Un puits|Une grotte|Un marché|Une ferme|Un jardin zen|Un temple
Un chat|Un chien|Un panda|Un renard|Un lapin|Une tortue|Une araignée|Une baleine|Un dinosaure|Un papillon
Une fleur|Un cactus|Une citrouille|Un burger|Une pizza|Un ananas|Une pastèque|Un café|Un piano|Une guitare
Un trésor|Une couronne|Une épée|Un sablier|Un cadeau|Un bonhomme de neige|Un sapin|La lune|Un extraterrestre
Un monstre|Un fantôme|Une sirène|Un ninja|Un chevalier|Une bibliothèque|Un cirque|Une montgolfière|Un stade
"""
THEMES = [name for line in THEMES.strip().splitlines() for name in line.split("|")]
CALM = (
    "axolotl bee cat chicken cow fox frog goat horse llama ocelot panda parrot pig rabbit sheep turtle wolf"
)
KEPT = "player armor_stand item_frame glow_item_frame painting falling_block leash_knot"
KEPT += " block_display item_display text_display interaction marker"
PIECES = 8  # of the alley around a plot (jardins.py), repaired one after the other
# What leads out of the arena, or explodes whatever the game rules say
BANNED = (
    "end_crystal respawn_anchor end_portal_frame ender_eye dragon_egg tnt_minecart ender_pearl chorus_fruit"
)


def along(t):
    """A place by the walls of a room, from the middle; t goes from 0 to 4, once around."""
    far, step = PLOT + 1, (t % 1) * 2 - 1
    x, z = [(step, 1), (1, -step), (-step, -1), (-1, step)][int(t)]
    return x * far, z * far


def when(i):
    """What makes the bar change: free building, then the states."""
    at = lambda k: f"if score #{i}_e mj_n matches {k}"
    return f"if score #{i}_seul mj_n matches 1", {k: at(k) for k in LAST}


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    visit, states = when(i)
    what = pill("pinceau", raw("$(theme)", "#ffd65c"))
    count = lambda text: pill("sablier", seg(text, GR), *kit.time)
    votes = pill("oeil", seg("Notes ", GR), raw("$(a)", "white"), seg("/", GR), raw("$(b)", GR))
    return [
        ("", row(what)),
        (f"execute {states[1]} run ", row(what, count("Départ dans "))),
        (f"execute {states[2]} run ", row(what, kit.live)),
        (f"execute {states[4]} run ", row(what, votes, count(""))),
        (
            f"execute {visit} run ",
            row(
                pill(
                    "pinceau",
                    seg("Atelier libre ", "#ffd65c"),
                    raw(f"$({i})", "white"),
                    seg("/3", GR),
                ),
                kit.live,
            ),
        ),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM = f"{NS}:batir", f"{NS}:arenes"
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    B = "@a[tag=mj_bb_joue]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    state = lambda a, b=None: f"if score {n('e')} matches {a}" + (f"..{b}" if b else "")
    free = f"if score {n('seul')} matches 1"
    game = f"if score {n('seul')} matches 0"
    me = {"selector": "@s", "color": "white", "bold": True}
    theme = {"storage": ST, "nbt": "theme.nom", "interpret": True, "color": YELLOW, "bold": True}
    say = lambda text, col=GREY: {"text": text, "color": col, "bold": False}
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )

    def title(sel, big, small, col=ROSE, stay=50):
        big = big if isinstance(big, (dict, list)) else {"text": SC(big), "color": col, "bold": True}
        small = small if isinstance(small, (dict, list)) else {"text": small, "color": "white"}
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT(small),
            f"title {sel} title " + SNBT(big),
        ]

    plots = g["plots"]
    numbers = range(1, len(plots) + 1)
    kit.data(
        "tags/entity_type/chantier.json", {"values": [f"minecraft:{e}" for e in f"{KEPT} {CALM}".split()]}
    )
    kit.data("tags/entity_type/animaux.json", {"values": [f"minecraft:{e}" for e in CALM.split()]})
    kit.data("tags/item/interdits.json", {"values": [f"minecraft:{e}" for e in BANNED.split()]})
    w = g["half"]
    ground = f"x={g['x'] - w},y=30,z={-w},dx={2 * w},dy=200,dz={2 * w}"

    # ------------------------------------------------------------------ start
    keep = ("t", "seul", "k", "e", "c", "tour", "fini", "id", "voix", "votants")
    clean = [f"scoreboard players set {n(k)} 0" for k in keep]
    F("pret", *clean, f"schedule clear {NS}:{i}/sortie", f"schedule clear {NS}:{i}/fete")
    F(
        "depart",
        call("pret"),
        "team modify mj_batir nametagVisibility never",  # names show through walls
        f"tag {playing} remove mj_bb_joue",
        f"tag {playing} remove mj_bb_classe",
        f"tag {playing} remove mj_bb_regarde",
        "scoreboard players set #bb_net mj_n 0",
        call("nettoie"),
    )
    F(
        "nettoie",  # the plots of the last game, one after the other
        # while the map is being drawn, the copy is still the old one: try again later
        f"execute unless score #carte mj_n matches {kit.MAP} run return run schedule function {NS}:{i}/nettoie 20t",
        "scoreboard players add #bb_net mj_n 1",
        f"execute if score #bb_net mj_n matches 1 in {DIM} run kill @e[type=!player,{ground}]",
        *[
            f"execute if score #bb_net mj_n matches {2 * k - 1 + half} in {DIM} run {call(f'parcelle/{what}_{k}')}"
            for k in numbers
            for half, what in enumerate(("net", "tour"))
        ],
        f"execute if score #bb_net mj_n matches ..{2 * len(plots) - 1} run schedule function {NS}:{i}/nettoie 1t",
    )
    drawn = f"execute unless score #carte mj_n matches {kit.MAP} run return 0"
    p, r = PLOT, PLOT + GAP
    for k, (x, z) in enumerate(plots, 1):
        box = f"{x - p} %d {z - p} {x + p} %d {z + p}"
        wide = f"{x - r} %d {z - r} {x + r} %d {z + r}"
        F(
            f"parcelle/net_{k}",
            "fill " + box % (Y + 1, ROOF) + " air",
            "fill " + box % (Y - DEEP - 1, Y - DEEP - 1) + " stone",
            "fill " + box % (Y - DEEP, Y - 1) + " dirt",
            "fill " + box % (Y, Y) + " grass_block",
        )
        mend = [
            f"unless blocks {real} {back} all run clone {copy} {to}"
            for real, copy, to, back in g["strips"][k - 1]
        ]
        F(
            f"parcelle/tour_{k}",
            "fill " + wide % (ROOF + 1, ROOF + 10) + " air",
            *[f"execute {line}" for line in mend],
        )
        F(
            f"parcelle/haie_{k}",  # one side of the alley at a time
            *[f"execute if score #bb_cote mj_n matches {s} {line}" for s, line in enumerate(mend)],
            # who digs through the bottom would open a way to the void
            f"execute if score #bb_cote mj_n matches 0 run fill {box % (Y - DEEP - 1, Y - DEEP - 1)} stone",
        )
        for name, far in (("pres", WALK), ("loin", WALK)):
            e = PLOT + 0.5 + far
            low, high = Y - DEEP, Y + SKY
            side = lambda sel, to: f"execute unless entity @s[{sel}] at @s run tp @s {to}"
            F(
                f"parcelle/{name}_{k}",  # back to the edge they crossed
                side(f"x={x + 0.5 - e},y=-999,z=-999,dx=9999,dy=9999,dz=9999", f"{x + 0.8 - e} ~ ~"),
                side(f"x={x + 0.5 + e - 9999},y=-999,z=-999,dx=9998,dy=9999,dz=9999", f"{x + 0.2 + e} ~ ~"),
                side(f"x=-9999,y=-999,z={z + 0.5 - e},dx=19999,dy=9999,dz=9999", f"~ ~ {z + 0.8 - e}"),
                side(f"x=-9999,y=-999,z={z + 0.5 + e - 9999},dx=19999,dy=9999,dz=9998", f"~ ~ {z + 0.2 + e}"),
                side(f"x=-9999,y={low},z=-999,dx=19999,dy=9999,dz=9999", f"~ {Y + 1} ~"),
                side(
                    f"x=-9999,y={high - 9999},z=-999,dx=19999,dy=9998,dz=9999", f"~ {high - 0.5} ~"
                ),  # not on the limit: one would hang there
                bar(
                    say(
                        "Reste dans ta salle" if name == "pres" else "Reste dans la salle",
                        ROSE,
                    )
                ),
            )
    reach = ("block_interaction_range", "entity_interaction_range")
    F("lie", *[f"attribute @s {a} modifier add {NS}:bras -1 add_multiplied_total" for a in reach])
    F("libre", *[f"attribute @s {a} modifier remove {NS}:bras" for a in reach])
    F("ferme", f'function {NS}:menu {{menu:"mj_lg_ferme"}}')

    # ------------------------------------------------------------------ who plays
    F(
        "tirage",
        f"execute as @a[tag=mj_vivant_{i},sort=random] run {call('entre')}",
        f"execute store result score #n mj_n if entity {B}",
        f"execute if score #n mj_n matches ..{THREE - 1} run return run {call('visites')}",
        call("theme"),
        call(f"etat_{THEME}"),
    )
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        f"scoreboard players operation @s mj_bb_id = {n('id')}",
        call("installe"),
    )
    F(
        "installe",
        "tag @s add mj_bb_joue",
        "team join mj_batir @s",
        "clear @s",
        "scoreboard players set @s mj_bb_note 0",
        "scoreboard players set @s mj_bb_pts 0",
        "scoreboard players set @s mj_tir 0",
        "effect give @s night_vision infinite 0 true",
        "effect give @s resistance infinite 4 true",
        "gamemode creative @s",
        call("lie"),
        *[
            f"execute if score @s mj_bb_id matches {k} in {DIM} run tp @s {x + 0.5} {Y + 1} {z + 0.5} 180 0"
            for k, (x, z) in enumerate(plots, 1)
        ],
    )
    F("visites", f"scoreboard players set {n('seul')} 1", at(B, "visite"))
    F(
        "visite",
        call("libre"),
        *title("@s", "atelier libre", "construis ce que tu veux"),
        tell("@s", say(f"La partie commence dès que vous êtes {THREE}, dans des salles neuves.", "white")),
    )
    F(
        "arrive",  # somebody enters while the game is on
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute {free} run return run {call('rejoint')}",
        "tag @s add mj_bb_regarde",
        call("regarde"),
    )
    F(
        "regarde",
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        *title("@s", "tu regardes", "vole où tu veux jusqu'à la prochaine partie"),
        f"function {NS}:spectre/aide",
    )
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches {THREE}.. run return run {call('reprise')}",
        "scoreboard players set @s mj_bb_id 1",
        "execute if entity @a[tag=mj_bb_joue,scores={mj_bb_id=1}] run scoreboard players set @s mj_bb_id 2",
        call("installe"),
        call("visite"),
    )
    F("reprise", tell(here, me, say(" arrive : la partie commence !")), call("depart"))

    # ------------------------------------------------------------------ the theme
    pool = [{"nom": name, "pastille": hud.join(name)} for name in THEMES]
    assert all(c in hud.GL or c == " " for name in THEMES for c in name), "a letter the pills do not know"
    F(
        "theme",  # none comes back before all the others
        f"execute unless data storage {ST} reste[0] run data modify storage {ST} reste set value "
        + SNBT(pool),
        f"execute store result score #a mj_n if data storage {ST} reste[]",
        f"execute store result storage {ST} a.max int 1 run scoreboard players remove #a mj_n 1",
        f"{call('hasard')} with storage {ST} a",
        f"{call('prend')} with storage {ST} a",
    )
    F("hasard", f"$execute store result storage {ST} a.i int 1 run random value 0..$(max)")
    F(
        "prend",
        f"$data modify storage {ST} theme set from storage {ST} reste[$(i)]",
        f"$data remove storage {ST} reste[$(i)]",
        f"data modify storage {NS}:hud t.theme set from storage {ST} theme.pastille",
    )

    # ------------------------------------------------------------------ states: etat_k begins, fin_k ends
    enter = lambda k: [
        f"scoreboard players set {n('e')} {k}",
        f"scoreboard players set {n('c')} {20 * LAST[k]}",
        f"scoreboard players set {B} mj_tir 0",
    ]
    F(
        f"etat_{THEME}",
        *enter(THEME),
        *title(B, theme, "le thème de cette partie", stay=110),
        tell(
            here,
            say("Thème : ", "white"),
            theme,
            say(". Vous avez 5 minutes, chacun caché dans sa salle. Ensuite, tout le monde visite et note."),
        ),
        sound(here, "block.note_block.chime", 1, 1.2),
    )
    F(f"fin_{THEME}", call(f"etat_{BUILD}"))
    F(
        f"etat_{BUILD}",
        *enter(BUILD),
        f"execute as {B} run {call('libre')}",
        *title(B, "construis !", "touche E : tous les blocs • double saut : voler", GREEN),
        sound(here, "block.note_block.pling", 1, 1.6),
    )
    F(f"fin_{BUILD}", call(f"etat_{PAUSE}"))
    F(
        f"etat_{PAUSE}",
        *enter(PAUSE),
        "team modify mj_batir nametagVisibility always",
        f"execute as {B} run {call('lie')}",
        at(B, "ferme"),
        f"clear {B}",
        *title(B, "stop !", "on découvre tout, salle par salle", YELLOW),
        sound(here, "block.bell.use", 1, 0.8),
    )
    F(f"fin_{PAUSE}", call("suivant"))
    F(
        "suivant",  # the next plot whose builder is still there
        f"scoreboard players add {n('tour')} 1",
        f"execute if score {n('tour')} matches {len(plots) + 1}.. run return run {call('podium')}",
        "tag @a remove mj_bb_auteur",
        f"execute as {B} if score @s mj_bb_id = {n('tour')} run tag @s add mj_bb_auteur",
        f"execute unless entity @a[tag=mj_bb_auteur] run return run {call('suivant')}",
        call(f"etat_{VOTE}"),
    )
    voters = "@a[tag=mj_bb_joue,tag=!mj_bb_auteur]"
    F(
        f"etat_{VOTE}",
        *enter(VOTE),
        f"scoreboard players set {B} mj_bb_note 0",
        call("place"),
        f"execute as {voters} run {call('notes')}",
        "clear @a[tag=mj_bb_auteur] goat_horn",
        *title(voters, "quelle note ?", "choisis dans ta barre, puis clic droit", YELLOW, 40),
        *title("@a[tag=mj_bb_auteur]", "ta construction", "les autres la découvrent", ROSE, 40),
        sound(here, "block.note_block.chime", 1, 1),
    )
    F(
        "place",  # everybody along the walls of the room, looking at the middle
        *[
            f"execute if score {n('tour')} matches {k} as {B} in {DIM} positioned {x + 0.5} {Y + 6} {z + 0.5} run {call('cercle')}"
            for k, (x, z) in enumerate(plots, 1)
        ],
    )

    F(
        "cercle",
        *[
            f"execute if score @s mj_bb_id matches {k} run tp @s ~{a:.2f} ~ ~{b:.2f} facing ~ ~-3 ~"
            for k in numbers
            for a, b in (along(k * 7 % 20 / 5),)
        ],
    )
    horn = lambda v: (
        'goat_horn[item_model="minecraft:%s",custom_name={text:"%s",color:"%s",italic:false,bold:true},'
        'lore=[{text:"Clic droit : donner cette note",color:"gray",italic:false}],custom_data={mj:"note",n:%d},'
        'max_stack_size=1,instrument={sound_event:"minecraft:intentionally_empty",use_duration:0.2f,range:1f,'
        'description:""},use_cooldown={seconds:0.2f,cooldown_group:"%s:note"},'
        "tooltip_display={hidden_components:[instrument]}]" % (*MARKS[v - 1], v, NS)
    )
    holds = lambda v: f'goat_horn[custom_data~{{mj:"note",n:{v}}}]'
    F(
        "notes",  # given again when a creative player has moved them
        *[
            f"execute unless items entity @s hotbar.{v - 1} {holds(v)} run item replace entity @s hotbar.{v - 1} with {horn(v)}"
            for v in range(1, 6)
        ],
    )
    F(
        "clic",
        "scoreboard players set @s mj_tir 0",
        f"execute unless {state(VOTE)[3:]} run return 0",
        "execute if entity @s[tag=mj_bb_auteur] run return 0",
        *[
            f"execute if items entity @s weapon.mainhand {holds(v)} run scoreboard players set @s mj_bb_note {v}"
            for v in range(1, 6)
        ],
        call("ta_note"),
        "playsound block.note_block.hat master @s ~ ~ ~ 1 1.4",
        f"execute unless entity {voters[:-1]},scores={{mj_bb_note=0}}] if score {n('c')} matches 41.. run scoreboard players set {n('c')} 40",
    )
    F(
        "ta_note",
        *[
            f"execute if score @s mj_bb_note matches {v} run return run "
            + bar(
                say("Ta note : "),
                {"text": word, "color": col, "bold": True},
                say("   tu peux encore changer"),
            )
            for v, (_, word, col) in enumerate(MARKS, 1)
        ],
        bar(say("Choisis une note dans ta barre, puis clic droit", "white")),
    )
    F(
        f"fin_{VOTE}",
        f"execute unless entity @a[tag=mj_bb_auteur] run return run {call('suivant')}",
        "scoreboard players set #som mj_n 0",
        "scoreboard players set #nb mj_n 0",
        f"execute as {voters} run {call('compte')}",
        "scoreboard players operation #som mj_n *= #100 mj_n",
        "execute if score #nb mj_n matches 1.. run scoreboard players operation #som mj_n /= #nb mj_n",
        "scoreboard players operation @a[tag=mj_bb_auteur] mj_bb_pts = #som mj_n",
        *enter(SHOW),
        *title(
            B,
            [{"selector": "@a[tag=mj_bb_auteur]", "color": ROSE, "bold": True}],
            "a construit ceci",
            stay=60,
        ),
        sound(here, "block.note_block.bell", 1, 1.2),
    )
    F(
        "compte",
        f"execute if score @s mj_bb_note matches 0 run scoreboard players add #som mj_n {SILENT}",
        "scoreboard players operation #som mj_n += @s mj_bb_note",
        "scoreboard players add #nb mj_n 1",
    )
    F(f"fin_{SHOW}", call("suivant"))

    # ------------------------------------------------------------------ the end
    F(
        "podium",
        at(B, "rang"),
        f"tag {B} add mj_bb_classe",
        # one plot for everybody, the names of all who are first
        "tag @a remove mj_bb_auteur",
        "tag @a[tag=mj_bb_joue,scores={mj_place=1},limit=1] add mj_bb_auteur",
        f"scoreboard players operation {n('tour')} = @a[tag=mj_bb_auteur,limit=1] mj_bb_id",
        call("place"),
        f"clear {B} goat_horn",
        *title(
            here,
            [{"selector": "@a[tag=mj_bb_joue,scores={mj_place=1}]", "color": YELLOW, "bold": True}],
            [say("gagne sur le thème ", "white"), theme],
            stay=100,
        ),
        tell(here, say("Le podium : ", YELLOW), theme),
        *[f"execute as @a[tag=mj_bb_joue,scores={{mj_place={k}}}] run {call('annonce')}" for k in (1, 2, 3)],
        *[
            "execute as @a[tag=mj_bb_joue,scores={mj_place=4..}] run "
            + tell(
                "@s",
                say("Tu es "),
                {"score": {"name": "@s", "objective": "mj_place"}, "color": "white"},
                say("e."),
            )
        ],
        call("fin"),
        "scoreboard players set #bb_fete mj_n 0",
        call("fete"),
    )
    F(
        "rang",  # 1 + how many did better
        "scoreboard players operation #p mj_n = @s mj_bb_pts",
        "scoreboard players set @s mj_place 1",
        "tag @s add mj_bb_moi",
        f"execute as {B} if score @s mj_bb_pts > #p mj_n run scoreboard players add @a[tag=mj_bb_moi] mj_place 1",
        "tag @s remove mj_bb_moi",
    )
    F(
        "annonce",  # the mark, as 4,25
        "scoreboard players operation #a mj_n = @s mj_bb_pts",
        "scoreboard players operation #a mj_n /= #100 mj_n",
        "scoreboard players operation #b mj_n = @s mj_bb_pts",
        "scoreboard players operation #b mj_n %= #100 mj_n",
        f'data modify storage {ST} zero set value ""',
        f'execute if score #b mj_n matches ..9 run data modify storage {ST} zero set value "0"',
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "   "},
                {"score": {"name": "@s", "objective": "mj_place"}, "color": YELLOW, "bold": True},
                say(". "),
                me,
                say("  "),
                {"score": {"name": "#a", "objective": "mj_n"}, "color": "white"},
                say(",", "white"),
                {"storage": ST, "nbt": "zero", "interpret": True, "color": "white"},
                {"score": {"name": "#b", "objective": "mj_n"}, "color": "white"},
                say(" / 5"),
            ]
        ),
    )
    F(
        "fete",
        "scoreboard players add #bb_fete mj_n 1",
        *[
            f"execute if score {n('tour')} matches {k} in {DIM} positioned {x + 0.5} {Y + 14} {z + 0.5} run "
            "particle firework ~ ~ ~ 5 3 5 0.15 60"
            for k, (x, z) in enumerate(plots, 1)
        ],
        *[
            f"execute if score {n('tour')} matches {k} in {DIM} positioned {x + 0.5} {Y + 14} {z + 0.5} run "
            "particle cherry_leaves ~ ~ ~ 8 2 8 0 80"
            for k, (x, z) in enumerate(plots, 1)
        ],
        sound(here, "entity.firework_rocket.blast", 0.7, 1),
        f"execute if score #bb_fete mj_n matches ..6 run schedule function {NS}:{i}/fete 20t",
    )
    F(
        "fin",
        f"scoreboard players set {n('fini')} 1",
        f"scoreboard players set {n('e')} 0",
        f"function {NS}:phase/{i}_3",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"schedule clear {NS}:{i}/fete", f"execute as {here} at @s run {leave}")
    F("deserte", tell(here, say("Il n'y a plus assez de monde pour continuer.", "white")), call("fin"))

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_bb_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute {free} if score {n('t')} matches {20 * FREE}.. run return run {call('fin')}",
        f"execute in {DIM} run kill @e[type=!#{NS}:chantier,{ground}]",
        f"execute in {DIM} as @e[type=#{NS}:animaux,tag=!mj_bb_sage,{ground}] run {call('sage')}",
        f"clear {B} #{NS}:interdits",
        call("bornes"),
        call("repare"),
        f"execute if score {n('e')} matches 0 run return 0",
        f"execute as @a[tag=mj_bb_joue,scores={{mj_tir=1..}}] at @s run {call('clic')}",
        f"scoreboard players remove {n('c')} 1",
        *[
            f'execute {state(BUILD)} if score {n("c")} matches {20 * k} run {call("alerte")} {{n:"{text}"}}'
            for k, text in ((60, "1 minute"), (30, "30 secondes"), (10, "10 secondes"))
        ],
        *[
            f"execute if score {n('c')} matches {20 * k} {state(THEME, BUILD)} run "
            + sound(B, "block.note_block.hat", 1, 1.4)
            for k in (5, 4, 3, 2, 1)
        ],
        # one step at most in a tick: the state changes below
        f"execute if score {n('c')} matches ..0 run {call('passe')}",
    )
    F("passe", *[f"execute {state(k)} run return run {call(f'fin_{k}')}" for k in LAST])
    F(
        "alerte",
        f"title {B} times 0 30 10",
        f'title {B} title ""',
        f"$title {B} subtitle "
        + SNBT([say("encore ", "white"), {"text": "$(n)", "color": YELLOW, "bold": True}]),
        sound(B, "block.note_block.pling", 1, 1.2),
    )
    F("sage", "tag @s add mj_bb_sage", "data merge entity @s {NoAI:1b,Silent:1b,PersistenceRequired:1b}")

    def beyond(k, far, name):
        x, z = plots[k - 1]
        e = PLOT + 0.5 + far
        box = (
            f"x={x + 0.5 - e},y={Y - DEEP},z={z + 0.5 - e},dx={2 * e - 1},dy={SKY + DEEP - 1},dz={2 * e - 1}"
        )
        return f"unless entity @s[{box}] at @s run {call(f'parcelle/{name}_{k}')}"

    F(
        "bornes",
        f"execute if score {n('tour')} matches 1.. run return run {call('bornes_visite')}",
        *[
            f"execute in {DIM} as @a[tag=mj_bb_joue,scores={{mj_bb_id={k}}}] {beyond(k, WALK, 'pres')}"
            for k in numbers
        ],
    )
    F(
        "bornes_visite",
        *[
            f"execute if score {n('tour')} matches {k} in {DIM} as {B} {beyond(k, WALK, 'loin')}"
            for k in numbers
        ],
    )
    F(
        "repare",  # one piece of one alley in a tick, around the plots in use
        drawn,
        "scoreboard players add #bb_haie mj_n 1",
        f"scoreboard players set #8 mj_n {PIECES}",
        "scoreboard players set #a mj_n 2",
        f"scoreboard players operation #a mj_n > {n('id')}",
        "scoreboard players operation #a mj_n *= #8 mj_n",
        "execute if score #bb_haie mj_n >= #a mj_n run scoreboard players set #bb_haie mj_n 0",
        "scoreboard players operation #bb_cote mj_n = #bb_haie mj_n",
        "scoreboard players operation #bb_cote mj_n %= #8 mj_n",
        *[
            f"execute if score #bb_haie mj_n matches {PIECES * (k - 1)}..{PIECES * k - 1}"
            f" if entity @a[tag=mj_bb_joue,scores={{mj_bb_id={k}}}] in {DIM} run {call(f'parcelle/haie_{k}')}"
            for k in numbers
        ],
    )

    # ------------------------------------------------------------------ once a second
    F(
        "horloge",  # m and s: the time left, for the bar
        f"scoreboard players operation #m mj_n = {n('c')}",
        f"execute {free} run scoreboard players set #m mj_n {20 * FREE}",
        f"execute {free} run scoreboard players operation #m mj_n -= {n('t')}",
        "scoreboard players add #m mj_n 19",
        "scoreboard players operation #m mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"execute store result score {n('voix')} if entity {voters[:-1]},scores={{mj_bb_note=1..}}]",
        f"execute store result score {n('votants')} if entity {voters}",
        # a click in the creative inventory may take anything away
        "execute as @a[tag=mj_bb_joue,gamemode=!creative] run gamemode creative @s",
        f"execute if score {n('e')} matches 0 run return 0",
        f"execute {state(VOTE)} as {voters} run {call('notes')}",
        f"execute {state(VOTE)} as {voters} unless score @s mj_retour matches 1.. run {call('ta_note')}",
        f"execute store result score #a mj_n if entity {B}",
        f"execute {game} if score #a mj_n matches ..1 run {call('deserte')}",
    )
    F(
        "oublie",  # out of the game, whatever the reason
        # nobody left to show: on to the next plot
        f"execute if entity @s[tag=mj_bb_auteur] {state(VOTE, SHOW)} run scoreboard players set {n('c')} 1",
        *[f"tag @s remove mj_bb_{k}" for k in ("joue", "classe", "regarde", "auteur", "moi")],
    )
    F(
        "sort",  # back in the lobby
        call("oublie"),
        "gamemode adventure @s",
        call("libre"),
        "execute if entity @s[team=mj_batir] run team leave @s",
        "effect clear @s night_vision",
        "effect clear @s resistance",
        "clear @s goat_horn",
        "scoreboard players reset @s mj_bb_id",
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[
            *(f"scoreboard objectives add mj_bb_{k} dummy" for k in ("id", "note", "pts")),
            "team add mj_batir",
            "team modify mj_batir collisionRule never",
        ],
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [*kit.streak, f"{kit.won}run {kit.give('batisseur')}"]
