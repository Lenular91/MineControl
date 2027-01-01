"""Murder: the rules, as functions of the data pack (the inn is in ryokan.py).

The arena stops every blow, so nobody is hurt by the game itself: a click with a weapon runs our own functions,
which look for a player along the way and put them out. Weapons are goat horns below: a right click with a horn is
counted at once and starts a pause the player sees, and an enchantment of ours tells the left clicks.
"""

from moteur.commun import GR
from outils.dessin.maisons import OPEN
from outils.pleins import WHOLE
from outils.regles.efface import gone
from rendu.hud import pill, raw, row, seg

PLAYERS = 4  # below, a visit of the inn
READY, PLAY, GLOW = 10, 300, 60  # seconds: before the weapons, of the game, when everybody shines at the end
RELOAD, THROW = 5, 6  # seconds between two arrows, between two throws
PRICE = 10  # ingots for a bow with one arrow
REACH, STEP = 13, 0.25  # a stab: steps from the eyes, and their length
ARROW, KNIFE = 12, 6  # steps in a tick
RANGE = 24  # ticks before a throw or an arrow ends
BOW = 'goat_horn[custom_data~{mj:"arc"}]'
BLADE = 'goat_horn[custom_data~{mj:"couteau"}]'
GOLD = 'gold_ingot[custom_data~{mj:"lingot"}]'
ROSE, GREY, YELLOW, RED, BLUE, GREEN = "#ff9ecf", "gray", "#ffd65c", "#ff7a7a", "#7fc8ff", "#9be37a"
ROLES = ("vivant", "tueur", "detective", "arc", "heros", "classe", "regarde", "moi")
# The picture of a weapon, laid along its way
ALONG = (
    "transformation:{left_rotation:[0.2706f,0.65328f,0.2706f,0.65328f],right_rotation:[0f,0f,0f,1f],"
    "translation:[0f,0f,0f],scale:[%sf,%sf,%sf]}"
)


