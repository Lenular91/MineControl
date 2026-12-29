"""The impostor: the rules, as functions of the data pack (the palace is in palais.py, the windows in epreuves.py).

Everybody has tasks to do in the palace; one of them only pretends, and puts the others out one by one. A body that is
found, or the bell of the throne, calls everybody around the table: they talk, then vote. The dead go on with
their tasks, unseen, so that nobody waits.

What a player has to do is a tag for each task (mj_im_t1 to mj_im_t10); the list they read is in the storage.
"""

import epreuves
import fenetres
import palais
from efface import gone
from hide import WHOLE
from palais import COLOURS, Y
from village import OPEN

PLAYERS, MOST = 4, 12  # below, a visit where one learns the tasks
TWO = 8  # players, from which there are two impostors
PLAY, TALK, VOTE, VERDICT = 1, 2, 3, 4
LAST = {TALK: 75, VOTE: 30, VERDICT: 7}  # seconds
LIMIT, VISIT = 12 * 60, 600  # seconds of game without the meetings, of a visit
TASKS = 5  # for each player
FIRST, AGAIN = 20, 25  # seconds before the first blow, between two of them
CALM = 15  # seconds before the bell and the first sabotage
PAUSE = 35  # seconds between two sabotages
SPIRIT, SHUT, FIRE = 45, 8, 5  # seconds to calm the spirit, of closed doors; clicks to light the fire again
REACH, STEP = 13, 0.25  # a blow: steps from the eyes, and their length
JUMP = 5  # seconds between two passages
MEDITATE, HITS, NOTES = 6, 8, 4
BLANK = 90
ROSE, GREY, YELLOW, RED, BLUE, GREEN = "#ff9ecf", "gray", "#ffd65c", "#ff7a7a", "#7fc8ff", "#9be37a"
MARKS = (
    "vivant",
    "imposteur",
    "fantome",
    "regarde",
    "classe",
    "moi",
    "la",
    "non",
    "pret",
    "the",
    "fen",
    "victime",
)
# number, tag of the place, room, what to do
WORK = [
    ("bougies", "sanctuaire", "allume les cinq bougies"),
    ("perles", "bains", "plonge chercher trois perles"),
    ("zen", "jardin", "médite accroupi sur le tapis blanc"),
    ("recette", "cuisine", "suis la recette"),
    ("the", "salon", "porte le thé au trône, sans courir"),
    ("rouleaux", "bibliotheque", "range les rouleaux"),
    ("mannequins", "dojo", "frappe le mannequin qui brûle"),
    ("etoiles", "observatoire", "relie les étoiles"),
    ("melodie", "musique", "rejoue la mélodie"),
    ("calligraphie", "atelier", "reproduis le signe"),
]
NUMBER = {name: k for k, (name, *_) in enumerate(WORK, 1)}
PITCH = (0.7, 0.94, 1.19, 1.41)  # of the four drums
TONES = ("#ff7a7a", "#ffd65c", "#9be37a", "#7fc8ff")
SABOTAGE = [
    (
        201,
        "SOUL_LANTERN",
        "Éteindre les lanternes",
        "Les autres n'y voient plus, jusqu'à ce qu'on rallume le brasero",
    ),
    (202, "ECHO_SHARD", "Réveiller l'esprit", f"Deux gongs à sonner en {SPIRIT} secondes, ou tu gagnes"),
    (203, "IRON_DOOR", "Fermer les portes", f"Toutes les portes du palais, pendant {SHUT} secondes"),
]


def when(i):
    """What makes the bar change: a visit, then the states of a meeting."""
    states = (("Débat ", TALK), ("Vote ", VOTE), ("Verdict ", VERDICT))
    return (
        f"if score #{i}_seul mj_n matches 1",
        [(name, f"if score #{i}_e mj_n matches {k}") for name, k in states],
    )


