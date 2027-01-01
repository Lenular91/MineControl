"""Loup-garou: the rules, as functions of the data pack (the hamlet is in hameau.py).

The game is a clock that goes from state to state: cards, night (Cupid, then the seer and the wolves, then the
witch), dawn, talk, vote, verdict. Every choice is a number, the one of a player, sent by a chest menu or by
aiming at somebody from one's cushion. Nobody dies before a state that says so aloud, so a night tells nothing.
"""

from jeux.loup_garou import menus
from jeux.loup_garou.menus import NOTHING, POISON, SAVE
from moteur.commun import GR
from rendu.hud import pill, raw, row, seg

SIX = 6  # players; below, a visit of the hamlet
VISIT = 600  # seconds
CARDS, CUPID, WOLVES, WITCH, DAWN, HUNTER, TALK, VOTE, VERDICT = range(1, 10)
# Seconds of each state
LAST = {CARDS: 14, CUPID: 25, WOLVES: 35, WITCH: 25, DAWN: 8, HUNTER: 20, TALK: 120, VOTE: 30, VERDICT: 8}
NIGHT = range(CUPID, WITCH + 1)
AIM, STEP = 48, 0.5  # steps of a look across the fire
ROSE, GREY, YELLOW, RED, BLUE, GREEN = "#ff9ecf", "gray", "#ffd65c", "#ff7a7a", "#7fc8ff", "#9be37a"
# Tag, name, colour, players needed, what it does
ROLES = [
    ("loup", "Loup-garou", RED, 0, "chaque nuit, choisis une victime avec ta meute"),
    ("voyante", "Voyante", "#d59bff", 0, "chaque nuit, découvre le rôle d'un joueur"),
    ("sorciere", "Sorcière", "#7fe3c0", 0, "une potion pour sauver, une potion pour tuer"),
    ("chasseur", "Chasseur", "#ffb35c", 8, "si tu meurs, emporte quelqu'un avec toi"),
    ("cupidon", "Cupidon", "#ff85a8", 10, "la première nuit, lie deux amoureux"),
    ("petite", "Petite fille", "#ffe08a", 12, "la nuit, lis ce que se disent les loups"),
    ("villageois", "Villageois", GREEN, 0, "observe, débats, et vote contre les loups"),
]
MARKS = ("vivant", "regarde", "classe", "moi", "la", "non", "fait", "pret", "victime", "poison", "amour")
MARKS += ("menu", "vie", "mort", "tire", "meurt", *(r[0] for r in ROLES))
# Chest menus: name, title, who may be chosen reads this
MENUS = [
    ("cupidon", "lie deux amoureux", "Clique pour le choisir", ""),
    ("voyante", "qui veux-tu démasquer ?", "Clique pour voir son rôle", ""),
    ("loups", "qui dévorer ?", "Clique pour viser ce joueur", ""),
    ("poison", "qui empoisonner ?", "Clique pour verser la potion", ""),
    ("chasseur", "qui emporter ?", "Clique pour tirer", ""),
    ("vote", "contre qui votes-tu ?", "Clique pour voter contre ce joueur", "Voter blanc"),
]