def when(i):
    """What makes the bar change: a visit, then the weapons still to come."""
    visit = f"if score #{i}_seul mj_n matches 1"
    return visit, f"if score #{i}_seul mj_n matches 0 if score #{i}_t mj_n matches ..{20 * READY - 1}"


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    visit, before = (f"execute {c} run " for c in when(i))
    lives = pill("coeur", *kit.left("#ff8a8a", " en vie"))
    return [
        ("", row(lives, kit.live)),
        (before, row(lives, pill("sablier", seg("Armes dans ", GR), *kit.time))),
        (
            visit,
            row(
                pill("oeil", seg("Visite libre ", "#ff85a8"), raw(f"$({i})", "white"), seg("/4", GR)),
                kit.live,
            ),
        ),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST = f"{NS}:mystere"
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"  # the dead too, until they leave
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    alive = "@a[tag=mj_mu_vivant]"
    killer = "@a[tag=mj_mu_vivant,tag=mj_mu_tueur]"
    good = "@a[tag=mj_mu_vivant,tag=!mj_mu_tueur]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    END = 20 * (READY + PLAY)
    visit = f"if score {n('seul')} matches 1"
    game = f"if score {n('seul')} matches 0"
    who = {"selector": "@s", "color": "white"}

    def title(sel, big, small, col=ROSE, stay=50):
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT({"text": small, "color": "white"}),
            f"title {sel} title " + SNBT({"text": SC(big), "color": col, "bold": True}),
        ]

    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )
    near = lambda what, vol=1, pitch=1: f"playsound {what} master {here} ~ ~ ~ {vol} {pitch}"
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])

    names = sorted({b.split("[")[0] for b in kit.map.values()})
    solid = lambda b: b in kit.FULL or b in WHOLE or "leaves" in b or "glass" in b
    kit.data(  # what stops a stab, a throw and an arrow
        "tags/block/mur.json",
        {"values": [f"minecraft:{b}" for b in names if solid(b) and not (b + "[").startswith(OPEN)]},
    )
    kit.data(
        "enchantment/lame.json",
        {
            "description": {"text": "Lame"},
            "supported_items": "minecraft:goat_horn",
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

    # ------------------------------------------------------------------ start
    clean = [gone("@e[tag=mj_mu_ent]")]
    zero = [f"scoreboard players set {n(k)} 0" for k in ("t", "seul", "k")]
    F("pret", *zero, f"schedule clear {NS}:{i}/sortie", *clean)
    F("depart", *zero, *clean, *[f"tag {playing} remove mj_mu_{k}" for k in ROLES], at(playing, "vide"))
    F(
        "vide",  # nothing of the last game in the hands
        f"clear @s {BOW}",
        f"clear @s {BLADE}",
        f"clear @s {GOLD}",
        *[f"scoreboard players set @s {k} 0" for k in ("mj_or", "mj_fleches", "mj_tir")],
    )
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {playing}",
        "scoreboard players set #id mj_mu_id 0",
        f"execute as {playing} run {call('entre')}",
        f"execute if score #n mj_n matches ..{PLAYERS - 1} run return run {call('visites')}",
        call("designe_tueur"),
        call("designe_detective"),
        *title(
            "@a[tag=mj_mu_vivant,tag=!mj_mu_tueur,tag=!mj_mu_detective]",
            "innocent",
            f"{PRICE} lingots donnent un arc : méfie-toi de tous",
            GREEN,
            80,
        ),
        *title(killer, "tueur", "élimine tout le monde sans te faire voir", RED, 80),
        *title(
            "@a[tag=mj_mu_detective]", "détective", "trouve le tueur, ne touche pas un innocent", BLUE, 80
        ),
        sound(here, "block.bell.use", 0.8, 0.6),
        tell(
            here,
            {"text": "Un tueur se cache parmi vous. ", "color": "white"},
            {"text": f"Les armes arrivent dans {READY} secondes, dispersez-vous !", "color": GREY},
        ),
    )
    F(
        "entre",
        "scoreboard players add #id mj_mu_id 1",
        "scoreboard players operation @s mj_mu_id = #id mj_mu_id",
        "tag @s add mj_mu_vivant",
        "team join mj_mystere @s",
        "effect give @s resistance infinite 4 true",
        call("vide"),
    )
    for role, group, extra in (
        ("tueur", "tag=mj_mu_vivant", ()),
        ("detective", "tag=mj_mu_vivant,tag=!mj_mu_tueur", ("tag @s add mj_mu_arc",)),
    ):  # not twice the same player before the others had their turn
        F(
            f"designe_{role}",
            f"execute unless entity @a[{group},tag=!mj_mu_deja_{role}] run tag @a[{group}] remove mj_mu_deja_{role}",
            f"execute as @a[{group},tag=!mj_mu_deja_{role},sort=random,limit=1] run {call('est_' + role)}",
        )
        F(f"est_{role}", f"tag @s add mj_mu_{role}", f"tag @s add mj_mu_deja_{role}", *extra)
    F("visites", f"scoreboard players set {n('seul')} 1", at(alive, "visite"))
    F(
        "visite",
        call("couteau"),
        call("arc"),
        *title("@s", "visite libre", "découvre l'auberge et essaie les armes"),
        tell(
            "@s",
            {"text": f"La partie commence dès que vous êtes {PLAYERS}. ", "color": "white"},
            {"text": "En attendant, cherche les passages secrets : certaines bibliothèques", "color": GREY},
            {"text": " se traversent.", "color": GREY},
        ),
    )
    # Somebody enters while the game is on
    F(
        "arrive",
        f"execute if score {n('t')} matches ..4 run return run {call('rejoint')}",  # the draw is still to come
        f"execute {visit} run return run {call('rejoint')}",
        "tag @s add mj_mu_regarde",
        call("regarde"),
    )
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        call("place"),
        f"execute if score {n('t')} matches ..4 run return 0",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches {PLAYERS}.. run return run {call('reprise')}",
        "scoreboard players operation #id mj_mu_id > * mj_mu_id",
        call("entre"),
        call("visite"),
    )
    F(
        "reprise",
        tell(here, who, {"text": " arrive : la partie commence !", "color": GREY}),
        call("depart"),
        f"execute as {playing} run {call('place')}",
    )
    F(
        "place",
        f"scoreboard players add {n('k')} 1",
        *[
            f"execute if score {n('k')} matches {k} run tp @s {x + 0.5} {y} {z + 0.5} 180 0"
            for k, (x, y, z) in enumerate(g["starts"], 1)
        ],
    )
    F(
        "regarde",  # walls hide everything from the balcony: who watches flies through the inn
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        *title("@s", "tu regardes", "vole où tu veux, et ne dis rien aux joueurs"),
        f"function {NS}:spectre/aide",
    )

    # ------------------------------------------------------------------ weapons
    horn = lambda model, name, lore, what, pause, more="", hide="": (
        f'goat_horn[item_model="minecraft:{model}",custom_name={{text:"{name}",color:"{ROSE}",italic:false}},'
        "lore=["
        + ",".join(f'{{text:"{line}",color:"gray",italic:false}}' for line in lore)
        + f'],custom_data={{mj:"{what}"}},max_stack_size=1,{more}'
        f'instrument={{sound_event:"minecraft:intentionally_empty",use_duration:{pause}f,range:1f,description:""}},'
        f'use_cooldown={{seconds:{pause}f,cooldown_group:"{NS}:{what}"}},'
        f"tooltip_display={{hidden_components:[instrument{hide}]}},"
        "use_effects={can_sprint:true,speed_multiplier:1f,interact_vibrations:false}]"
    )
    F(
        "couteau",
        "item replace entity @s hotbar.1 with "
        + horn(
            "iron_sword",
            "Couteau",
            ("Clic gauche : frapper de près", "Clic droit : le lancer"),
            "couteau",
            THROW,
            f'piercing_weapon={{deals_knockback:false,dismounts:false}},enchantments={{"{NS}:lame":1}},'
            "enchantment_glint_override=false,",
            ",enchantments,piercing_weapon",
        ),
    )
    F(
        "arc",
        f"clear @s {BOW}",
        "give @s " + horn("bow", "Arc", ("Clic droit : tirer tout de suite",), "arc", RELOAD),
    )
    F(
        "armes",
        at(killer, "couteau"),
        at("@a[tag=mj_mu_vivant,tag=mj_mu_arc]", "arc"),
        *title(killer, "à toi de jouer", "clic gauche pour frapper, clic droit pour lancer", RED),
        *title(
            "@a[tag=mj_mu_vivant,tag=mj_mu_arc]", "ton arc est prêt", "un clic droit, et la flèche part", BLUE
        ),
        tell(good, {"text": "Le tueur a son couteau. Bonne chance !", "color": "white"}),
        sound(here, "block.bell.use", 1, 0.8),
    )
    F(
        "clic",  # a right click with a weapon, in one hand or the other
        "scoreboard players set @s mj_tir 0",
        *[
            f"execute if items entity @s weapon.{hand} {item} run return run {call(what)}"
            for hand in ("mainhand", "offhand")
            for item, what in ((BLADE, "lance"), (BOW, "tire"))
        ],
    )
    shoot = lambda what, picture, size: (
        "execute anchored eyes positioned ^ ^ ^ run summon item_display ~ ~ ~ "
        f"{{Tags:[mj_mu_ent,mj_mu_vol,mj_mu_{what},mj_mu_neuf],teleport_duration:1,"
        f'item:{{id:"minecraft:{picture}",count:1}},{ALONG % (size, size, size)}}}'
    )
    F(
        "part",  # the picture flies where the player looks, and carries their number
        "execute anchored eyes positioned ^ ^ ^ run tp @e[tag=mj_mu_neuf] ~ ~ ~ ~ ~",
        "scoreboard players operation @e[tag=mj_mu_neuf] mj_mu_id = @s mj_mu_id",
        f"scoreboard players set @e[tag=mj_mu_neuf] mj_fleches {RANGE}",
        "tag @e[tag=mj_mu_neuf] remove mj_mu_neuf",
    )
    F("lance", shoot("lame", "iron_sword", 1), call("part"), near("item.trident.throw", 0.8, 1.3))
    F(
        "tire",
        shoot("fleche", "arrow", 1),
        call("part"),
        near("entity.arrow.shoot", 1, 1.1),
        f"execute {visit} run return 0",
        "scoreboard players add @s mj_pr_faute 1",  # arrows shot (profil.py)
        "execute if entity @s[tag=mj_mu_arc] run return 0",
        "scoreboard players remove @s mj_fleches 1",
        f"execute if score @s mj_fleches matches ..0 run clear @s {BOW}",
    )
    # Two boxes of one block that share the 0.4 in their middle: the player's own outline, and 0.2 around it
    met = lambda run: (
        "execute positioned ~-.8 ~-.8 ~-.8 as @a[tag=mj_mu_vivant,tag=!mj_mu_moi,dx=0,dy=0,dz=0]"
        f" positioned ~.6 ~.6 ~.6 if entity @s[dx=0,dy=0,dz=0] run {run}"
    )
    F(
        "frappe",  # a left click with the knife
        f"execute unless score {n('p')} matches 2 run return 0",
        "execute unless entity @s[tag=mj_mu_vivant] run return 0",
        "tag @s add mj_mu_moi",
        "scoreboard players set #pas mj_n 0",
        "scoreboard players set #arme mj_n 1",
        near("entity.player.attack.sweep", 0.5, 1.4),
        f"execute anchored eyes positioned ^ ^ ^ run {call('lame')}",
        "tag @s remove mj_mu_moi",
    )
    F(
        "lame",
        "scoreboard players add #pas mj_n 1",
        met(f"return run {call('tue')}"),
        f"execute if block ~ ~ ~ #{NS}:mur run return 0",
        f"execute if score #pas mj_n matches ..{REACH} positioned ^ ^ ^{STEP} run return run {call('lame')}",
    )
    F(
        "vole",  # as what flies
        "scoreboard players remove @s mj_fleches 1",
        "execute if score @s mj_fleches matches ..0 run return run kill @s",
        "tag @s add mj_mu_ici",
        "scoreboard players operation #id mj_mu_id = @s mj_mu_id",
        f"execute as {alive} if score @s mj_mu_id = #id mj_mu_id run tag @s add mj_mu_moi",
        "scoreboard players set #pas mj_n 0",
        f"scoreboard players set #max mj_n {ARROW}",
        "scoreboard players set #arme mj_n 2",
        f"execute if entity @s[tag=mj_mu_lame] run scoreboard players set #max mj_n {KNIFE}",
        "execute if entity @s[tag=mj_mu_lame] run scoreboard players set #arme mj_n 1",
        call("avance"),
        "tag @a[tag=mj_mu_moi] remove mj_mu_moi",
        "tag @s remove mj_mu_ici",
    )
    F(
        "avance",
        met(f"return run {call('touche')}"),
        f"execute if block ~ ~ ~ #{NS}:mur run return run {call('plante')}",
        "scoreboard players add #pas mj_n 1",
        "execute if score #pas mj_n > #max mj_n run return run tp @s ~ ~ ~",
        f"execute positioned ^ ^ ^{STEP} run return run {call('avance')}",
    )
    F("touche", "kill @e[tag=mj_mu_ici]", call("tue"))
    F("plante", "particle crit ~ ~ ~ 0.1 0.1 0.1 0.1 6", near("entity.arrow.hit", 0.6, 1.2), "kill @s")

    # ------------------------------------------------------------------ death
    F(
        "tue",  # as who was hit; #arme: 1 the knife, 2 the bow; mj_mu_moi: who did it
        f"execute unless score {n('p')} matches 2 run return 0",
        "execute unless entity @s[tag=mj_mu_vivant] run return 0",
        f"execute {visit} run return run {call('touche_visite')}",
        "scoreboard players set #coupable mj_n 0",
        "execute if entity @s[tag=mj_mu_tueur] run scoreboard players set #coupable mj_n 1",
        "execute if score #coupable mj_n matches 1 run tag @a[tag=mj_mu_moi] add mj_mu_heros",
        "execute if score #arme mj_n matches 1 run " + call("mort_couteau"),
        "execute if score #arme mj_n matches 2 run " + call("mort_fleche"),
        "execute if score #arme mj_n matches 2 if score #coupable mj_n matches 0"
        f" as @a[tag=mj_mu_moi,limit=1] at @s run {call('faute')}",
    )
    F(
        "touche_visite",
        "execute at @s run particle crit ~ ~1 ~ 0.3 0.5 0.3 0.2 20",
        "execute as @a[tag=mj_mu_moi] run "
        + bar(
            {"text": "Touché ! ", "color": ROSE},
            {"text": "Pendant la visite, personne ne meurt.", "color": GREY},
        ),
        "execute as @a[tag=mj_mu_moi] at @s run playsound entity.arrow.hit_player master @s ~ ~ ~ 0.8 1",
    )
    F("mort_couteau", call("mort"), *title("@s", "poignardé !", "le tueur t'a eu", RED))
    F(
        "mort_fleche",
        call("mort"),
        *title("@s", "touché !", "une flèche perdue, tu étais innocent", RED),
        "execute if entity @s[tag=mj_mu_tueur] run title @s subtitle "
        + SNBT({"text": "tu as été démasqué", "color": "white"}),
    )
    F("faute", call("mort"), *title("@s", "innocent !", "tu as tué un innocent, et tu le paies", RED))
    F(
        "mort",  # as the player, whatever the reason
        "execute unless entity @s[tag=mj_mu_vivant] run return 0",
        f"execute store result score @s mj_place if entity {good}",
        "tag @s add mj_mu_classe",
        "tag @s remove mj_mu_vivant",
        f"execute if entity @s[tag=mj_mu_arc] at @s run {call('pose_arc')}",
        "tag @s remove mj_mu_arc",
        f"execute at @s run {call('corps')}",
        call("vide"),
        "effect clear @s glowing",
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        f"function {NS}:spectre/aide",
    )
    F(
        "corps",
        'summon mannequin ~ ~ ~ {Tags:[mj_mu_ent,mj_mu_neuf],pose:"sleeping",immovable:1b,Invulnerable:1b,'
        "Silent:1b,hide_description:1b}",
        "execute as @e[tag=mj_mu_neuf,limit=1] run tp @s ~ ~ ~ ~ 0",
        "data modify entity @e[tag=mj_mu_neuf,limit=1] profile.id set from entity @s UUID",
        "tag @e[tag=mj_mu_neuf] remove mj_mu_neuf",
        "particle cherry_leaves ~ ~1.2 ~ 0.6 0.6 0.6 0 40",
        "particle dust{color:[0.7,0.05,0.1],scale:1.2} ~ ~1 ~ 0.3 0.4 0.3 0 25",
        # heard from the next room, no further
        f"playsound entity.player.hurt master {here} ~ ~ ~ 0.8 0.8",
    )

    # ------------------------------------------------------------------ the detective's bow, the ingots
    F(
        "pose_arc",
        "summon item_display ~ ~.7 ~ {Tags:[mj_mu_ent,mj_mu_sol,mj_spin],teleport_duration:2,Glowing:1b,"
        'item:{id:"minecraft:bow",count:1}}',
        tell(
            here,
            {"text": "Le détective n'est plus là ! ", "color": BLUE},
            {"text": "Son arc est au sol : un innocent peut le reprendre.", "color": "white"},
        ),
        sound(here, "block.note_block.bell", 1, 0.7),
    )
    F(
        "prend_arc",  # as the bow
        f"execute as @p[tag=mj_mu_vivant,tag=!mj_mu_tueur,distance=..1.8] run {call('repris')}",
        "kill @s",
    )
    F(
        "repris",
        "tag @s add mj_mu_arc",
        "scoreboard players set @s mj_fleches 0",
        call("arc"),
        *title("@s", "l'arc est à toi", "trouve le tueur, ne touche pas un innocent", BLUE),
        tell(here, {"text": "Quelqu'un a repris l'arc du détective.", "color": BLUE}),
        sound(here, "block.note_block.bell", 1, 1.4),
    )
    F("prend_or", f"execute as @p[tag=mj_mu_vivant,distance=..1.5] at @s run {call('gagne_or')}", "kill @s")
    F(
        "gagne_or",
        "scoreboard players add @s mj_or 1",
        'give @s gold_ingot[custom_name={text:"Lingot",color:"#ffd65c",italic:false},custom_data={mj:"lingot"}] 1',
        "playsound entity.experience_orb.pickup master @s ~ ~ ~ 0.5 1.3",
        f"execute {visit} run return 0",
        f"execute if entity @s[tag=!mj_mu_tueur,tag=!mj_mu_arc] if score @s mj_or matches {PRICE}.. run {call('fabrique')}",
        call("role"),
    )
    F(
        "fabrique",
        f"scoreboard players remove @s mj_or {PRICE}",
        f"clear @s {GOLD} {PRICE}",
        "scoreboard players add @s mj_fleches 1",
        f"execute if score @s mj_fleches matches 1 run {call('arc')}",
        *title("@s", "tu as un arc !", "une seule flèche : vise le tueur", YELLOW),
        "playsound block.anvil.use master @s ~ ~ ~ 0.5 1.6",
    )
    spots = [f'{{x:"{x + 0.5}",y:"{y}",z:"{z + 0.5}"}}' for x, y, z in g["gold"]]
    F(
        "seme",  # one more ingot, unless there are enough of them
        "execute store result score #or mj_n if entity @e[tag=mj_mu_or]",
        f"execute store result score #n mj_n if entity {alive}",
        "scoreboard players operation #n mj_n += #n mj_n",
        "scoreboard players add #n mj_n 6",
        "execute if score #or mj_n >= #n mj_n run return 0",
        "execute if score #or mj_n matches 30.. run return 0",
        f"execute store result storage {ST} a.i int 1 run random value 0..{len(spots) - 1}",
        f"{call('choisit')} with storage {ST} a",
        f"{call('lingot')} with storage {ST} o",
    )
    F("choisit", f"$data modify storage {ST} o set from storage {ST} lieux[$(i)]")
    F(
        "lingot",
        f"$execute in {NS}:arenes positioned $(x) $(y) $(z) unless entity @e[tag=mj_mu_or,distance=..2]"
        " run summon item_display ~ ~.5 ~ {Tags:[mj_mu_ent,mj_mu_or,mj_spin],teleport_duration:2,"
        'item:{id:"minecraft:gold_ingot",count:1},'
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[.6f,.6f,.6f]}}",
    )

    # ------------------------------------------------------------------ the game
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_mu_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute {game} if score {n('t')} matches {20 * READY} run {call('armes')}",
        f"execute {game} if score {n('t')} matches {END - 20 * GLOW} run {call('derniere')}",
        at("@a[tag=mj_mu_vivant,scores={mj_tir=1..}]", "clic"),
        at("@e[type=item_display,tag=mj_mu_vol]", "vole"),
        "execute as @e[type=item_display,tag=mj_mu_or] at @s if entity @a[tag=mj_mu_vivant,distance=..1.5]"
        f" run {call('prend_or')}",
        "execute as @e[type=item_display,tag=mj_mu_sol] at @s if entity"
        f" @a[tag=mj_mu_vivant,tag=!mj_mu_tueur,distance=..1.8] run {call('prend_arc')}",
        f"execute if score {n('t')} matches 6.. run {call('juge')}",
    )
    x, y, z = g["middle"]
    F(
        "juge",
        f"execute store result score #tueurs mj_n if entity {killer}",
        f"execute store result score #bons mj_n if entity {good}",
        f"execute {visit} if score {n('t')} matches {END}.. run return run {call('fin')}",
        f"execute {visit} run return 0",
        f"execute unless entity {playing} run return 0",  # they all left
        # the last two died at the same time
        f"execute if score #tueurs mj_n matches 0 if score #bons mj_n matches 0 run return run {call('personne')}",
        f"execute if score #bons mj_n matches 0 run return run {call('gagne_tueur')}",
        f"execute if score #tueurs mj_n matches 0 run return run {call('gagne_demasque')}",
        f"execute if score {n('t')} matches {END}.. run return run {call('gagne_temps')}",
        f"execute if score {n('t')} matches ..{20 * READY} run return 0",
        # its bearer left the game: the bow waits in the gallery
        "execute unless entity @a[tag=mj_mu_vivant,tag=mj_mu_arc] unless entity @e[tag=mj_mu_sol]"
        f" in {NS}:arenes positioned {x + 0.5} {y} {z + 0.5} run {call('pose_arc')}",
    )
    F(
        "derniere",
        f"effect give {alive} glowing {GLOW} 0 true",
        *title(alive, "dernière minute !", "tout le monde brille à travers les murs", YELLOW),
        sound(here, "block.bell.use", 1, 1.2),
    )
    F(
        "gagne_bons",  # those who are alive come first, the killer last
        f"scoreboard players set {good} mj_place 1",
        f"tag {good} add mj_mu_classe",
        f"execute store result score @a[tag=mj_mu_tueur] mj_place if entity {playing}",
        "tag @a[tag=mj_mu_tueur] add mj_mu_classe",
        call("fin"),
    )
    F(
        "gagne_demasque",
        *title(here, "tueur éliminé !", "les innocents gagnent", GREEN),
        f"execute unless entity @a[tag=mj_mu_tueur] run title {here} title "
        + SNBT({"text": SC("le tueur est parti"), "color": GREEN, "bold": True}),
        call("gagne_bons"),
    )
    F("gagne_temps", *title(here, "temps écoulé !", "les innocents ont survécu", GREEN), call("gagne_bons"))
    F(
        "personne",
        "scoreboard players add @a[tag=mj_mu_classe] mj_place 1",
        "execute as @a[tag=mj_mu_tueur] if score @s mj_place matches ..1 run scoreboard players set @s mj_place 2",
        *title(here, "plus personne !", "le tueur et le dernier innocent sont morts ensemble", YELLOW),
        call("fin"),
    )
    F(
        "gagne_tueur",
        "scoreboard players add @a[tag=mj_mu_classe] mj_place 1",
        f"scoreboard players set {killer} mj_place 1",
        f"tag {killer} add mj_mu_classe",
        *title(here, "plus personne...", "le tueur gagne", RED),
        call("fin"),
    )
    named = lambda text, tag, col: (
        f"execute {game} if entity @a[tag=mj_mu_{tag}] run "
        + tell(here, {"text": text, "color": GREY}, {"selector": f"@a[tag=mj_mu_{tag}]", "color": col})
    )
    F(
        "revele",
        named("Le tueur : ", "tueur", RED),
        named("Le détective : ", "detective", BLUE),
        named("Le tueur a été arrêté par ", "heros", YELLOW),
    )
    F(
        "fin",
        f"function {NS}:phase/{i}_3",
        call("revele"),
        "kill @e[tag=mj_mu_vol]",
        "kill @e[tag=mj_mu_or]",
        at(playing, "vide"),
        f"effect clear {playing} glowing",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")  # those who watched too

    # ------------------------------------------------------------------ once a second
    count = lambda: [
        {"text": "   " + SC("lingots") + " ", "color": GREY},
        {"score": {"name": "@s", "objective": "mj_or"}, "color": YELLOW, "bold": True},
        {"text": f"/{PRICE}", "color": GREY},
    ]
    mark = lambda name, col: [{"text": "◆ ", "color": col}, {"text": SC(name), "color": col, "bold": True}]
    helps = lambda text: {"text": "   " + text, "color": "white", "bold": False}
    F(
        "role",  # only its player reads it
        "execute if score @s mj_retour matches 1.. run return 0",  # the way out is counting down
        f"execute {visit} run return run "
        + bar(*mark("visite", ROSE), helps("clic gauche : frapper • clic droit : tirer ou lancer")),
        f"execute if entity @s[tag=mj_mu_tueur] if score {n('t')} matches ..{20 * READY} run return run "
        + bar(*mark("tueur", RED), helps("ton couteau arrive")),
        "execute if entity @s[tag=mj_mu_tueur] run return run "
        + bar(*mark("tueur", RED), helps("clic gauche : frapper • clic droit : lancer")),
        f"execute if entity @s[tag=mj_mu_arc] if score {n('t')} matches ..{20 * READY} run return run "
        + bar(*mark("détective", BLUE), helps("ton arc arrive")),
        "execute if entity @s[tag=mj_mu_arc] run return run "
        + bar(*mark("détective", BLUE), helps("clic droit : tirer")),
        "execute if score @s mj_fleches matches 1.. run return run "
        + bar(*mark("innocent", GREEN), helps("tu as un arc, une flèche"), *count()),
        bar(*mark("innocent", GREEN), *count()),
    )
    F(
        "horloge",  # m and s: the time left, for the bar
        f"scoreboard players set #m mj_n {END}",
        f"execute if score {n('t')} matches ..{20 * READY - 1} {game} run scoreboard players set #m mj_n {20 * READY}",
        f"scoreboard players operation #m mj_n -= {n('t')}",
        "scoreboard players add #m mj_n 19",
        "scoreboard players operation #m mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"effect give {alive} saturation 2 0 true",
        f"execute if score {n('t')} matches 6.. as {alive} run {call('role')}",
        f"execute {game} if score {n('t')} matches ..{20 * READY} run return 0",
        # an ingot every two seconds, every second from eight players
        f"scoreboard players add {n('b')} 1",
        f"execute if score {n('b')} matches 2.. run scoreboard players set {n('b')} 0",
        f"execute store result score #n mj_n if entity {alive}",
        f"execute if score #n mj_n matches ..7 if score {n('b')} matches 1 run return 0",
        call("seme"),
    )
    F("oublie", *[f"tag @s remove mj_mu_{k}" for k in ROLES])  # out of the game, whatever the reason
    F(
        "sort",  # back in the lobby
        call("oublie"),
        "execute if entity @s[team=mj_mystere] run team leave @s",
        "effect clear @s resistance",
        "effect clear @s glowing",
        call("vide"),
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[
            f"data modify storage {ST} lieux set value [{','.join(spots)}]",
            *(f"scoreboard objectives add {k} dummy" for k in ("mj_mu_id", "mj_or", "mj_fleches")),
            "scoreboard objectives add mj_tir minecraft.used:minecraft.goat_horn",
            "team add mj_mystere",
            "team modify mj_mystere nametagVisibility never",  # a name would be read through the walls
            "team modify mj_mystere collisionRule never",
        ],
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    hero = f"{kit.won}if entity @s[tag=mj_mu_heros] "
    return [
        f"{hero}run scoreboard players add @s mj_me_murder 1",
        f"{hero}if score @s mj_pr_faute matches 1 run {kit.give('fleche')}",
        f"{kit.won}if entity @s[tag=mj_mu_tueur] run {kit.give('lame')}",
    ]


def decor(g, _):
    """The bookcases one walks through: a picture where the wall has a hole."""
    return [
        f"summon block_display {x} {y} {z} " + '{Tags:[mj_deco],block_state:{Name:"minecraft:bookshelf"}}'
        for x, y, z in g["false"]
    ]