def windows(frame, SC, hexa, icon):
    """The tasks, the vote and the sabotages."""
    out = epreuves.windows(frame, hexa, icon)
    shown = lambda key: {
        "requirements": [
            {
                "type": "placeholder",
                "placeholder": f"%zmenu_argument_{key}%",
                "value": "-",
                "action": "DIFFERENT_STRING",
            }
        ]
    }
    send = lambda value: [
        {"type": "close"},
        {"type": "player_command", "commands": [f"trigger mj_im_choix set {value}"]},
    ]
    it = {}
    for k in range(1, MOST + 1):
        name, _, col = COLOURS[k - 1]
        it[f"joueur_{k}"] = {
            "slot": 9 * ((k - 1) // 6 + 1) + 1 + (k - 1) % 6 + ((k - 1) % 6 > 2),
            "view-requirement": shown(f"j{k}"),
            "item": {
                "playerHead": f"%zmenu_argument_j{k}%",
                "name": f"<#{col:06x}><b>%zmenu_argument_j{k}%</b>",
                "lore": [f"<gray>Kimono {name}", "", "<gray>Clique pour voter contre ce joueur"],
            },
            "sound": "UI_BUTTON_CLICK",
            "actions": send(k),
        }
    it["rien"] = {
        "slot": 31,
        "item": {"material": "PAPER", "name": "<white><b>Voter blanc</b>"},
        "sound": "UI_BUTTON_CLICK",
        "actions": send(BLANK),
    }
    places = sorted({divmod(b["slot"], 9) for b in it.values()})
    draw = lambda text: fenetres.grid(text, 4, places, fenetres.rgb(hexa), icon)
    out["mj_im_vote"] = {
        "size": 36,
        "name": frame("im_vote", draw, "qui est l'imposteur ?", hexa),
        "items": it,
    }
    it = {
        f"choix_{value}": {
            "slot": 11 + 2 * k,
            "item": {
                "material": material,
                "name": f"<#ff7a7a><b>{name}</b>",
                "lore": ["", *(f"<gray>{line}" for line in fenetres.lore(does))],
            },
            "sound": "UI_BUTTON_CLICK",
            "actions": send(value),
        }
        for k, (value, material, name, does) in enumerate(SABOTAGE)
    }
    three = [(1, 2), (1, 4), (1, 6)]
    draw = lambda text: fenetres.grid(text, 3, three, fenetres.rgb("#ff7a7a"), icon)
    out["mj_im_sabotage"] = {
        "size": 27,
        "name": frame("im_sabotage", draw, "saboter", "#ff7a7a"),
        "items": it,
    }
    return out


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM, cx = f"{NS}:imposteur", f"{NS}:arenes", g["x"]
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"  # the dead too, until they leave
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    one = lambda *tags: (
        "@a[" + ",".join("tag=" + ("!" if t[0] == "!" else "") + "mj_im_" + t.lstrip("!") for t in tags) + "]"
    )
    alive, killer, good = one("vivant"), one("vivant", "imposteur"), one("vivant", "!imposteur")
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    state = lambda k: f"if score {n('e')} matches {k}"
    visit, game = f"if score {n('seul')} matches 1", f"if score {n('seul')} matches 0"
    me = {"selector": "@s", "color": "white"}
    say = lambda text, col=GREY: {"text": text, "color": col}
    held = lambda path, **more: {"storage": ST, "nbt": path, **more}
    number = lambda who, objective="mj_n", col=YELLOW: {
        "score": {"name": who, "objective": objective},
        "color": col,
        "bold": True,
    }

    def title(sel, big, small, col=ROSE, stay=50):
        small = small if isinstance(small, (dict, list)) else {"text": small, "color": "white"}
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT(small),
            f"title {sel} title " + SNBT({"text": SC(big), "color": col, "bold": True}),
        ]

    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )
    mine = lambda what, vol=1, pitch=1: f"playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    near = lambda what, vol=1, pitch=1: f"playsound {what} master {here} ~ ~ ~ {vol} {pitch}"
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    mid = lambda spot, up=0: f"{cx + spot[0] + 0.5} {Y + 1 + up:g} {spot[1] + 0.5}"
    close = f'execute as {one("fen")} run {call("ferme")} {{menu:"mj_lg_ferme"}}'

    names = sorted({b.split("[")[0] for b in kit.map.values()})
    solid = lambda b: b in kit.FULL or b in WHOLE or "leaves" in b or "glass" in b
    kit.data(  # what stops a blow
        "tags/block/mur_palais.json",
        {"values": [f"minecraft:{b}" for b in names if solid(b) and not (b + "[").startswith(OPEN)]},
    )
    kit.data(
        "enchantment/ombre.json",
        {
            "description": {"text": "Ombre"},
            "supported_items": "minecraft:stick",
            "weight": 1,
            "max_level": 1,
            "min_cost": {"base": 1, "per_level_above_first": 1},
            "max_cost": {"base": 1, "per_level_above_first": 1},
            "anvil_cost": 1,
            "slots": ["hand"],
            "effects": {
                "minecraft:post_piercing_attack": [
                    {"effect": {"type": "minecraft:run_function", "function": f"{NS}:{i}/frappe"}}
                ]
            },
        },
    )
    flag = lambda **flags: {
        "condition": "minecraft:entity_properties",
        "entity": "this",
        "predicate": {"flags": flags},
    }
    kit.data("predicate/im_court.json", flag(is_sprinting=True))
    kit.data("predicate/im_accroupi.json", flag(is_sneaking=True))

    # ------------------------------------------------------------------ start
    doors = [
        (f"{x1} {Y + 1} {z1} {x2} {Y + 3} {z2}", f"x={x1},y={Y + 1},z={z1},dx={x2 - x1},dy=2,dz={z2 - z1}")
        for x1, z1, x2, z2 in g["doors"]
    ]
    F("ouvre_portes", *[f"execute in {DIM} run fill {box} air replace cherry_planks" for box, _ in doors])
    F(
        "ferme_portes",  # never on somebody
        *[
            f"execute in {DIM} positioned 0 0 0 unless entity @a[{who}] run fill {box} cherry_planks replace air"
            for box, who in doors
        ],
    )
    clean = [gone("@e[tag=mj_im_ent]"), call("ouvre_portes")]
    counts = (
        "t",
        "seul",
        "k",
        "e",
        "c",
        "jeu",
        "noir",
        "esprit",
        "portes",
        "sab",
        "feu",
        "g1",
        "g2",
        "total",
        "faits",
    )
    zero = [f"scoreboard players set {n(k)} 0" for k in (*counts, "pct", "deux")]
    F("pret", *zero, f"schedule clear {NS}:{i}/sortie", *clean, f"data modify storage {ST} r set value {{}}")
    work = [f"t{k}" for k in range(1, len(WORK) + 1)]
    steps = [f"c{k}" for k in range(1, 6)] + [f"p{k}" for k in range(1, 4)]
    F(
        "depart",
        call("pret"),
        *[f"tag {playing} remove mj_im_{k}" for k in (*MARKS, *work, *steps)],
        at(playing, "vide"),
    )
    F(
        "vide",  # nothing of the game in the hands
        'clear @s stick[custom_data~{im:"objet"}]',
        'clear @s *[custom_data~{im:"habit"}]',
    )
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {playing}",
        "scoreboard players set #id mj_n 0",
        f"data modify storage {ST} noms set value []",
        call("meubles"),
        f"execute as @a[tag=mj_vivant_{i},sort=random] run {call('entre')}",
        f"scoreboard players set {n('e')} {PLAY}",
        f"execute if score #n mj_n matches ..{PLAYERS - 1} run return run {call('visites')}",
        call("designe"),
        f"execute if score #n mj_n matches {TWO}.. run {call('designe')}",
        f"execute if score #n mj_n matches {TWO}.. run scoreboard players set {n('deux')} 1",
        at(killer, "outils"),
        *title(good, "innocent", "fais tes tâches, et démasque l'imposteur", GREEN, 80),
        *title(killer, "imposteur", "élimine-les sans te faire voir", RED, 80),
        f"scoreboard players set {killer} mj_im_cd {20 * FIRST}",
        f"scoreboard players set {n('sab')} {20 * CALM}",
        sound(here, "block.bell.use", 0.8, 0.6),
        f"execute if score {n('deux')} matches 0 run "
        + tell(here, say("Un imposteur se cache parmi vous.", "white")),
        f"execute if score {n('deux')} matches 1 run "
        + tell(here, say("Deux imposteurs se cachent parmi vous.", "white")),
        tell(
            good,
            say("Tes tâches sont écrites en bas de l'écran. ", "white"),
            say("Un corps ? Clique dessus. Un doute ? Sonne la cloche du trône, une seule fois par partie."),
        ),
        f"execute if score {n('deux')} matches 1 run "
        + tell(killer, say("Les imposteurs : ", RED), {"selector": killer, "color": "white"}),
        tell(
            killer,
            say("Clic gauche avec ta lame (première case) pour éliminer. ", "white"),
            say(
                "Deuxième case : saboter. Les paravents dorés cachent des passages que toi seul peux prendre."
            ),
        ),
        call("compte"),
    )
    F(
        "designe",  # not twice the same player before the others had their turn
        f"execute unless entity {one('vivant', '!deja', '!imposteur')} run tag {alive} remove mj_im_deja",
        f"execute as @a[tag=mj_im_vivant,tag=!mj_im_deja,tag=!mj_im_imposteur,sort=random,limit=1] run {call('est_imposteur')}",
    )
    F("est_imposteur", "tag @s add mj_im_imposteur", "tag @s add mj_im_deja")
    F(
        "entre",
        "scoreboard players add #id mj_n 1",
        "scoreboard players operation @s mj_im_id = #id mj_n",
        *[
            f"scoreboard players set @s mj_im_{k} 0"
            for k in (
                "cd",
                "saut",
                "fait",
                "appel",
                "b",
                "zen",
                "coup",
                "a1",
                "rang",
                "joue",
                "page",
                "vise",
                "ouvre",
            )
        ],
        "scoreboard players set @s mj_im_choix 0",
        "scoreboard players enable @s mj_im_choix",
        "tag @s add mj_im_vivant",
        "team join mj_palais @s",
        "effect give @s resistance infinite 4 true",
        call("vide"),
        # the name of the player, read on their own head
        "item replace entity @s weapon.offhand with player_head",
        'item modify entity @s weapon.offhand {function:"minecraft:fill_player_head",entity:"this"}',
        f'data modify storage {ST} noms append from entity @s equipment.offhand.components."minecraft:profile".name',
        "item replace entity @s weapon.offhand with air",
        call("habille"),
        call("taches"),
    )
    F(
        "habille",
        f"execute store result storage {ST} a.i int 1 run scoreboard players remove @s mj_im_id 1",
        "scoreboard players add @s mj_im_id 1",
        f"{call('teinte')} with storage {ST} a",
        f"{call('kimono')} with storage {ST} a",
    )
    F("teinte", f"$data modify storage {ST} a.c set from storage {ST} couleurs[$(i)]")
    robe = lambda piece: (
        f'leather_{piece}[dyed_color=$(c),unbreakable={{}},custom_data={{im:"habit"}},enchantments={{binding_curse:1}},enchantment_glint_override=false,tooltip_display={{hide_tooltip:true}}]'
    )
    F(
        "kimono",
        *[
            f"$item replace entity @s armor.{slot} with {robe(piece)}"
            for slot, piece in (("chest", "chestplate"), ("legs", "leggings"), ("feet", "boots"))
        ],
    )
    F(
        "taches",
        *[f"tag @s remove mj_im_{k}" for k in (*work, *steps, "the")],
        "scoreboard players set @s mj_im_a1 0",
        f"execute store result storage {ST} a.k int 1 run scoreboard players get @s mj_im_id",
        f"{call('liste_vide')} with storage {ST} a",
        *[call("pioche")] * TASKS,
    )
    F("liste_vide", f"$data modify storage {ST} r.p$(k) set value []")
    F(
        "pioche",
        f"execute store result score #r mj_n run random value 1..{len(WORK)}",
        *[
            f"execute if score #r mj_n matches {k} unless entity @s[tag=mj_im_t{k}] run return run {call(f'pioche_{k}')}"
            for k in range(1, len(WORK) + 1)
        ],
        call("pioche"),  # they already have that one
    )
    for k, (_, room, _) in enumerate(WORK, 1):
        F(
            f"pioche_{k}",
            f"tag @s add mj_im_t{k}",
            f'data modify storage {ST} a merge value {{i:{k},n:"{g["rooms"][room][0]}"}}',
            f"{call('ajoute')} with storage {ST} a",
        )
    F("ajoute", f'$data modify storage {ST} r.p$(k) append value {{i:$(i),n:"$(n)"}}')
    F(
        "visites",
        f"scoreboard players set {n('seul')} 1",
        *title(alive, "visite libre", "découvre le palais et ses tâches"),
        tell(
            alive,
            say(f"La partie commence dès que vous êtes {PLAYERS}. ", "white"),
            say("En attendant, entraîne-toi aux tâches, et cherche où mènent les paravents dorés."),
        ),
    )
    # Somebody enters while the game is on
    F(
        "arrive",
        f"execute if score {n('t')} matches ..4 run return run {call('rejoint')}",  # the draw is still to come
        f"execute {visit} run return run {call('rejoint')}",
        "tag @s add mj_im_regarde",
        *title("@s", "tu regardes", "vole où tu veux, et ne dis rien aux joueurs"),
        call("esprit_libre"),
    )
    F(
        "esprit_libre",
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        f"function {NS}:spectre/aide",
    )
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        call("place"),
        f"execute if score {n('t')} matches ..4 run return 0",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches {PLAYERS}.. run return run {call('reprise')}",
        f"scoreboard players operation #id mj_n > {playing} mj_im_id",
        call("entre"),
        *title("@s", "visite libre", f"la partie commence à {PLAYERS} joueurs"),
    )
    F(
        "reprise",
        tell(here, me, say(" arrive : la partie commence !")),
        call("depart"),
        f"execute as {playing} run {call('place')}",
    )
    F(
        "place",
        f"scoreboard players add {n('k')} 1",
        *[
            f"execute if score {n('k')} matches {k} run tp @s {x} {y} {z} {yaw} 0"
            for k, (x, y, z, yaw) in enumerate(g["seats"], 1)
        ],
    )

    # ------------------------------------------------------------------ what one can use
    tool = lambda model, name, col, does, more: (
        f'stick[item_model="{model}",max_stack_size=1,custom_name={{text:"{name}",color:"{col}",italic:false}},'
        f'lore=[{{text:"{does}",color:"gray",italic:false}}],custom_data={{im:"objet"}},{more}]'
    )
    PRESS = 'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}'
    F(
        "outils",  # the others see an empty hand (ombres.py)
        "item replace entity @s hotbar.0 with "
        + tool(
            f"{NS}:lame_ombre",
            "Lame d'ombre",
            RED,
            "Clic gauche, de près : éliminer. Toi seul la vois",
            "piercing_weapon={deals_knockback:false,dismounts:false},"
            f'enchantments={{"{NS}:ombre":1}},enchantment_glint_override=false,'
            "tooltip_display={hidden_components:[enchantments,piercing_weapon]}",
        ),
        "item replace entity @s hotbar.1 with "
        + tool(f"{NS}:esprit", "Saboter", RED, "Clic droit : choisir un sabotage", PRESS),
    )
    spots = [
        *[(f"c{k}", s, 0, 1.05, 2, "bougie") for k, s in enumerate(palais.CANDLES, 1)],
        *[(f"d{k}", s, 0, 1.05, 2.1, "mannequin") for k, s in enumerate(palais.DUMMIES, 1)],
        *[(f"m{k}", s, 0, 1.05, 2.1, "tambour") for k, s in enumerate(palais.DRUMS, 1)],
        ("recette", palais.STOVE, 0, 1.05, 2.1, None),
        ("rouleaux", palais.DESK, 0, 1.05, 1.5, None),
        ("etoiles", palais.SCOPE, 0, 1.05, 2.2, None),
        ("calligraphie", palais.TABLE, 0, 1.05, 1.5, None),
        ("the", palais.TEA, 0, 1.05, 1.5, None),
        ("trone", (0, -10), 1, 2.4, 2.4, None),
        ("feu", palais.FIRE, 0, 1.05, 2.1, None),
        ("g1", palais.GONGS[0], 0, 1.05, 3.1, None),
        ("g2", palais.GONGS[1], 0, 1.05, 3.1, None),
        ("cloche", palais.CENTRE, 0.9, 1.4, 1.4, None),
    ]
    passages = [(f"w{k}", name) for k, name in enumerate(g["screens"], 1)]
    shown = lambda item, spot, up, size: (
        f'summon item_display {mid(spot, up)} {{Tags:[mj_im_ent],item:{{id:"minecraft:{item}",count:1}},'
        f"brightness:{{sky:15,block:15}},transformation:{{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],"
        f"translation:[0f,0f,0f],scale:[{size}f,{size}f,{size}f]}}}}"
    )
    F(
        "meubles",
        *[
            f"execute in {DIM} run summon interaction {mid(spot, up)} {{Tags:[mj_im_ent,mj_im_i,mj_im_s_{name}],width:{w}f,height:{h}f,response:1b}}"
            for name, spot, up, w, h, _ in spots
        ],
        *[
            f"execute in {DIM} run summon interaction {g['screens'][room][4]} {Y + 1} {g['screens'][room][6]} "
            f"{{Tags:[mj_im_ent,mj_im_i,mj_im_s_{name}],width:3f,height:3f,response:1b}}"
            for name, room in passages
        ],
        *[
            f"execute in {DIM} run {line}"
            for line in (
                shown("bell", palais.CENTRE, 1.4, 1.3),
                shown("feather", palais.TABLE, 1.7, 0.7),
                shown("spyglass", palais.SCOPE, 2.2, 1.6),
                shown("bowl", palais.TEA, 1.5, 0.8),
                shown("book", palais.DESK, 1.5, 0.8),
            )
        ],
        *[
            f"execute in {DIM} run summon text_display {x:g} {y:g} {z:g} {{Tags:[mj_im_ent],Rotation:[{yaw}f,0f],"
            f'background:0,shadow:1b,brightness:{{sky:15,block:15}},text:{{text:"{name}",color:"{YELLOW}"}}}}'
            for x, y, z, yaw, name in g["signs"]
        ],
    )
    F(
        "clics",  # as something one clicked, or hit
        "tag @a remove mj_im_moi",
        "execute on target run tag @s add mj_im_moi",
        "execute on attacker run tag @s add mj_im_moi",
        "data remove entity @s interaction",
        "data remove entity @s attack",
        f"execute if entity {one('moi', 'vivant')} run {call('trie')}",
        f"execute if entity {one('moi', 'fantome')} run {call('trie')}",
        "tag @a remove mj_im_moi",
    )
    by = lambda name, what, who="moi": (
        f"execute if entity @s[tag=mj_im_s_{name}] as {one(*who.split())} at @s run return run {call(what)}"
    )
    F(
        "trie",
        f"execute unless {state(PLAY)[3:]} run return 0",
        by("corps", "signale", "moi vivant"),
        by("cloche", "cloche", "moi vivant"),
        by("feu", "rallume", "moi vivant"),
        by("g1", "gong_1", "moi vivant"),
        by("g2", "gong_2", "moi vivant"),
        *[by(name, f"passe_{name}", "moi vivant") for name, _ in passages],
        *[
            line
            for name, _, _, _, _, kind in spots[:13]
            for line in (
                f"execute if entity @s[tag=mj_im_s_{name}] run scoreboard players set #o mj_n {name[1:]}",
            )
        ],
        *[
            f"execute if entity @s[tag=mj_im_s_{name}] as {one('moi')} at @s run return run {call(kind)}"
            for name, _, _, _, _, kind in spots[:13]
        ],
        by("the", "prend_the"),
        by("trone", "sert_the"),
        *[by(name, f"ouvre_{name}") for name in epreuves.GAMES],
    )
    nothing = bar(say("Rien à faire ici pour toi."))
    has = lambda name: f"execute unless entity @s[tag=mj_im_t{NUMBER[name]}] run return run {nothing}"
    done = lambda name: (f"scoreboard players set #tache mj_n {NUMBER[name]}", call("reussi"))

    # ------------------------------------------------------------------ the tasks
    F(
        "bougie",
        has("bougies"),
        *[f"execute if score #o mj_n matches {k} run tag @s add mj_im_c{k}" for k in range(1, 6)],
        mine("item.flintandsteel.use", 0.6, 1.3),
        "execute unless entity @s[" + ",".join(f"tag=mj_im_c{k}" for k in range(1, 6)) + "] run return 0",
        *done("bougies"),
    )
    F(
        "perle",  # as who dives, #o: which one
        *[f"execute if score #o mj_n matches {k} run tag @s add mj_im_p{k}" for k in range(1, 4)],
        mine("entity.item.pickup", 0.8, 1.4),
        "execute unless entity @s[" + ",".join(f"tag=mj_im_p{k}" for k in range(1, 4)) + "] run return 0",
        *done("perles"),
    )
    F(
        "medite",  # as who is on the mat
        f"execute unless predicate {NS}:im_accroupi run return run scoreboard players set @s mj_im_zen 0",
        "scoreboard players add @s mj_im_zen 1",
        *[
            f"execute if score @s mj_im_zen matches {20 * k + 1} run "
            + bar(say("Méditation  ", BLUE), say("▰" * k, "white"), say("▱" * (MEDITATE - k)))
            for k in range(MEDITATE)
        ],
        *[
            f"execute if score @s mj_im_zen matches {20 * k + 1} run "
            + mine("block.amethyst_block.chime", 0.6, 0.8 + k / 10)
            for k in range(1, MEDITATE)
        ],
        f"execute if score @s mj_im_zen matches ..{20 * MEDITATE} run return 0",
        "scoreboard players set @s mj_im_zen 0",
        *done("zen"),
    )
    F(
        "prend_the",
        has("the"),
        "execute if entity @s[tag=mj_im_the] run return 0",
        "tag @s add mj_im_the",
        "execute unless entity @s[tag=mj_im_fantome] run "  # a bowl in the air would tell where the dead are
        "item replace entity @s hotbar.4 with "
        + tool(
            "minecraft:bowl",
            "Thé brûlant",
            GREEN,
            "Porte-le au trône, sans courir",
            "enchantment_glint_override=false",
        ),
        mine("item.bottle.fill", 0.8, 1.2),
        bar(say("Porte-le au trône, sans courir !", GREEN)),
    )
    F(
        "renverse",
        "tag @s remove mj_im_the",
        "item replace entity @s hotbar.4 with air",
        mine("entity.generic.splash", 0.4, 1.6),
        *title("@s", "renversé !", "marche, sans courir : retourne au salon", YELLOW, 30),
    )
    F(
        "sert_the",
        "execute unless entity @s[tag=mj_im_the] run return run " + nothing,
        "tag @s remove mj_im_the",
        "item replace entity @s hotbar.4 with air",
        *done("the"),
    )
    F(
        "mannequin",
        has("mannequins"),
        f"execute if score @s mj_im_coup matches 1.. unless score @s mj_im_cible = #o mj_n run return run {mine('block.note_block.bass', 0.6, 0.7)}",
        "scoreboard players add @s mj_im_coup 1",
        mine("entity.player.attack.strong", 0.8, 1.1),
        f"execute if score @s mj_im_coup matches {HITS}.. run return run {call('dojo_fini')}",
        # another one lights up: one to three further
        "execute store result score #r mj_n run random value 1..3",
        "execute unless score @s mj_im_cible matches 1.. run scoreboard players operation @s mj_im_cible = #o mj_n",
        "scoreboard players remove @s mj_im_cible 1",
        "scoreboard players operation @s mj_im_cible += #r mj_n",
        "scoreboard players operation @s mj_im_cible %= #4 mj_n",
        "scoreboard players add @s mj_im_cible 1",
    )
    F("dojo_fini", "scoreboard players set @s mj_im_coup 0", *done("mannequins"))
    F(
        "tambour",
        has("melodie"),
        "execute if score @s mj_im_joue matches 1.. run return 0",  # it is still being played
        f"execute if score @s mj_im_a1 matches 0 run return run {call('melodie')}",
        *[
            f"execute if score @s mj_im_rang matches {k - 1} run scoreboard players operation #r mj_n = @s mj_im_a{k}"
            for k in range(1, NOTES + 1)
        ],
        *[
            f"execute if score #o mj_n matches {k} run {mine('block.note_block.didgeridoo', 1, p)}"
            for k, p in enumerate(PITCH, 1)
        ],
        f"execute unless score #r mj_n = #o mj_n run return run {call('faux')}",
        "scoreboard players add @s mj_im_rang 1",
        f"execute if score @s mj_im_rang matches ..{NOTES - 1} run return 0",
        "scoreboard players set @s mj_im_a1 0",
        *done("melodie"),
    )
    F(
        "melodie",
        *[f"execute store result score @s mj_im_a{k} run random value 1..4" for k in range(1, NOTES + 1)],
        call("rejoue"),
    )
    F(
        "rejoue",
        "scoreboard players set @s mj_im_rang 0",
        f"scoreboard players set @s mj_im_joue {12 * NOTES + 10}",
    )
    F("faux", bar(say("Fausse note, écoute encore", RED)), call("rejoue"))
    F(
        "ecoute",  # as who listens: a note every twelve ticks
        "scoreboard players remove @s mj_im_joue 1",
        *[
            f"execute if score @s mj_im_joue matches {12 * (NOTES - k) + 1} run {call(f'note_{k + 1}')}"
            for k in range(NOTES)
        ],
        "execute if score @s mj_im_joue matches 0 run " + bar(say("À toi !", GREEN)),
    )
    for k in range(1, NOTES + 1):
        F(
            f"note_{k}",
            *[
                f"execute if score @s mj_im_a{k} matches {d} run {line}"
                for d, drum in enumerate(palais.DRUMS, 1)
                for line in (
                    mine("block.note_block.didgeridoo", 1, PITCH[d - 1]),
                    f"particle note {mid(drum, 2.2)} 0.2 0.2 0.2 1 6 force @s",
                    bar({"text": "● " * k, "color": TONES[d - 1]}),
                )
            ],
        )
    for name, (_, _, count) in epreuves.GAMES.items():
        F(
            f"ouvre_{name}",
            has(name),
            f"scoreboard players set @s mj_im_ouvre {NUMBER[name]}",
            "scoreboard players set @s mj_im_page 1",
            f"execute store result score @s mj_im_variante run random value 1..{epreuves.VARIANTS}",
            call("page"),
        )
    F(
        "page",  # the window of the task they do
        "tag @s add mj_im_fen",
        f"execute store result storage {ST} w.v int 1 run scoreboard players get @s mj_im_variante",
        f"execute store result storage {ST} w.p int 1 run scoreboard players get @s mj_im_page",
        *[
            f'execute if score @s mj_im_ouvre matches {NUMBER[name]} run data modify storage {ST} w.m set value "{name}"'
            for name in epreuves.GAMES
        ],
        f"{call('montre')} with storage {ST} w",
    )
    F("montre", "$zmenu open mj_im_$(m)_$(v)_$(p) @s false")
    F(
        "ferme",
        "tag @s remove mj_im_fen",
        "scoreboard players set @s mj_im_ouvre 0",
        "$zmenu open $(menu) @s false",
    )
    F(
        "case",  # a square of a window: #o, 300 and its page when it is the right one
        "execute unless score @s mj_im_ouvre matches 1.. run return 0",
        "scoreboard players remove #o mj_n 300",
        f"execute unless score #o mj_n = @s mj_im_page run return run {call('case_fausse')}",
        "scoreboard players add @s mj_im_page 1",
        mine("block.note_block.hat", 0.6, 1.6),
        *[
            f"execute if score @s mj_im_ouvre matches {NUMBER[name]} if score @s mj_im_page matches {count + 1}.. run return run {call('case_fin')}"
            for name, (_, _, count) in epreuves.GAMES.items()
        ],
        call("page"),
    )
    F(
        "case_fausse",
        "scoreboard players set @s mj_im_page 1",
        mine("block.note_block.bass", 0.8, 0.6),
        call("page"),
    )
    F(
        "case_fin",
        "scoreboard players operation #tache mj_n = @s mj_im_ouvre",
        f'{call("ferme")} {{menu:"mj_lg_ferme"}}',
        call("reussi"),
    )
    F(
        "reussi",  # as who did the task #tache
        f"execute {game} if entity @s[tag=mj_im_imposteur] run return run {call('semblant')}",
        *[
            f"execute if score #tache mj_n matches {k} run tag @s remove mj_im_t{k}"
            for k in range(1, len(WORK) + 1)
        ],
        f"execute store result storage {ST} a.k int 1 run scoreboard players get @s mj_im_id",
        f"execute store result storage {ST} a.i int 1 run scoreboard players get #tache mj_n",
        f"{call('raye')} with storage {ST} a",
        "scoreboard players add @s mj_im_fait 1",
        mine("entity.player.levelup", 0.6, 1.6),
        *title("@s", " ", {"text": "✔ Tâche terminée", "color": GREEN}, GREEN, 20),
        call("compte"),
        "execute if entity @s[" + ",".join(f"tag=!mj_im_{k}" for k in work) + f"] run {call('tout_fait')}",
    )
    F("raye", f"$data remove storage {ST} r.p$(k)[{{i:$(i)}}]")
    F(
        "semblant",  # the bar would not move, and somebody could see it
        *[f"tag @s remove mj_im_{k}" for k in steps],
        mine("block.note_block.chime", 0.6, 0.8),
        bar(say("Tu fais semblant : ", RED), say("rien n'est compté", "white")),
    )
    F(
        "tout_fait",
        f"execute {visit} run return run {call('encore')}",
        f"execute if entity @s[tag=mj_im_fantome] run return run {call('repos')}",
        tell("@s", say("Toutes tes tâches sont faites. ", GREEN), say("Ouvre l'œil !", "white")),
    )
    F("repos", *title("@s", "bravo", "tes tâches sont faites : regarde la fin", GREEN), call("esprit_libre"))
    F(
        "encore",
        "scoreboard players set @s mj_im_fait 0",
        call("taches"),
        tell("@s", say("Bravo ! Voici d'autres tâches.", GREEN)),
    )
    F(
        "compte",  # what is done, out of what there is to do; who leaves takes theirs away
        f"execute store result score {n('total')} if entity @a[tag=mj_vivant_{i},tag=!mj_im_imposteur]",
        f"scoreboard players operation {n('total')} *= #{TASKS} mj_n",
        f"scoreboard players set {n('faits')} 0",
        f"scoreboard players operation {n('faits')} += @a[tag=mj_vivant_{i},tag=!mj_im_imposteur] mj_im_fait",
        f"scoreboard players operation {n('pct')} = {n('faits')}",
        f"scoreboard players operation {n('pct')} *= #100 mj_n",
        f"execute if score {n('total')} matches 1.. run scoreboard players operation {n('pct')} /= {n('total')}",
    )

    # ------------------------------------------------------------------ the impostor
    met = lambda run: (
        "execute positioned ~-.8 ~-.8 ~-.8 as @a[tag=mj_im_vivant,tag=!mj_im_moi,tag=!mj_im_imposteur,dx=0,dy=0,dz=0]"
        f" positioned ~.6 ~.6 ~.6 if entity @s[dx=0,dy=0,dz=0] run {run}"
    )
    F(
        "frappe",  # a left click with the blade
        f"execute unless score {n('p')} matches 2 run return 0",
        f"execute unless {state(PLAY)[3:]} run return 0",
        "execute unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return 0",
        "execute if score @s mj_im_cd matches 1.. run return 0",
        "tag @a remove mj_im_moi",
        "tag @s add mj_im_moi",
        "scoreboard players set #pas mj_n 0",
        f"execute anchored eyes positioned ^ ^ ^ run {call('lame')}",
        "tag @s remove mj_im_moi",
    )
    F(
        "lame",
        "scoreboard players add #pas mj_n 1",
        met(f"return run {call('tue')}"),
        f"execute if block ~ ~ ~ #{NS}:mur_palais run return 0",
        f"execute if score #pas mj_n matches ..{REACH} positioned ^ ^ ^{STEP} run return run {call('lame')}",
    )
    F(
        "tue",  # as who was hit
        "execute unless entity @s[tag=mj_im_vivant,tag=!mj_im_imposteur] run return 0",
        f"scoreboard players set {one('moi')} mj_im_cd {20 * AGAIN}",
        f"execute at @s run {call('corps')}",
        f'execute if entity @s[tag=mj_im_fen] run {call("ferme")} {{menu:"mj_lg_ferme"}}',
        *title("@s", "éliminé !", "finis tes tâches : elles comptent toujours", RED, 70),
        call("fantome"),
        call("juge"),
    )
    F(
        "corps",
        f"execute store result storage {ST} a.k int 1 run scoreboard players get @s mj_im_id",
        f"execute store result storage {ST} a.i int 1 run scoreboard players remove @s mj_im_id 1",
        "scoreboard players add @s mj_im_id 1",
        f"{call('teinte')} with storage {ST} a",
        f"{call('tombe')} with storage {ST} a",
        "execute as @e[tag=mj_im_neuf,type=mannequin,limit=1] run tp @s ~ ~ ~ ~ 0",
        "data modify entity @e[tag=mj_im_neuf,type=mannequin,limit=1] profile.id set from entity @s UUID",
        "scoreboard players operation @e[tag=mj_im_neuf] mj_im_id = @s mj_im_id",
        "tag @e[tag=mj_im_neuf] remove mj_im_neuf",
        "particle dust{color:[0.7,0.05,0.1],scale:1.2} ~ ~1 ~ 0.3 0.4 0.3 0 25",
        # heard from very near only
        f"playsound entity.player.attack.crit master @a[tag=mj_{i},distance=..9] ~ ~ ~ 0.5 0.8",
    )
    cloth = lambda slot, piece: (
        f'{slot}:{{id:"minecraft:leather_{piece}",count:1,components:{{"minecraft:dyed_color":$(c)}}}}'
    )
    F(
        "tombe",
        '$summon mannequin ~ ~ ~ {Tags:[mj_im_ent,mj_im_corps,mj_im_neuf],pose:"sleeping",immovable:1b,Invulnerable:1b,'
        "Silent:1b,hide_description:1b,equipment:{"
        + ",".join((cloth("chest", "chestplate"), cloth("legs", "leggings"), cloth("feet", "boots")))
        + "}}",
        "summon interaction ~ ~ ~ {Tags:[mj_im_ent,mj_im_corps,mj_im_i,mj_im_s_corps,mj_im_neuf],width:2.2f,height:1f,response:1b}",
    )
    F(
        "fantome",  # nobody sees them, they see everybody, and their tasks still count
        "tag @s remove mj_im_vivant",
        "tag @s add mj_im_fantome",
        call("vide"),
        "tag @s remove mj_im_the",
        "effect give @s invisibility infinite 0 true",
        "effect clear @s darkness",
        "ride @s dismount",
        f"execute if entity @s[tag=mj_im_imposteur] run return run {call('esprit_libre')}",
        "execute if entity @s[" + ",".join(f"tag=!mj_im_{k}" for k in work) + f"] run {call('esprit_libre')}",
    )
    group = {room: rooms for rooms in palais.PASSAGES for room in rooms}
    for name, room in passages:
        rooms = group[room]
        x, y, z, yaw, *_ = g["screens"][rooms[(rooms.index(room) + 1) % len(rooms)]]
        F(
            f"passe_{name}",
            f"execute {game} unless entity @s[tag=mj_im_imposteur] run return run "
            + bar(say("Un beau paravent doré, rien de plus.")),
            "execute if score @s mj_im_saut matches 1.. run return 0",
            f"scoreboard players set @s mj_im_saut {20 * JUMP}",
            f"playsound block.bamboo_wood_trapdoor.open master @a[tag=mj_{i},distance=..8] ~ ~ ~ 0.4 0.7",
            f"tp @s {x} {y} {z} {yaw} 0",
            f"execute at @s run playsound block.bamboo_wood_trapdoor.close master @a[tag=mj_{i},distance=..8] ~ ~ ~ 0.4 0.7",
        )

    # ------------------------------------------------------------------ sabotages
    F(
        "sabote",  # the click with the mask
        f"execute unless {state(PLAY)[3:]} run return 0",
        "execute unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return 0",
        f"execute if score {n('sab')} matches 1.. run return run "
        + bar(say("Le palais se remet du dernier sabotage", RED)),
        "tag @s add mj_im_fen",
        f'{call("ouvre")} {{menu:"mj_im_sabotage"}}',
    )
    F("ouvre", "$zmenu open $(menu) @s false")
    F(
        "sabotage",  # #o: 201 to 203
        "tag @s remove mj_im_fen",
        f"execute unless {state(PLAY)[3:]} run return 0",
        "execute unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return 0",
        f"execute if score {n('sab')} matches 1.. run return 0",
        f"scoreboard players set {n('sab')} {20 * PAUSE}",
        f"execute if score #o mj_n matches 201 run return run {call('noir')}",
        f"execute if score #o mj_n matches 202 run return run {call('esprit')}",
        call("portes"),
    )
    F(
        "noir",
        f"scoreboard players set {n('noir')} 1",
        f"scoreboard players set {n('feu')} 0",
        f"effect give {good} darkness infinite 0 true",
        *title(good, "tout est noir", "rallumez le brasero du sanctuaire", YELLOW),
        *title(killer, "tout est noir", "toi, tu vois encore", RED, 30),
        sound(here, "block.fire.extinguish", 0.8, 0.6),
    )
    F(
        "rallume",
        f"execute if score {n('noir')} matches 0 run return 0",
        f"scoreboard players add {n('feu')} 1",
        near("item.flintandsteel.use", 1, 1),
        bar(say("Brasero  ", YELLOW), number(f"#{i}_feu"), say(f"/{FIRE}")),
        f"execute if score {n('feu')} matches ..{FIRE - 1} run return 0",
        call("eclaire"),
        tell(here, say("Les lanternes brillent à nouveau.", YELLOW)),
        sound(here, "item.firecharge.use", 0.6, 1.2),
    )
    F("eclaire", f"scoreboard players set {n('noir')} 0", f"effect clear {playing} darkness")
    F(
        "esprit",
        f"scoreboard players set {n('esprit')} {20 * SPIRIT}",
        f"scoreboard players set {n('g1')} 0",
        f"scoreboard players set {n('g2')} 0",
        *title(here, "l'esprit s'éveille", "sonnez les deux gongs : jardin et bibliothèque", RED, 70),
        sound(here, "entity.warden.emerge", 0.5, 1.2),
    )
    for k in (1, 2):
        F(
            f"gong_{k}",
            f"execute if score {n('esprit')} matches 0 run return run {mine('block.bell.use', 0.4, 0.5)}",
            f"execute if score {n(f'g{k}')} matches 1 run return 0",
            f"scoreboard players set {n(f'g{k}')} 1",
            near("block.bell.resonate", 2, 0.7),
            f"execute if score {n('g1')} matches 1 if score {n('g2')} matches 1 run return run {call('apaise')}",
            tell(here, say("Un gong a sonné. ", YELLOW), say("Il en reste un !", "white")),
        )
    F(
        "apaise",
        f"scoreboard players set {n('esprit')} 0",
        *title(here, " ", {"text": "L'esprit se rendort.", "color": GREEN}, GREEN, 40),
        sound(here, "block.bell.resonate", 1, 1.2),
    )
    F(
        "portes",
        f"scoreboard players set {n('portes')} {20 * SHUT}",
        call("ferme_portes"),
        *title(here, " ", {"text": "Les portes se ferment !", "color": YELLOW}, YELLOW, 30),
        sound(here, "block.bamboo_wood_door.close", 1, 0.6),
    )
    F(
        "calme",  # no sabotage lasts through a meeting
        f"execute if score {n('noir')} matches 1 run {call('eclaire')}",
        f"scoreboard players set {n('esprit')} 0",
        f"execute if score {n('portes')} matches 1.. run {call('ouvre_portes')}",
        f"scoreboard players set {n('portes')} 0",
    )

    # ------------------------------------------------------------------ meetings
    F(
        "signale",  # as who found somebody
        "tag @a remove mj_im_victime",
        "execute store result score #k mj_n run scoreboard players get @e[type=interaction,tag=mj_im_s_corps,sort=nearest,limit=1] mj_im_id",
        f"execute as {playing} if score @s mj_im_id = #k mj_n run tag @s add mj_im_victime",
        f'data modify storage {ST} lieu set value "un couloir"',
        *[
            f'execute if entity @s[x={x1},y={Y},z={z1},dx={x2 - x1},dy=6,dz={z2 - z1}] run data modify storage {ST} lieu set value "{name}"'
            for name, x1, z1, x2, z2 in g["rooms"].values()
        ],
        tell(
            here,
            me,
            say(" a trouvé le corps de "),
            {"selector": one("victime"), "color": RED},
            say(" ("),
            held("lieu", interpret=True, color="white"),
            say(")"),
        ),
        *title(here, "un corps !", ["", me, say(" l'a trouvé", "white")], RED, 60),
        call("reunion"),
    )
    F(
        "cloche",
        f"execute {visit} run return run " + bar(say(f"La cloche sert à partir de {PLAYERS} joueurs")),
        f"execute if score {n('jeu')} matches ..{20 * CALM} run return run "
        + bar(say("Trop tôt : la partie commence à peine")),
        f"execute if score {n('esprit')} matches 1.. run return run "
        + bar(say("Calmez d'abord l'esprit !", RED)),
        "execute if score @s mj_im_appel matches 1.. run return run "
        + bar(say("Tu as déjà sonné la cloche", RED)),
        "scoreboard players set @s mj_im_appel 1",
        tell(here, me, say(" sonne la cloche du trône.")),
        *title(here, "réunion !", ["", me, say(" a sonné la cloche", "white")], YELLOW, 60),
        call("reunion"),
    )
    F(
        "reunion",
        close,
        call("calme"),
        gone("@e[tag=mj_im_corps]"),
        f"tag {playing} remove mj_im_the",
        f"scoreboard players set {n('e')} {TALK}",
        f"scoreboard players set {n('c')} {20 * LAST[TALK]}",
        "tag @a remove mj_im_pret",
        f"scoreboard players set {playing} mj_im_vise 0",
        "team modify mj_palais nametagVisibility always",
        call("sieges"),
        f"execute as {alive} run {call('assied')}",
        sound(here, "block.bell.use", 1, 0.7),
        tell(
            here,
            say("Parlez ! ", "white"),
            say("Qui était où ? Un clic droit avec la cloche quand tu es prêt à voter."),
        ),
    )
    F(
        "assied",
        'clear @s stick[custom_data~{im:"objet"}]',
        "scoreboard players set @s mj_im_zen 0",
        "item replace entity @s hotbar.0 with "
        + tool("minecraft:bell", "Cloche du conseil", YELLOW, "Clic droit : prêt à voter, puis voter", PRESS),
        *[
            f"execute if score @s mj_im_id matches {k} run tp @s {x} {y} {z} {yaw} 0"
            for k, (x, y, z, yaw) in enumerate(g["seats"], 1)
        ],
    )
    F(
        "sieges",
        *[
            f"execute if entity @a[tag=mj_im_vivant,scores={{mj_im_id={k}}}] in {DIM} run "
            f"summon {kind} {x} {y + up:g} {z} {{Tags:[mj_im_ent,mj_im_conseil,mj_im_{tag},mj_im_{tag}_{k}]{more}}}"
            for k, (x, y, z, _) in enumerate(g["seats"], 1)
            for kind, tag, up, more in (
                ("item_display", "siege", 0, ""),
                (
                    "text_display",
                    "voix",
                    2.1,
                    ',billboard:"vertical",background:0,shadow:1b,brightness:{sky:15,block:15}',
                ),
            )
        ],
        *[f"scoreboard players set @e[tag=mj_im_voix_{k}] mj_im_id {k}" for k in range(1, MOST + 1)],
    )
    F(
        "monte",  # again and again: a player gets up when they crouch
        *[
            f"execute if score @s mj_im_id matches {k} run ride @s mount @e[tag=mj_im_siege_{k},limit=1]"
            for k in range(1, MOST + 1)
        ],
    )
    F(
        "conseil",  # the click with the bell
        f"execute {state(TALK)} run return run {call('pret_a_voter')}",
        f"execute {state(VOTE)} run {call('regard')}",
    )
    F(
        "pret_a_voter",
        "execute if entity @s[tag=mj_im_pret] run return 0",
        "tag @s add mj_im_pret",
        f"execute store result score #a mj_n if entity {one('vivant', 'pret')}",
        f"execute store result score #b mj_n if entity {alive}",
        tell(
            here, me, say(" est prêt à voter ("), number("#a"), say("/"), number("#b", col="white"), say(")")
        ),
        "scoreboard players operation #a mj_n += #a mj_n",
        f"execute if score #a mj_n > #b mj_n run {call('presse')}",
    )
    F("presse", f"execute if score {n('c')} matches 61.. run scoreboard players set {n('c')} 60")
    F(
        "regard",  # who is looked at across the table; nobody: the list opens
        "tag @a remove mj_im_la",
        "tag @s add mj_im_moi",
        "scoreboard players set #pas mj_n 0",
        "scoreboard players set #o mj_n 0",
        f"execute anchored eyes positioned ^ ^ ^1 run {call('avance')}",
        "tag @s remove mj_im_moi",
        f"execute if score #o mj_n matches 0 run return run {call('liste')}",
        call("vote"),
    )
    F(
        "avance",
        "scoreboard players add #pas mj_n 1",
        "execute positioned ~ ~-1 ~ as @p[tag=mj_im_vivant,tag=!mj_im_moi,distance=..1]"
        " run return run scoreboard players operation #o mj_n = @s mj_im_id",
        f"execute if score #pas mj_n matches ..32 positioned ^ ^ ^.5 run {call('avance')}",
    )
    F(
        "liste",
        f"data modify storage {ST} m set value {{" + ",".join(f'j{k}:"-"' for k in range(1, MOST + 1)) + "}",
        "tag @s add mj_im_non",
        *[
            f"execute if entity @a[tag=mj_im_vivant,tag=!mj_im_non,scores={{mj_im_id={k}}}] run "
            f"data modify storage {ST} m.j{k} set from storage {ST} noms[{k - 1}]"
            for k in range(1, MOST + 1)
        ],
        "tag @s remove mj_im_non",
        "tag @s add mj_im_fen",
        f"{call('ouvre_liste')} with storage {ST} m",
    )
    F(
        "ouvre_liste",
        "$zmenu open mj_im_vote @s false " + " ".join(f"j{k}:$(j{k})" for k in range(1, MOST + 1)),
    )
    F(
        "vote",  # #o: the number of a player, or nobody
        f"execute unless {state(VOTE)[3:]} run return 0",
        "execute unless entity @s[tag=mj_im_vivant] run return 0",
        "tag @s remove mj_im_fen",
        "execute if score #o mj_n = @s mj_im_vise run return 0",
        "execute if score #o mj_n = @s mj_im_id run return 0",
        "tag @a remove mj_im_la",
        f"execute as {alive} if score @s mj_im_id = #o mj_n run tag @s add mj_im_la",
        f"execute unless score #o mj_n matches {BLANK} unless entity {one('la')} run return 0",
        "scoreboard players operation @s mj_im_vise = #o mj_n",
        f"execute if entity {one('la')} run "
        + tell(here, me, say(" vote contre "), {"selector": one("la"), "color": RED}),
        f"execute if score #o mj_n matches {BLANK} run " + tell(here, me, say(" vote blanc")),
        mine("block.note_block.hat", 1, 1.2),
        call("depouille"),
        call("affiche"),
        f"execute unless entity @a[tag=mj_im_vivant,scores={{mj_im_vise=0}}] run {call('presse')}",
    )
    F(
        "depouille",  # voices of each player, the most in #max, how many have it in #ex, blank ones in #bl
        f"scoreboard players set {alive} mj_im_voix 0",
        "scoreboard players set #max mj_n 0",
        f"execute as @a[tag=mj_im_vivant,scores={{mj_im_vise=1..{MOST}}}] run {call('voix')}",
        f"scoreboard players operation #max mj_n > {alive} mj_im_voix",
        "scoreboard players set #ex mj_n 0",
        f"execute as {alive} if score @s mj_im_voix = #max mj_n run scoreboard players add #ex mj_n 1",
        f"execute store result score #bl mj_n if entity @a[tag=mj_im_vivant,scores={{mj_im_vise={BLANK}}}]",
    )
    F(
        "voix",
        "scoreboard players operation #o2 mj_n = @s mj_im_vise",
        f"execute as {alive} if score @s mj_im_id = #o2 mj_n run scoreboard players add @s mj_im_voix 1",
    )
    F("affiche", f"execute as {alive} run {call('affiche_un')}")
    F(
        "affiche_un",
        "scoreboard players operation #v mj_n = @s mj_im_voix",
        "scoreboard players operation #o2 mj_n = @s mj_im_id",
        f"execute as @e[tag=mj_im_voix] if score @s mj_im_id = #o2 mj_n run {call('ecrit')}",
    )
    F(
        "ecrit",
        'execute if score #v mj_n matches 0 run return run data modify entity @s text set value ""',
        "data modify entity @s text set value "
        + SNBT([number("#v"), {"text": " voix", "color": "white", "bold": False}]),
    )
    F(
        f"fin_{TALK}",
        f"scoreboard players set {n('e')} {VOTE}",
        f"scoreboard players set {n('c')} {20 * LAST[VOTE]}",
        *title(alive, "votez !", "regarde un joueur et fais un clic droit", RED, 50),
        tell(
            alive,
            say("Qui est l'imposteur ? ", "white"),
            say("Regarde un joueur et clique, ou clique dans le vide pour ouvrir la liste."),
        ),
        sound(here, "block.note_block.bell", 1, 0.8),
    )
    F(
        f"fin_{VOTE}",
        close,
        f"scoreboard players set {n('e')} {VERDICT}",
        f"scoreboard players set {n('c')} {20 * LAST[VERDICT]}",
        call("depouille"),
        call("affiche"),
        sound(here, "block.bell.use", 1, 0.8),
        "execute if score #max mj_n matches 0 run return run " + "function " + f"{NS}:{i}/personne",
        "execute if score #ex mj_n matches 2.. run return run " + call("personne"),
        "execute if score #bl mj_n >= #max mj_n run return run " + call("personne"),
        f"execute as {alive} if score @s mj_im_voix = #max mj_n at @s run {call('chasse')}",
    )
    F(
        "personne",
        *title(here, "personne", "le conseil n'a chassé personne", GREY),
        tell(here, say("Pas de majorité : personne n'est chassé.", "white")),
    )
    F(
        "chasse",  # as who is sent away
        "tag @a remove mj_im_la",
        "tag @s add mj_im_la",
        f"execute if entity @s[tag=mj_im_imposteur] run {call('chasse_bien')}",
        f"execute unless entity @s[tag=mj_im_imposteur] run {call('chasse_mal')}",
        "particle cherry_leaves ~ ~1.4 ~ 0.6 0.8 0.6 0 80",
        call("fantome"),
    )
    gone_name = ["", {"selector": one("la"), "color": "white"}]
    F(
        "chasse_bien",
        *title(here, "démasqué !", [*gone_name, say(" était bien l'imposteur", GREEN)], GREEN, 90),
        tell(here, me, say(" est chassé du palais : c'était l'imposteur !", GREEN)),
        sound(here, "ui.toast.challenge_complete", 0.5, 1.4),
    )
    F(
        "chasse_mal",
        *title(here, "erreur...", [*gone_name, say(" était innocent", RED)], RED, 90),
        tell(here, me, say(" est chassé du palais. Pourtant, ce n'était pas l'imposteur...", RED)),
        sound(here, "entity.wither.spawn", 0.3, 1.6),
    )
    F(
        f"fin_{VERDICT}",
        "scoreboard players set #fini mj_n 0",
        call("juge"),
        "execute if score #fini mj_n matches 1 run return 0",
        call("leve"),
        f"scoreboard players set {n('e')} {PLAY}",
        f"scoreboard players set {killer} mj_im_cd {20 * FIRST}",
        f"scoreboard players set {n('sab')} {20 * CALM}",
        at(killer, "outils"),
        tell(here, say("Le conseil est terminé, retournez à vos tâches.", "white")),
    )
    F(
        "leve",
        f"execute as {alive} run ride @s dismount",
        gone("@e[tag=mj_im_conseil]"),
        "team modify mj_palais nametagVisibility never",
        *[f"execute as {alive} run item replace entity @s hotbar.0 with air"],
        f"scoreboard players set {playing} mj_im_b 1",
    )

    # ------------------------------------------------------------------ the end
    F(
        "juge",
        f"execute unless score {n('p')} matches 2 run return 0",
        f"execute {visit} run return 0",
        f"execute store result score #a mj_n if entity {killer}",
        f"execute store result score #b mj_n if entity {good}",
        "execute if score #a mj_n matches 0 if score #b mj_n matches 0 run return 0",  # nobody is left
        f"execute if score #a mj_n matches 0 run return run {call('gagne_bons')}",
        f"execute if score #a mj_n >= #b mj_n run return run {call('gagne_ombre')}",
        f"execute if score {n('total')} matches 1.. if score {n('faits')} >= {n('total')} run return run {call('gagne_taches')}",
        f"execute if score {n('jeu')} matches {20 * LIMIT}.. run return run {call('gagne_temps')}",
    )
    ranks = lambda win: [
        f"execute store result score {playing} mj_place if entity {playing}",
        f"scoreboard players set @a[tag=mj_vivant_{i},tag={win}mj_im_imposteur] mj_place 1",
        f"tag {playing} add mj_im_classe",
        call("fin"),
    ]
    F("gagne_bons", *title(here, "les innocents gagnent !", "l'imposteur est parti", GREEN, 90), *ranks("!"))
    F(
        "gagne_taches",
        *title(here, "les innocents gagnent !", "toutes les tâches sont faites", GREEN, 90),
        *ranks("!"),
    )
    F(
        "gagne_ombre",
        *title(here, "l'imposteur gagne...", "plus personne pour l'arrêter", RED, 90),
        *ranks(""),
    )
    F(
        "gagne_temps",
        *title(here, "l'imposteur gagne...", "la nuit est tombée sur le palais", RED, 90),
        *ranks(""),
    )
    F(
        "gagne_esprit",
        *title(here, "l'imposteur gagne...", "personne n'a calmé l'esprit", RED, 90),
        *ranks(""),
    )
    F(
        "fin",
        "scoreboard players set #fini mj_n 1",
        f"function {NS}:phase/{i}_3",
        f"execute {game} if entity {one('imposteur')} run "
        + tell(here, say("L'imposteur : "), {"selector": one("imposteur"), "color": RED}),
        f"scoreboard players set {n('e')} 0",
        close,
        call("calme"),
        call("leve"),
        gone("@e[tag=mj_im_corps]"),
        at(playing, "vide"),
        f"effect clear {playing} invisibility",
        "team modify mj_palais nametagVisibility always",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F(
        "sortie",
        f"execute as {here} at @s run {leave}",
        "team modify mj_palais nametagVisibility never",
        gone("@e[tag=mj_im_ent]"),
    )

    # ------------------------------------------------------------------ every tick
    F(
        "choix",  # a square of one of our windows
        "scoreboard players operation #o mj_n = @s mj_im_choix",
        "scoreboard players set @s mj_im_choix 0",
        "scoreboard players enable @s mj_im_choix",
        f"execute unless score {n('p')} matches 2 run return 0",
        f"execute if score #o mj_n matches 1..{BLANK} run return run {call('vote')}",
        f"execute if score #o mj_n matches 201..203 run return run {call('sabotage')}",
        f"execute if score #o mj_n matches 301..{epreuves.WRONG} {state(PLAY)} run {call('case')}",
    )
    F(
        "bouton",  # one action each time the button goes down
        "execute unless score @s mj_to_use matches 1 run return run scoreboard players set @s mj_im_b 0",
        "scoreboard players set @s mj_to_use 0",
        "execute if score @s mj_im_b matches 1 run return 0",
        "scoreboard players set @s mj_im_b 1",
        "execute unless entity @s[tag=mj_im_vivant] run return 0",
        f"execute {state(PLAY)} if entity @s[tag=mj_im_imposteur] run return run {call('sabote')}",
        call("conseil"),
    )
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_im_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute {state(0)} run return 0",
        f"execute as {playing} at @s run {call('bouton')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_choix=1..}}] at @s run {call('choix')}",
        f"execute {state(PLAY)} run return run {call('joue')}",
        f"scoreboard players remove {n('c')} 1",
        f"execute as {alive} run {call('monte')}",
        f"execute if score {n('c')} matches 1.. run return 0",
        *[f"execute {state(k)} run return run {call(f'fin_{k}')}" for k in (TALK, VOTE, VERDICT)],
    )
    x, z = palais.MAT
    F(
        "joue",
        f"scoreboard players add {n('jeu')} 1",
        f"execute {visit} if score {n('jeu')} matches {20 * VISIT}.. run return run {call('fin')}",
        *[
            f"scoreboard players remove @a[tag=mj_im_vivant,scores={{mj_im_{k}=1..}}] mj_im_{k} 1"
            for k in ("cd", "saut")
        ],
        *[f"execute if score {n(k)} matches 1.. run scoreboard players remove {n(k)} 1" for k in ("sab",)],
        f"execute if score {n('portes')} matches 1 run {call('ouvre_portes')}",
        f"execute if score {n('portes')} matches 1.. run scoreboard players remove {n('portes')} 1",
        f"execute if score {n('esprit')} matches 1 run return run {call('gagne_esprit')}",
        f"execute if score {n('esprit')} matches 1.. run scoreboard players remove {n('esprit')} 1",
        "execute as @e[type=interaction,tag=mj_im_i] if data entity @s interaction run " + call("clics"),
        "execute as @e[type=interaction,tag=mj_im_i] if data entity @s attack run " + call("clics"),
        f"execute in {DIM} positioned {mid((x, z))} as @a[tag=mj_im_t{NUMBER['zen']},distance=..1.2] at @s run {call('medite')}",
        *[
            f"execute in {DIM} positioned {mid(spot, -3)} as @a[tag=mj_im_t{NUMBER['perles']},tag=!mj_im_p{k},distance=..1.9] at @s run {call(f'plonge_{k}')}"
            for k, spot in enumerate(palais.PEARLS, 1)
        ],
        f"execute as {one('the')} at @s if predicate {NS}:im_court run {call('renverse')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_joue=1..}}] at @s run {call('ecoute')}",
        call("juge"),
    )
    for k in (1, 2, 3):
        F(f"plonge_{k}", f"scoreboard players set #o mj_n {k}", call("perle"))

    # ------------------------------------------------------------------ once a second
    glint = lambda who, spot, up, what="end_rod", count=3, wide=0.2: (
        f"execute as {who} at @s run particle {what} {mid(spot, up)} {wide} {wide} {wide} 0.01 {count} force @s"
    )
    task = lambda name, *more: "@a[" + ",".join((f"tag=mj_im_t{NUMBER[name]}", *more)) + "]"
    F(
        "eclats",  # each one only sees what they have to do
        *[glint(task("bougies", f"tag=!mj_im_c{k}"), s, 2.3) for k, s in enumerate(palais.CANDLES, 1)],
        *[
            glint(task("bougies", f"tag=mj_im_c{k}"), s, 1.7, "flame", 4, 0.08)
            for k, s in enumerate(palais.CANDLES, 1)
        ],
        *[
            glint(task("perles", f"tag=!mj_im_p{k}"), s, 0.4, "end_rod", 5)
            for k, s in enumerate(palais.PEARLS, 1)
        ],
        glint(task("zen"), palais.MAT, 0.6),
        *[
            glint(task(name), s, up)
            for name, s, up in (
                ("recette", palais.STOVE, 2.4),
                ("rouleaux", palais.DESK, 2),
                ("etoiles", palais.SCOPE, 2.8),
                ("calligraphie", palais.TABLE, 2.2),
            )
        ],
        glint(task("the", "tag=!mj_im_the"), palais.TEA, 2.2),
        glint(one("the"), (0, -10), 3.6),
        *[glint(task("melodie"), s, 2.6, "end_rod", 1) for s in palais.DRUMS],
        *[glint(task("mannequins", "scores={mj_im_coup=0}"), s, 2.6, "end_rod", 1) for s in palais.DUMMIES],
        *[
            f"execute if score {n('noir')} matches 1 run " + glint(good, palais.FIRE, 2.6, "flame", 8, 0.4),
            *[
                f"execute if score {n('esprit')} matches 1.. if score {n(f'g{k}')} matches 0 run "
                + glint(good, s, 3.6, "flame", 8, 0.4)
                for k, s in enumerate(palais.GONGS, 1)
            ],
        ],
    )
    F(
        "cible",  # the dummy that burns
        *[
            glint(task("mannequins", f"scores={{mj_im_coup=1..,mj_im_cible={k}}}"), s, 2.3, "flame", 6)
            for k, s in enumerate(palais.DUMMIES, 1)
        ],
    )
    mark = lambda name, col: [{"text": "◆ ", "color": col}, {"text": SC(name), "color": col, "bold": True}]
    F(
        "role",  # only its player reads it
        "execute if score @s mj_retour matches 1.. run return 0",  # the way out is counting down
        "execute if score @s mj_im_joue matches 1.. run return 0",
        "execute if score @s mj_im_zen matches 1.. run return 0",
        "execute if entity @s[gamemode=spectator] run return 0",
        f"execute if score {n('esprit')} matches 1.. run return run {call('alerte')}",
        f"execute {game} if entity @s[tag=mj_im_imposteur] run return run {call('role_ombre')}",
        "execute if entity @s[tag=mj_im_the] run return run "
        + bar(say("Porte le thé au trône, sans courir", GREEN)),
        "execute if entity @s["
        + ",".join(f"tag=!mj_im_{k}" for k in work)
        + "] run return run "
        + bar(*mark("innocent", GREEN), say("   tâches finies : ouvre l'œil")),
        f"execute store result storage {ST} a.p int 1 run scoreboard players get @s mj_im_id",
        f"{call('role_taches')} with storage {ST} a",
    )
    F(
        "role_taches",
        "$" + bar(say("✎ ", YELLOW), *[held("r.p$(p)[].n", separator=" • ", interpret=True, color="white")]),
    )
    F(
        "role_ombre",
        "scoreboard players operation #v mj_n = @s mj_im_cd",
        "scoreboard players add #v mj_n 19",
        "scoreboard players operation #v mj_n /= #20 mj_n",
        f"scoreboard players operation #w mj_n = {n('sab')}",
        "scoreboard players add #w mj_n 19",
        "scoreboard players operation #w mj_n /= #20 mj_n",
        *[
            f"execute if score #v mj_n matches {a} if score #w mj_n matches {b} run "
            + bar(
                *mark("imposteur", RED),
                say("   lame "),
                say("prête", GREEN) if a == "0" else number("#v"),
                *([] if a == "0" else [say(" s")]),
                say("   sabotage "),
                say("prêt", GREEN) if b == "0" else number("#w"),
                *([] if b == "0" else [say(" s")]),
            )
            for a in ("0", "1..")
            for b in ("0", "1..")
        ],
    )
    F(
        "alerte",
        f"scoreboard players operation #v mj_n = {n('esprit')}",
        "scoreboard players operation #v mj_n /= #20 mj_n",
        bar(
            say("L'esprit s'éveille : ", RED),
            number("#v", col="white"),
            say(" s", RED),
            say("   gongs : jardin et bibliothèque", "white"),
        ),
    )
    F(
        "horloge",
        f"effect give {playing} saturation 2 0 true",
        # the time left, for the bar: of the meeting, or of the game
        f"scoreboard players operation #m mj_n = {n('c')}",
        f"execute {state(PLAY)} run scoreboard players set #m mj_n {20 * LIMIT}",
        f"execute {state(PLAY)} {visit} run scoreboard players set #m mj_n {20 * VISIT}",
        f"execute {state(PLAY)} run scoreboard players operation #m mj_n -= {n('jeu')}",
        "scoreboard players add #m mj_n 19",
        "scoreboard players operation #m mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"execute unless {state(PLAY)[3:]} run return 0",
        call("compte"),
        call("eclats"),
        f"execute if entity {task('mannequins', 'scores={mj_im_coup=1..}')} run {call('cible')}",
        f"execute as {playing} run {call('role')}",
        f"execute if score {n('esprit')} matches 1.. run " + sound(good, "block.note_block.bass", 0.7, 0.6),
    )
    F("oublie", *[f"tag @s remove mj_im_{k}" for k in (*MARKS, *work, *steps)])  # out of the game
    F(
        "sort",  # back in the lobby
        call("oublie"),
        "ride @s dismount",
        "execute if entity @s[team=mj_palais] run team leave @s",
        *[f"effect clear @s {k}" for k in ("resistance", "darkness", "invisibility")],
        call("vide"),
    )
    scores = (
        "id",
        "cd",
        "saut",
        "fait",
        "appel",
        "b",
        "zen",
        "coup",
        "cible",
        "a1",
        "a2",
        "a3",
        "a4",
        "rang",
        "joue",
        "page",
        "variante",
        "ouvre",
        "vise",
        "voix",
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[
            *(f"scoreboard players set #{k} mj_n {k}" for k in (4, TASKS, 20, 60, 100)),
            f"data modify storage {ST} couleurs set value [{','.join(str(col) for *_, col in COLOURS)}]",
            *(f"scoreboard objectives add mj_im_{k} dummy" for k in scores),
            "scoreboard objectives add mj_im_choix trigger",
            "team add mj_palais",
            "team modify mj_palais nametagVisibility never",  # a name would be read through the walls
            "team modify mj_palais collisionRule never",
            "team modify mj_palais seeFriendlyInvisibles false",  # nobody sees the dead
        ],
        windows=lambda frame: windows(frame, SC, g["hexa"], "masque"),
    )