def when(i):
    """What makes the bar change: a visit, then the states."""
    return (
        f"if score #{i}_seul mj_n matches 1",
        [
            ("Cartes ", f"if score #{i}_e mj_n matches {CARDS}"),
            ("Nuit ", f"if score #{i}_e mj_n matches {CUPID}..{WITCH}"),
            ("Aube ", f"if score #{i}_e mj_n matches {DAWN}"),
            ("Chasseur ", f"if score #{i}_e mj_n matches {HUNTER}"),
            ("Débat ", f"if score #{i}_e mj_n matches {TALK}"),
            ("Vote ", f"if score #{i}_e mj_n matches {VOTE}"),
            ("Verdict ", f"if score #{i}_e mj_n matches {VERDICT}"),
        ],
    )


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    visit, states = when(i)
    lives = pill("coeur", *kit.left("#ff8a8a", " en vie"))
    return [
        ("", row(lives)),
        *((f"execute {c} run ", row(lives, pill("sablier", seg(name, GR), *kit.time))) for name, c in states),
        (
            f"execute {visit} run ",
            row(
                pill(
                    "oeil",
                    seg("Visite libre ", "#ffb35c"),
                    raw(f"$({i})", "white"),
                    seg(f"/{SIX}", GR),
                ),
                kit.live,
            ),
        ),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST = f"{NS}:loup"
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"  # the dead too, until they leave
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    one = lambda *tags, limit=0: (
        "@a["
        + ",".join(f"tag={'!' if t[0] == '!' else ''}mj_lg_{t.lstrip('!')}" for t in tags)
        + (f",limit={limit}]" if limit else "]")
    )
    alive = one("vivant")
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    state = lambda *k: f"if score {n('e')} matches {k[0]}" + (f"..{k[-1]}" if len(k) > 1 else "")
    visit = f"if score {n('seul')} matches 1"
    game = f"if score {n('seul')} matches 0"
    me = {"selector": "@s", "color": "white", "bold": True}
    them = {"selector": "@a[tag=mj_lg_la]", "color": "white", "bold": True}
    role = {"storage": ST, "nbt": "r", "interpret": True}
    say = lambda text, col=GREY: {"text": text, "color": col, "bold": False}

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
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    horn = (
        'goat_horn[item_model="minecraft:bell",custom_name={text:"Choisir",color:"%s",italic:false},lore=['
        '{text:"Clic droit : ouvrir la liste des joueurs",color:"gray",italic:false},'
        '{text:"Au vote, regarde un joueur et clique",color:"gray",italic:false}],'
        'custom_data={mj:"choisir"},max_stack_size=1,'
        'instrument={sound_event:"minecraft:intentionally_empty",use_duration:0.5f,range:1f,description:""},'
        'use_cooldown={seconds:0.5f,cooldown_group:"%s:choisir"},'
        "tooltip_display={hidden_components:[instrument]}]" % (ROSE, NS)
    )
    # Black on the whole screen of who sleeps; worn on the head, seen by nobody
    sleep = (
        f'paper[item_model="{NS}:nuit",custom_name={{text:"Tu dors",color:"gray",italic:false}},'
        f'equippable={{slot:"head",camera_overlay:"{NS}:misc/nuit"}},enchantments={{"minecraft:binding_curse":1}},'
        'enchantment_glint_override=false,custom_data={mj:"nuit"}]'
    )

    # ------------------------------------------------------------------ start
    keep = ("t", "seul", "k", "e", "c", "nuit", "fini", "jour")
    zero = [f"scoreboard players set {n(k)} 0" for k in keep]
    clean = ["kill @e[tag=mj_lg_ent]", *zero]
    dusk = f"execute in {NS}:arenes run time set 13000"
    F("pret", *clean, dusk, f"schedule clear {NS}:{i}/sortie")
    F(
        "depart",
        *clean,
        *[f"tag {playing} remove mj_lg_{k}" for k in MARKS],
        f"scoreboard players set #{i}_ciel mj_n 13000",
        f"scoreboard players set #{i}_vers mj_n 13000",
        at(playing, "vide"),
    )
    F(
        "vide",  # nothing of the last game on the player
        'clear @s goat_horn[custom_data~{mj:"choisir"}]',
        'clear @s paper[custom_data~{mj:"carte"}]',
        "scoreboard players set @s mj_tir 0",
        "scoreboard players set @s mj_lg_vise 0",
        "scoreboard players set @s mj_lg_choix 0",
        call("reveil"),
        call("libre"),
    )
    F("libre", *[f"attribute @s {a} modifier remove {NS}:assis" for a in ("movement_speed", "jump_strength")])
    F(
        "fige",
        *[
            f"attribute @s {a} modifier add {NS}:assis -1 add_multiplied_total"
            for a in ("movement_speed", "jump_strength")
        ],
    )
    F("reveil", 'clear @s paper[custom_data~{mj:"nuit"}]')
    F("dors", f"item replace entity @s armor.head with {sleep}")

    seats, homes, den = g["seats"], g["homes"], g["den"]
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches ..{SIX - 1} run return run {call('visites')}",
        "scoreboard players set #id mj_n 0",
        f"data modify storage {ST} noms set value []",
        f"execute as @a[tag=mj_vivant_{i},sort=random] run {call('entre')}",
        # one wolf for four players
        "scoreboard players operation #lu mj_n = #n mj_n",
        "scoreboard players set #4 mj_n 4",
        "scoreboard players operation #lu mj_n /= #4 mj_n",
        call("des_loups"),
        *[
            f"execute if score #n mj_n matches {least}.. as "
            f"@a[tag=mj_lg_vivant,scores={{mj_lg_role=7}},sort=random,limit=1] run {call('est_' + tag)}"
            for tag, _, _, least, _ in ROLES[1:-1]
        ],
        at(alive, "carte"),
        f"execute as {one('loup')} run {call('meute')}",
        at(alive, "assied"),
        tell(
            here,
            say("Des loups-garous se cachent dans le hameau. ", "white"),
            say("Ta carte est secrète : lis-la, puis la nuit tombera."),
        ),
        call(f"etat_{CARDS}"),
        call("sieges"),
        f"execute as {alive} run {call('monte')}",
    )
    F(
        "entre",
        "scoreboard players add #id mj_n 1",
        "scoreboard players operation @s mj_lg_id = #id mj_n",
        "scoreboard players set @s mj_lg_role 7",
        "tag @s add mj_lg_vivant",
        "team join mj_hameau @s",
        "effect give @s resistance infinite 4 true",
        call("vide"),
        call("fige"),
        # the name of the player, read on their own head
        "item replace entity @s weapon.offhand with player_head",
        'item modify entity @s weapon.offhand {function:"minecraft:fill_player_head",entity:"this"}',
        f'data modify storage {ST} noms append from entity @s equipment.offhand.components."minecraft:profile".name',
        "item replace entity @s weapon.offhand with air",
        f"item replace entity @s hotbar.4 with {horn}",
    )
    F(
        "des_loups",  # not twice the same player before the others had their turn
        "execute if score #lu mj_n matches ..0 run return 0",
        "scoreboard players remove #lu mj_n 1",
        "execute unless entity @a[tag=mj_lg_vivant,scores={mj_lg_role=7},tag=!mj_lg_deja]"
        " run tag @a[tag=mj_lg_vivant,scores={mj_lg_role=7}] remove mj_lg_deja",
        "execute as @a[tag=mj_lg_vivant,scores={mj_lg_role=7},tag=!mj_lg_deja,sort=random,limit=1]"
        f" run {call('est_loup')}",
        call("des_loups"),
    )
    for k, (tag, *_) in enumerate(ROLES[:-1], 1):
        extra = {
            "loup": ["tag @s add mj_lg_deja"],
            "sorciere": ["tag @s add mj_lg_vie", "tag @s add mj_lg_mort"],
        }
        F(
            f"est_{tag}",
            f"scoreboard players set @s mj_lg_role {k}",
            f"tag @s add mj_lg_{tag}",
            *extra.get(tag, []),
        )
    F(
        "role_de",  # the name of the role of @s, for a message
        *[
            f"execute if score @s mj_lg_role matches {k} run data modify storage {ST} r set value "
            + SNBT({"text": name, "color": col, "bold": True})
            for k, (_, name, col, _, _) in enumerate(ROLES, 1)
        ],
    )
    L = []
    for k, (_, name, col, _, power) in enumerate(ROLES, 1):
        when_ = f"execute if score @s mj_lg_role matches {k} run "
        L += [when_ + line for line in title("@s", name, power, col, 110)]
        L += [
            when_
            + tell("@s", say("Ton rôle : "), {"text": name, "color": col, "bold": True}, say(f", {power}.")),
            when_ + 'item replace entity @s hotbar.0 with paper[custom_data={mj:"carte"},custom_name='
            f'{{text:"Ta carte : {name}",color:"{col}",italic:false}},'
            f'lore=[{{text:"{power[0].upper() + power[1:]}",color:"gray",italic:false}}]]',
        ]
    F("carte", *L, "playsound item.book.page_turn master @s ~ ~ ~ 1 0.8")
    F(
        "meute",
        tell("@s", say("Ta meute : ", RED), {"selector": one("loup"), "color": "white"}),
        tell(
            "@s",
            say("La nuit, parle à ta meute avec ", "white"),
            {
                "text": "/loup ton message",
                "color": YELLOW,
                "click_event": {"action": "suggest_command", "command": "/loup "},
            },
        ),
    )
    F("visites", f"scoreboard players set {n('seul')} 1", at(playing, "visite"))
    F(
        "visite",
        "tag @s add mj_lg_vivant",
        "effect give @s resistance infinite 4 true",
        *title("@s", "visite libre", "promène-toi dans le hameau"),
        tell("@s", say(f"La partie commence dès que vous êtes {SIX}.", "white")),
    )
    F(
        "arrive",  # somebody enters while the game is on
        f"execute if score {n('t')} matches ..4 run return run {call('rejoint')}",
        f"execute {visit} run return run {call('rejoint')}",
        "tag @s add mj_lg_regarde",
        call("regarde"),
    )
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        call("place"),
        f"execute if score {n('t')} matches ..4 run return 0",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches {SIX}.. run return run {call('reprise')}",
        call("visite"),
    )
    F("reprise", tell(here, me, say(" arrive : la partie commence !")), call("depart"))
    F(
        "place",
        f"scoreboard players add {n('k')} 1",
        *[
            f"execute if score {n('k')} matches {k} run tp @s {x + 0.5} {y} {z + 0.5} 180 0"
            for k, (x, y, z) in enumerate(g["starts"], 1)
        ],
    )
    F(
        "regarde",
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        *title("@s", "tu regardes", "vole où tu veux, et ne dis rien aux joueurs"),
        f"function {NS}:spectre/aide",
    )

    # ------------------------------------------------------------------ places
    F(
        "sieges",  # what holds a player on their cushion, and the votes above
        *[
            f"execute if entity @a[tag=mj_lg_vivant,scores={{mj_lg_id={k}}}] in {NS}:arenes run "
            f"summon {kind} {x} {y + up} {z} {{Tags:[mj_lg_ent,mj_lg_{tag},mj_lg_{tag}_{k}]{more}}}"
            for k, (x, y, z, _) in enumerate(seats, 1)
            for kind, tag, up, more in (
                ("item_display", "siege", 0, ""),
                (
                    "text_display",
                    "voix",
                    2.1,
                    ',billboard:"vertical",background:0,shadow:1b,view_range:2f,brightness:{sky:15,block:15}',
                ),
            )
        ],
        *[
            f"scoreboard players set @e[tag=mj_lg_{tag}_{k}] mj_lg_id {k}"
            for k in range(1, len(seats) + 1)
            for tag in ("siege", "voix")
        ],
    )
    spot = lambda who, places: [
        f"execute if score @s {who} matches {k} run tp @s {x} {y} {z} {yaw} 0"
        for k, (x, y, z, yaw) in enumerate(places, 1)
    ]
    F("assied", *spot("mj_lg_id", [(x, y + 0.1, z, yaw) for x, y, z, yaw in seats]))
    F(
        "monte",  # again and again: a player gets up when they crouch
        *[
            f"execute if score @s mj_lg_id matches {k} run ride @s mount @e[tag=mj_lg_siege_{k},limit=1]"
            for k in range(1, len(seats) + 1)
        ],
    )
    F("maison", "ride @s dismount", *spot("mj_lg_id", homes))
    F(
        "tanniere",
        call("reveil"),
        "scoreboard players add #k mj_n 1",
        *[
            f"execute if score #k mj_n matches {k} run tp @s {x} {y} {z} {yaw} 0"
            for k, (x, y, z, yaw) in enumerate(den, 1)
        ],
    )

    # ------------------------------------------------------------------ menus
    names = range(1, len(seats) + 1)
    F(
        "liste",  # who can be chosen: the living, but not those marked "non"
        f"data modify storage {ST} m merge value {{" + ",".join(f'j{k}:"-"' for k in names) + "}",
        *[
            f"execute if entity @a[tag=mj_lg_vivant,tag=!mj_lg_non,scores={{mj_lg_id={k}}}]"
            f" run data modify storage {ST} m.j{k} set from storage {ST} noms[{k - 1}]"
            for k in names
        ],
        "tag @a remove mj_lg_non",
        f"{call('ouvre')} with storage {ST} m",
    )
    F(
        "ouvre",
        "tag @s add mj_lg_menu",
        "$zmenu open mj_lg_$(menu) @s false " + " ".join(f"j{k}:$(j{k})" for k in names),
    )
    # A window forgotten open. A macro: the plugin's commands are unknown while the functions are loaded
    F("ferme", "tag @s remove mj_lg_menu", "$zmenu open mj_lg_$(menu) @s false")
    menu = lambda name: f'data modify storage {ST} m set value {{menu:"{name}"}}'
    F("menu_cupidon", menu("cupidon"), f"tag {one('amour')} add mj_lg_non", call("liste"))
    F("menu_voyante", menu("voyante"), "tag @s add mj_lg_non", call("liste"))
    F("menu_loups", menu("loups"), f"tag {one('loup')} add mj_lg_non", call("liste"))
    F("menu_poison", menu("poison"), "tag @s add mj_lg_non", call("liste"))
    F("menu_chasseur", menu("chasseur"), call("liste"))
    F("menu_vote", menu("vote"), "tag @s add mj_lg_non", call("liste"))
    F(
        "menu_sorciere",
        f'data modify storage {ST} m set value {{v:"-",m:"-"}}',
        f'execute if entity @s[tag=mj_lg_mort] run data modify storage {ST} m.m set value "1"',
        *[
            f"execute if entity @s[tag=mj_lg_vie] if entity @a[tag=mj_lg_vivant,tag=mj_lg_victime,scores={{mj_lg_id={k}}}]"
            f" run data modify storage {ST} m.v set from storage {ST} noms[{k - 1}]"
            for k in names
        ],
        f"{call('ouvre_sorciere')} with storage {ST} m",
    )
    F("ouvre_sorciere", "tag @s add mj_lg_menu", "$zmenu open mj_lg_sorciere @s false v:$(v) m:$(m)")
    F(
        "menu",  # the list this player can use now, if there is one
        f"execute {state(CUPID)} if entity @s[tag=mj_lg_cupidon] run return run {call('menu_cupidon')}",
        f"execute {state(WOLVES)} if entity @s[tag=mj_lg_voyante,tag=!mj_lg_fait] run return run {call('menu_voyante')}",
        f"execute {state(WOLVES)} if entity @s[tag=mj_lg_loup] run return run {call('menu_loups')}",
        f"execute {state(WITCH)} if entity @s[tag=mj_lg_sorciere,tag=!mj_lg_fait] run return run {call('menu_sorciere')}",
        f"execute {state(HUNTER)} if entity @s[tag=mj_lg_tire] run return run {call('menu_chasseur')}",
        f"execute {state(VOTE)} if entity @s[tag=mj_lg_vivant] run return run {call('menu_vote')}",
        bar(say("Rien à choisir pour le moment")),
    )

    # ------------------------------------------------------------------ a click, an order
    F(
        "clic",
        "scoreboard players set @s mj_tir 0",
        f"execute {state(TALK)} if entity @s[tag=mj_lg_vivant] run return run {call('pret_a_voter')}",
        f"execute {state(VOTE)} if entity @s[tag=mj_lg_vivant] run return run {call('regard')}",
        call("menu"),
    )
    F(
        "regard",  # who is looked at, across the fire; nobody: the list opens
        "tag @s add mj_lg_moi",
        "scoreboard players set #pas mj_n 0",
        "scoreboard players set #vu mj_n 0",
        f"execute anchored eyes positioned ^ ^ ^1 run {call('avance')}",
        "tag @s remove mj_lg_moi",
        f"execute if score #vu mj_n matches 0 run return run {call('menu_vote')}",
        "scoreboard players operation @s mj_lg_choix = #vu mj_n",
    )
    F(
        "avance",
        "scoreboard players add #pas mj_n 1",
        "execute positioned ~ ~-1 ~ as @p[tag=mj_lg_vivant,tag=!mj_lg_moi,distance=..1]"
        " run return run scoreboard players operation #vu mj_n = @s mj_lg_id",
        f"execute if score #pas mj_n matches ..{AIM} positioned ^ ^ ^{STEP} run {call('avance')}",
    )
    F(
        "pret_a_voter",
        "execute if entity @s[tag=mj_lg_pret] run return 0",
        "tag @s add mj_lg_pret",
        f"execute store result score #a mj_n if entity {one('vivant', 'pret')}",
        f"execute store result score #b mj_n if entity {alive}",
        tell(
            here,
            me,
            say(" est prêt à voter ("),
            {"score": {"name": "#a", "objective": "mj_n"}, "color": YELLOW},
            say("/"),
            {"score": {"name": "#b", "objective": "mj_n"}, "color": "white"},
            say(")"),
        ),
        "scoreboard players operation #a mj_n += #a mj_n",
        f"execute if score #a mj_n > #b mj_n run {call('presse')}",
    )
    F("presse", f"execute if score {n('c')} matches 61.. run scoreboard players set {n('c')} 60")
    F(
        "ordre",  # @s chose; the number of a player, or one of the three others
        "tag @s remove mj_lg_menu",  # a choice closes the window
        "scoreboard players operation #o mj_n = @s mj_lg_choix",
        "scoreboard players set @s mj_lg_choix 0",
        "scoreboard players enable @s mj_lg_choix",
        "tag @a remove mj_lg_la",
        f"execute as {alive} if score @s mj_lg_id = #o mj_n run tag @s add mj_lg_la",
        f"execute {state(CUPID)} if entity @s[tag=mj_lg_cupidon] if entity {one('la')} run return run {call('ordre_cupidon')}",
        f"execute {state(WOLVES)} if entity @s[tag=mj_lg_voyante,tag=!mj_lg_fait,tag=!mj_lg_la] if entity {one('la')} run return run {call('ordre_voyante')}",
        f"execute {state(WOLVES)} if entity @s[tag=mj_lg_loup] if entity {one('la', '!loup')} run return run {call('ordre_loup')}",
        f"execute {state(WITCH)} if entity @s[tag=mj_lg_sorciere,tag=!mj_lg_fait] run return run {call('ordre_sorciere')}",
        f"execute {state(HUNTER)} if entity @s[tag=mj_lg_tire] if entity {one('la')} run return run {call('ordre_chasseur')}",
        f"execute {state(VOTE)} if entity @s[tag=mj_lg_vivant,tag=!mj_lg_la] run return run {call('ordre_vote')}",
    )
    F(
        "ordre_cupidon",
        f"execute if entity {one('la', 'amour')} run return 0",
        f"tag {one('la')} add mj_lg_amour",
        f"execute store result score #a mj_n if entity {one('amour')}",
        f"execute if score #a mj_n matches 1 run return run {call('menu_cupidon')}",
        tell("@s", say("Les amoureux : ", ROSE), {"selector": one("amour"), "color": "white"}),
        call("presse"),
    )
    F(
        "ordre_voyante",
        "tag @s add mj_lg_fait",
        f"execute as {one('la')} run {call('role_de')}",
        *title("@s", "tu vois...", [them, say(" : ", "white"), role], "#d59bff", 80),
        tell("@s", them, say(" est "), role, say(".")),
        "playsound block.amethyst_block.chime master @s ~ ~ ~ 1 0.8",
        call("pressent"),
    )
    F(
        "ordre_loup",
        "scoreboard players operation @s mj_lg_vise = #o mj_n",
        tell(one("loup"), me, say(" vise ", RED), them),
        "playsound entity.wolf.growl master @s ~ ~ ~ 0.4 0.8",
        call("pressent"),
    )
    F(
        "pressent",  # everybody has acted: the night goes on
        f"execute if entity {one('vivant', 'voyante', '!fait')} run return 0",
        "execute if entity @a[tag=mj_lg_vivant,tag=mj_lg_loup,scores={mj_lg_vise=0}] run return 0",
        call("depouille"),
        f"execute store result score #a mj_n if entity {one('vivant', 'loup')}",
        f"execute if score #max mj_n = #a mj_n run {call('presse')}",  # the pack agrees
    )
    F(
        "ordre_sorciere",
        f"execute if score #o mj_n matches {SAVE} if entity @s[tag=mj_lg_vie] if entity {one('vivant', 'victime')}"
        f" run return run {call('sauve')}",
        f"execute if score #o mj_n matches {POISON} if entity @s[tag=mj_lg_mort] run return run {call('menu_poison')}",
        f"execute if entity {one('la')} if entity @s[tag=mj_lg_mort,tag=!mj_lg_la] run return run {call('empoisonne')}",
        f"execute if score #o mj_n matches {NOTHING} run tag @s add mj_lg_fait",
        f"execute if score #o mj_n matches {NOTHING} run {call('presse')}",
    )
    F(
        "sauve",
        tell("@s", say("Tu sauves ", GREEN), {"selector": one("victime"), "color": "white"}, say(".")),
        "tag @a remove mj_lg_victime",
        "tag @s remove mj_lg_vie",
        "playsound block.brewing_stand.brew master @s ~ ~ ~ 1 1.2",
        "execute if entity @s[tag=!mj_lg_mort] run tag @s add mj_lg_fait",
        f"execute if entity @s[tag=!mj_lg_mort] run return run {call('presse')}",
        call("menu_sorciere"),  # the other potion is still there
    )
    F(
        "empoisonne",
        f"tag {one('la')} add mj_lg_poison",
        "tag @s remove mj_lg_mort",
        "tag @s add mj_lg_fait",
        tell("@s", say("Tu empoisonnes ", RED), them, say(".")),
        "playsound block.brewing_stand.brew master @s ~ ~ ~ 1 0.6",
        call("presse"),
    )
    F("ordre_chasseur", f"tag {one('la')} add mj_lg_meurt", f"scoreboard players set {n('c')} 1")
    F(
        "ordre_vote",
        f"execute if score #o mj_n matches {SAVE}..{POISON} run return 0",
        "execute if score #o mj_n = @s mj_lg_vise run return 0",
        f"execute if score #o mj_n matches ..20 unless entity {one('la')} run return 0",
        "scoreboard players operation @s mj_lg_vise = #o mj_n",
        f"execute if entity {one('la')} run " + tell(here, me, say(" vote contre "), them),
        f"execute if score #o mj_n matches {NOTHING} run " + tell(here, me, say(" vote blanc")),
        "playsound block.note_block.hat master @s ~ ~ ~ 1 1.2",
        call("depouille"),
        call("affiche"),
        f"execute unless entity @a[tag=mj_lg_vivant,scores={{mj_lg_vise=0}}] run {call('presse')}",
    )
    F(
        "depouille",  # voices of each player in mj_lg_voix, the most in #max, how many have it in #ex
        f"scoreboard players set {alive} mj_lg_voix 0",
        "scoreboard players set #max mj_n 0",
        f"execute as @a[tag=mj_lg_vivant,scores={{mj_lg_vise=1..20}}] run {call('voix')}",
        f"scoreboard players operation #max mj_n > {alive} mj_lg_voix",
        "scoreboard players set #ex mj_n 0",
        f"execute as {alive} if score @s mj_lg_voix = #max mj_n run scoreboard players add #ex mj_n 1",
    )
    F(
        "voix",
        "scoreboard players operation #o2 mj_n = @s mj_lg_vise",
        f"execute as {alive} if score @s mj_lg_id = #o2 mj_n run scoreboard players add @s mj_lg_voix 1",
    )
    F("affiche", f"execute as {alive} run {call('affiche_un')}")
    F(
        "affiche_un",
        "scoreboard players operation #v mj_n = @s mj_lg_voix",
        "scoreboard players operation #o2 mj_n = @s mj_lg_id",
        f"execute as @e[tag=mj_lg_voix] if score @s mj_lg_id = #o2 mj_n run {call('ecrit')}",
    )
    F(
        "ecrit",
        'execute if score #v mj_n matches 0 run return run data modify entity @s text set value ""',
        "data modify entity @s text set value "
        + SNBT(
            [
                {"score": {"name": "#v", "objective": "mj_n"}, "color": YELLOW, "bold": True},
                {"text": " voix", "color": "white", "bold": False},
            ]
        ),
    )
    F(
        "dit",  # /loup: the pack talks at night, the little girl and the dead listen
        f'execute unless data storage {ST} dit run return run tellraw @s {{text:"Message refusé : n\'utilise pas de guillemets.",color:"red"}}',
        f"execute {state(WOLVES)} {game} if score {n('p')} matches 2 if entity @s[tag=mj_lg_vivant,tag=mj_lg_loup]"
        f" run return run {call('dit_meute')}",
        'tellraw @s {text:"Seuls les loups se parlent, et seulement la nuit.",color:"gray"}',
    )
    heard = {"storage": ST, "nbt": "dit", "interpret": True, "color": "white", "bold": False}
    F(
        "dit_meute",
        f"tellraw {one('loup', 'vivant')} " + SNBT(["", say("[meute] ", RED), me, say(" : "), heard]),
        f"tellraw @a[tag=mj_{i},gamemode=spectator] "
        + SNBT(["", say("[meute] ", RED), me, say(" : "), heard]),
        f"tellraw {one('petite', 'vivant')} " + SNBT(["", say("Tu entends un loup : ", "#ffe08a"), heard]),
    )

    # ------------------------------------------------------------------ states: etat_k begins, fin_k ends
    enter = lambda k: [
        f'execute as @a[tag=mj_lg_menu] run {call("ferme")} {{menu:"ferme"}}',
        f"scoreboard players set {n('e')} {k}",
        f"scoreboard players set {n('c')} {20 * LAST[k]}",
        "scoreboard players set @a[tag=mj_%s] mj_lg_choix 0" % i,
        f"scoreboard players enable {playing} mj_lg_choix",
        f"scoreboard players set {playing} mj_tir 0",
    ]
    sky = lambda t: f"scoreboard players set #{i}_vers mj_n {t}"  # counted from one day to the next
    asleep = lambda small: title(one("vivant", "!moi"), "nuit", small, "#8a93c9", 60)
    F(f"etat_{CARDS}", *enter(CARDS))
    F(f"fin_{CARDS}", call("nuit"))
    F(
        "nuit",
        f"scoreboard players add {n('nuit')} 1",
        f"execute if score #{i}_ciel mj_n matches 24000.. run scoreboard players set #{i}_ciel mj_n 12500",
        sky(18000),
        "team modify mj_hameau nametagVisibility never",  # a name would be read through the walls
        at(alive, "maison"),
        f"execute as {alive} run {call('dors')}",
        *[f"tag @a remove mj_lg_{k}" for k in ("fait", "victime", "poison", "pret", "meurt")],
        f"scoreboard players set {playing} mj_lg_vise 0",
        f"scoreboard players set {playing} mj_lg_voix 0",
        call("affiche"),
        tell(
            here, say("La nuit tombe sur le hameau. ", "#8a93c9"), say("Micros coupés, tout le monde dort.")
        ),
        sound(here, "block.bell.use", 1, 0.5),
        f"execute if score {n('nuit')} matches 1 if entity {one('vivant', 'cupidon')} run return run {call(f'etat_{CUPID}')}",
        call(f"etat_{WOLVES}"),
    )
    awake = lambda role_, small, name, col: [
        f"tag {one('vivant', role_)} add mj_lg_moi",
        f"execute as {one('vivant', role_)} run {call('reveil')}",
        *title(one("vivant", role_), name, small, col, 40),
    ]
    F(
        f"etat_{CUPID}",
        *enter(CUPID),
        *awake("cupidon", "lie deux amoureux", "à toi, cupidon", "#ff85a8"),
        *asleep("Cupidon choisit deux amoureux"),
        "tag @a remove mj_lg_moi",
        at(one("vivant", "cupidon"), "menu_cupidon"),
    )
    F(
        f"fin_{CUPID}",
        # the time is up: chance chooses who is missing
        f"execute store result score #a mj_n if entity {one('amour')}",
        f"execute if score #a mj_n matches ..1 run tag {one('vivant', '!amour')[:-1]},sort=random,limit=1] add mj_lg_amour",
        f"execute if score #a mj_n matches 0 run tag {one('vivant', '!amour')[:-1]},sort=random,limit=1] add mj_lg_amour",
        *title(
            one("amour"),
            "amoureux",
            [{"selector": one("amour"), "color": "white"}],
            "#ff85a8",
            80,
        ),
        tell(
            one("amour"),
            say("Cupidon a lié ", "#ff85a8"),
            {"selector": one("amour"), "color": "white"},
            say(". Si l'un meurt, l'autre aussi."),
        ),
        f"execute as {one('vivant', 'cupidon')} run {call('dors')}",
        call(f"etat_{WOLVES}"),
    )
    F(
        f"etat_{WOLVES}",
        *enter(WOLVES),
        "scoreboard players set #k mj_n 0",
        *awake("voyante", "découvre le rôle d'un joueur", "à toi, voyante", "#d59bff"),
        *awake("loup", "choisissez ensemble votre victime", "la meute se lève", RED),
        *awake("petite", "écoute ce que disent les loups", "tu ne dors pas", "#ffe08a"),
        # those Cupid has just linked are reading so
        f"execute if score {n('nuit')} matches 1 run tag {one('vivant', 'amour')} add mj_lg_moi",
        *asleep("les loups rôdent, la voyante veille"),
        "tag @a remove mj_lg_moi",
        at(one("vivant", "loup"), "tanniere"),
        sound(here, "entity.wolf_angry.growl", 0.7, 0.6),
        at(one("vivant", "voyante"), "menu_voyante"),
        at(one("vivant", "loup"), "menu_loups"),
        tell(
            one("vivant", "loup"),
            say("Parle à ta meute : ", RED),
            {
                "text": "/loup ton message",
                "color": YELLOW,
                "click_event": {"action": "suggest_command", "command": "/loup "},
            },
        ),
    )
    F(
        f"fin_{WOLVES}",
        call("depouille"),
        # the most wanted; chance decides when the pack does not agree
        "execute if score #max mj_n matches 1.. as @a[tag=mj_lg_vivant,sort=random] if score @s mj_lg_voix = #max mj_n"
        f" run {call('cible')}",
        "tag @a remove mj_lg_fait",
        at(one("vivant", "loup"), "maison"),
        *[f"execute as {one('vivant', r)} run {call('dors')}" for r in ("loup", "voyante", "petite")],
        call(f"etat_{WITCH}"),
    )
    F("cible", f"execute unless entity {one('victime')} run tag @s add mj_lg_victime")
    F(
        f"etat_{WITCH}",
        *enter(WITCH),
        *awake("sorciere", "tes potions t'attendent", "à toi, sorcière", "#7fe3c0"),
        *asleep("la sorcière prépare ses potions"),
        "tag @a remove mj_lg_moi",
        sound(here, "block.brewing_stand.brew", 0.4, 0.8),
        # nobody to wait for: the pause stays, but short
        f"execute unless entity {one('vivant', 'sorciere')} run scoreboard players set {n('c')} 100",
        f"execute as {one('vivant', 'sorciere', '!vie', '!mort')} run scoreboard players set {n('c')} 100",
        at(one("vivant", "sorciere"), "sorciere"),
    )
    F(
        "sorciere",
        "execute if entity @s[tag=!mj_lg_vie,tag=!mj_lg_mort] run return run "
        + tell("@s", say("Tu n'as plus de potion.")),
        f"execute if entity @s[tag=mj_lg_vie] if entity {one('victime')} run "
        + tell(
            "@s",
            say("Cette nuit, les loups ont choisi "),
            {"selector": one("victime"), "color": "white"},
            say("."),
        ),
        call("menu_sorciere"),
    )
    F(f"fin_{WITCH}", call(f"etat_{DAWN}"))
    gather = [
        "team modify mj_hameau nametagVisibility always",
        f"execute as {alive} run {call('reveil')}",
        at(alive, "assied"),
        f"execute as {alive} run {call('monte')}",
    ]
    F(
        f"etat_{DAWN}",
        *enter(DAWN),
        f"scoreboard players add {n('jour')} 1",
        sky(24500),
        *gather,
        f"tag {one('vivant', 'victime')} add mj_lg_meurt",
        f"tag {one('vivant', 'poison')} add mj_lg_meurt",
        *title(here, "le jour se lève", "le hameau compte ses habitants", YELLOW, 40),
        sound(here, "block.bell.use", 1, 1.2),
    )
    F(
        "aube",  # the sun is up: the hamlet finds out
        f"execute unless entity {one('vivant', 'meurt')} run "
        + tell(here, say("Cette nuit, personne n'est mort.", GREEN)),
        "scoreboard players set #cause mj_n 1",
        call("tombent"),
    )
    F(
        "tombent",  # everyone marked, then those they take with them
        f"execute as {one('vivant', 'meurt')} at @s run {call('mort')}",
        "tag @a remove mj_lg_meurt",
    )
    F(
        "mort",  # as the player
        "execute unless entity @s[tag=mj_lg_vivant] run return 0",
        "tag @a remove mj_lg_la",
        "tag @s add mj_lg_la",
        "tag @s remove mj_lg_vivant",
        call("role_de"),
        *[
            f"execute if score #cause mj_n matches {k} run " + tell(here, them, say(text), role, say("."))
            for k, text in enumerate(
                (
                    " n'a pas survécu à la nuit. C'était : ",
                    " est éliminé par le hameau. C'était : ",
                    " tombe sous la flèche du chasseur. C'était : ",
                    " meurt de chagrin. C'était : ",
                ),
                1,
            )
        ],
        *title("@s", "éliminé !", "suis la partie sans rien dire", RED),
        f"title @a[tag=mj_{i},tag=!mj_lg_la] times 5 50 10",
        f"title @a[tag=mj_{i},tag=!mj_lg_la] subtitle " + SNBT([them, say(" : ", "white"), role]),
        f"title @a[tag=mj_{i},tag=!mj_lg_la] title "
        + SNBT({"text": SC("un mort"), "color": RED, "bold": True}),
        sound(here, "block.bell.resonate", 1, 0.7),
        call("stele"),
        "particle cherry_leaves ~ ~1.5 ~ 0.6 0.6 0.6 0 40",
        # the hunter keeps their cushion until they have shot
        "execute if entity @s[tag=mj_lg_chasseur] run tag @s add mj_lg_tire",
        f"execute if entity @s[tag=!mj_lg_chasseur] run {call('fantome')}",
        f"execute if entity @s[tag=mj_lg_amour] as {one('vivant', 'amour')} at @s run {call('chagrin')}",
    )
    F(
        "chagrin",  # the others marked keep their own reason
        "scoreboard players operation #avant mj_n = #cause mj_n",
        "scoreboard players set #cause mj_n 4",
        call("mort"),
        "scoreboard players operation #cause mj_n = #avant mj_n",
    )
    F(
        "stele",  # what stays above their cushion
        "scoreboard players operation #o2 mj_n = @s mj_lg_id",
        "execute as @e[tag=mj_lg_voix] if score @s mj_lg_id = #o2 mj_n run data modify entity @s text set value "
        + SNBT([{"selector": "@a[tag=mj_lg_la]", "color": GREY}, {"text": "\n"}, role]),
    )
    F(
        "fantome",
        "ride @s dismount",
        call("vide"),
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        f"function {NS}:spectre/aide",
    )
    F(f"fin_{DAWN}", f"scoreboard players set {n('ap')} {TALK}", call("suite"))
    F(
        "suite",  # after the deaths: the hunter shoots, somebody has won, or the game goes on
        f"execute if entity {one('tire')} run return run {call(f'etat_{HUNTER}')}",
        call("juge"),
        f"execute if score {n('fini')} matches 1 run return 0",
        f"execute if score {n('ap')} matches {TALK} run return run {call(f'etat_{TALK}')}",
        call("nuit"),
    )
    F(
        f"etat_{HUNTER}",
        *enter(HUNTER),
        *title(one("tire"), "à toi, chasseur", "qui emportes-tu avec toi ?", "#ffb35c"),
        tell(
            here,
            {"selector": one("tire"), "color": "white"},
            say(" était le chasseur : une dernière flèche...", "#ffb35c"),
        ),
        sound(here, "item.crossbow.loading_end", 1, 0.8),
        at(one("tire"), "menu_chasseur"),
    )
    F(
        f"fin_{HUNTER}",
        "scoreboard players set #cause mj_n 3",
        f"execute unless entity {one('vivant', 'meurt')} run "
        + tell(here, say("Le chasseur n'a emporté personne.")),
        f"execute if entity {one('vivant', 'meurt')} as {here} at @s"
        " run playsound entity.arrow.shoot master @s ~ ~ ~ 1 0.8",
        f"execute as {one('tire')} at @s run {call('fantome')}",
        "tag @a remove mj_lg_tire",
        call("tombent"),
        call("suite"),
    )
    F(
        f"etat_{TALK}",
        *enter(TALK),
        "tag @a remove mj_lg_pret",
        f"scoreboard players set {playing} mj_lg_vise 0",
        *title(alive, "débat", "qui sont les loups ? clic droit : prêt à voter", YELLOW, 60),
        tell(
            here,
            say("Parlez autour du feu. ", "white"),
            say("Un clic droit avec la cloche quand tu es prêt : à la majorité, on vote."),
        ),
    )
    F(f"fin_{TALK}", call(f"etat_{VOTE}"))
    F(
        f"etat_{VOTE}",
        *enter(VOTE),
        sky(36500),
        *title(alive, "votez !", "regarde un joueur et fais un clic droit", RED, 50),
        tell(
            here,
            say("Qui éliminer ? ", "white"),
            say("Regarde un joueur et clique, ou clique dans le vide pour ouvrir la liste."),
        ),
        sound(here, "block.note_block.bell", 1, 0.8),
    )
    F(
        f"fin_{VOTE}",
        call("depouille"),
        call("affiche"),
        *enter(VERDICT),
        sound(here, "block.bell.use", 1, 0.8),
        "execute if score #max mj_n matches 0 run return run "
        + tell(here, say("Personne n'a voté : personne n'est éliminé.", "white")),
        "execute if score #ex mj_n matches 2.. run return run "
        + tell(here, say("Égalité : personne n'est éliminé.", "white")),
        f"execute as {alive} if score @s mj_lg_voix = #max mj_n run tag @s add mj_lg_meurt",
        "scoreboard players set #cause mj_n 2",
        call("tombent"),
    )
    F(f"fin_{VERDICT}", f"scoreboard players set {n('ap')} {WOLVES}", call("suite"))

    # ------------------------------------------------------------------ the end
    F(
        "juge",
        f"execute store result score #a mj_n if entity {one('vivant', 'loup')}",
        f"execute store result score #b mj_n if entity {one('vivant', '!loup')}",
        f"execute store result score #c mj_n if entity {one('vivant', 'amour')}",
        "execute if score #a mj_n matches 0 if score #b mj_n matches 0 run return run "
        + call("gagne_personne"),
        # a wolf and somebody else, in love, and nobody left around them
        "execute if score #a mj_n matches 1 if score #b mj_n matches 1 if score #c mj_n matches 2 run return run "
        + call("gagne_amour"),
        "execute if score #a mj_n matches 0 run return run " + call("gagne_village"),
        "execute if score #a mj_n >= #b mj_n run return run " + call("gagne_loups"),
    )
    wins = lambda who, *head: [
        f"execute store result score #n mj_n if entity {playing}",
        f"scoreboard players operation {playing} mj_place = #n mj_n",
        *([f"scoreboard players set {who} mj_place 1"] if who else []),
        f"tag {playing} add mj_lg_classe",
        *head,
        call("fin"),
    ]
    F(
        "gagne_village",  # the dead of the winning side win as well
        *wins(
            f"@a[tag=mj_vivant_{i},tag=!mj_lg_loup]",
            *title(here, "le village gagne !", "plus aucun loup ne rôde", GREEN, 90),
        ),
    )
    F(
        "gagne_loups",
        *wins(
            f"@a[tag=mj_vivant_{i},tag=mj_lg_loup]",
            *title(here, "les loups gagnent !", "le hameau est à eux", RED, 90),
        ),
    )
    F(
        "gagne_amour",
        *wins(
            one("vivant", "amour"),
            *title(
                here,
                "l'amour gagne !",
                [{"selector": one("vivant", "amour"), "color": "white"}],
                "#ff85a8",
                90,
            ),
        ),
    )
    F("gagne_personne", *wins("", *title(here, "plus personne...", "le hameau est désert", GREY, 90)))
    F(
        "fin",
        f"scoreboard players set {n('fini')} 1",
        f"function {NS}:phase/{i}_3",
        "team modify mj_hameau nametagVisibility always",
        *[
            f"execute if entity @a[tag=mj_vivant_{i},scores={{mj_lg_role={k}}}] run "
            + tell(
                here,
                say(f"{name} : ", col),
                {"selector": f"@a[tag=mj_vivant_{i},scores={{mj_lg_role={k}}}]", "color": "white"},
            )
            for k, (_, name, col, _, _) in enumerate(ROLES, 1)
        ],
        f'execute as @a[tag=mj_lg_menu] run {call("ferme")} {{menu:"ferme"}}',
        at(playing, "vide"),
        f"execute in {NS}:arenes run time set 1000",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}", dusk)

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_lg_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute {visit} if score {n('t')} matches {20 * VISIT}.. run return run {call('fin')}",
        f"execute if score {n('e')} matches 0 run return 0",
        f"execute if score #{i}_ciel mj_n < #{i}_vers mj_n run {call('ciel')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_tir=1..}}] at @s run {call('clic')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_lg_choix=1..}}] at @s run {call('ordre')}",
        f"scoreboard players remove {n('c')} 1",
        f"execute {state(DAWN)} if score {n('c')} matches 100 run {call('aube')}",
        *[
            f"execute if score {n('c')} matches {20 * k} {state(HUNTER, VOTE)} run "
            + sound(alive, "block.note_block.hat", 0.7, 1.4)
            for k in (5, 4, 3, 2, 1)
        ],
        # one step at most in a tick: the state changes below
        f"execute if score {n('c')} matches ..0 run {call('passe')}",
    )
    F("passe", *[f"execute {state(k)} run return run {call(f'fin_{k}')}" for k in LAST])
    F(
        "ciel",  # the sun and the moon move for real, a few seconds from one to the other
        f"scoreboard players add #{i}_ciel mj_n 90",
        f"execute if score #{i}_ciel mj_n > #{i}_vers mj_n run scoreboard players operation #{i}_ciel mj_n = #{i}_vers mj_n",
        # a whole day has passed
        f"execute if score #{i}_ciel mj_n matches 36500.. run {call('lendemain')}",
        "scoreboard players set #24000 mj_n 24000",
        f"scoreboard players operation #s mj_n = #{i}_ciel mj_n",
        "scoreboard players operation #s mj_n %= #24000 mj_n",
        f"execute store result storage {ST} h.h int 1 run scoreboard players get #s mj_n",
        f"{call('heure')} with storage {ST} h",
    )
    F(
        "lendemain",
        f"scoreboard players remove #{i}_ciel mj_n 24000",
        f"scoreboard players remove #{i}_vers mj_n 24000",
    )
    F("heure", f"$execute in {NS}:arenes run time set $(h)")

    # ------------------------------------------------------------------ once a second
    mark = lambda name, col: [{"text": "◆ ", "color": col}, {"text": SC(name), "color": col, "bold": True}]
    helps = lambda text: {"text": "   " + text, "color": "white", "bold": False}
    acts = [
        (CUPID, CUPID, "cupidon", "clic droit : choisir les amoureux"),
        (WOLVES, WOLVES, "voyante,tag=!mj_lg_fait", "clic droit : choisir un joueur"),
        (WOLVES, WOLVES, "loup", "clic droit : choisir • /loup pour parler"),
        (WOLVES, WOLVES, "petite", "écoute les loups dans le chat"),
        (WITCH, WITCH, "sorciere,tag=!mj_lg_fait", "clic droit : tes potions"),
        (HUNTER, HUNTER, "tire", "clic droit : choisir qui tombe"),
        (CUPID, WITCH, "vivant", "tu dors..."),
        (TALK, TALK, "pret", "prêt à voter"),
        (TALK, TALK, "vivant", "clic droit : prêt à voter"),
        (VOTE, VOTE, "vivant", "regarde un joueur, clic droit : voter"),
    ]
    F(
        "role",  # only its player reads it
        "execute if score @s mj_retour matches 1.. run return 0",  # the way out is counting down
        f"execute {visit} run return run " + bar(*mark("visite", ROSE), helps("promène-toi dans le hameau")),
        call("role_de"),
        *[
            f"execute {state(a, b)} if entity @s[tag=mj_lg_{tag}] run return run "
            + bar({"text": "◆ ", "color": ROSE}, role, helps(text))
            for a, b, tag, text in acts
        ],
        bar({"text": "◆ ", "color": ROSE}, role),
    )
    seated = 'predicate {condition:"entity_properties",entity:"this",predicate:{vehicle:{}}}'
    F(
        "horloge",  # m and s: the time left, for the bar
        f"scoreboard players operation #m mj_n = {n('c')}",
        f"execute {visit} run scoreboard players set #m mj_n {20 * VISIT}",
        f"execute {visit} run scoreboard players operation #m mj_n -= {n('t')}",
        "scoreboard players add #m mj_n 19",
        "scoreboard players operation #m mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"effect give {playing} saturation 2 0 true",
        f"execute if score {n('t')} matches 6.. as @a[tag=mj_vivant_{i},gamemode=!spectator] run {call('role')}",
        f"execute if score {n('e')} matches 0 run return 0",
        *[
            f"execute {state(*k)} as @a[tag=mj_vivant_{i},gamemode=!spectator] unless {seated} run {call('monte')}"
            for k in ((CARDS,), (DAWN, VERDICT))
        ],
        # the sun goes down slowly while they talk
        f"execute {state(TALK)} run scoreboard players add #{i}_vers mj_n 95",
        # somebody left: is it over?
        *[f"execute {state(*k)} run {call('juge')}" for k in ((CARDS, WITCH), (TALK, VOTE))],
    )
    F(
        "oublie",  # out of the game, whatever the reason
        f"execute if score {n('p')} matches 2 {game} if score {n('t')} matches 6.. if entity @s[tag=mj_lg_vivant] run {call('abandon')}",
        *[f"tag @s remove mj_lg_{k}" for k in MARKS],
    )
    F(
        "abandon",
        "tag @a remove mj_lg_la",
        "tag @s add mj_lg_la",
        call("role_de"),
        tell(here, them, say(" quitte le hameau. C'était : "), role, say(".")),
        call("stele"),
        # who stays does not die for it
        "execute if entity @s[tag=mj_lg_amour] run tag @a remove mj_lg_amour",
    )
    F(
        "sort",  # back in the lobby
        call("oublie"),
        "ride @s dismount",
        "execute if entity @s[team=mj_hameau] run team leave @s",
        "effect clear @s resistance",
        call("vide"),
        "scoreboard players reset @s mj_lg_choix",
        "scoreboard players reset @s mj_lg_id",
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[
            *(f"scoreboard objectives add mj_lg_{k} dummy" for k in ("id", "role", "vise", "voix")),
            "scoreboard objectives add mj_lg_choix trigger",
            "scoreboard objectives add mj_tir minecraft.used:minecraft.goat_horn",
            "team add mj_hameau",
            "team modify mj_hameau collisionRule never",
        ],
        windows=lambda titled: menus.windows(g, titled, MENUS),
        commands=menus.commands(g, NS),
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [
        *kit.streak,
        f"{kit.won}if entity @s[tag=mj_lg_loup] run {kit.give('loup')}",
        f"{kit.won}unless entity @s[tag=mj_lg_loup] run {kit.give('village')}",
    ]
