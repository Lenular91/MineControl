"""The menus of the compass: the home, a page for each family, favourites, recent games, chance, joining somebody (ADR 0107).

Nothing here runs while nobody looks: a click sets the trigger ``mj_menu``, and only what the window shows is computed.
The games that go on are read from the list of the arenas that are awake (veille.py), never from the list of all the games:
a hundred games cost no more than ten. A page of a family is a file written by the build, with the texts of its games;
the home is one file too, whose six cards receive everything as arguments: it also shows the favourite and the recent games.

What is asked for, in ``mj_menu``: an order below; PAGE, a page of a family; CARDS, a
page of the maps of a game (both numbered by numeros.py); else what was clicked, as GESTURE * 10,000,000 + KIND * 1,000,000 + a number. Anybody may send any value:
each function checks again what the window showed, and that may have changed since.

Storage ``minijeux:menu``: ``jeux`` by number and ``ar`` by arena, written once at the start, what the squares say of them;
the rest is the work of one click. Storage ``minijeux:joueurs``: ``p<mj_num>``, kept by the world like the profiles: ``fav`` and ``rec``
(the numbers of the games, which never change) and ``nom``.
Scores: ``mj_pg`` the page a player sees, ``mj_pgv`` the one before. Those of a click start with #mn.
"""

import json
import textwrap

from jeux.liste import ALL, FAMILIES, GAMES
from lobby import quartiers
from moteur import numeros, veille
from moteur.arenes import (
    ALONE,
    BASE_OF,
    DUELS,
    FEW,
    HALLS,
    LATE_JOIN,
    MAPPED,
    MOST,
    NUMBER,
    SHOWN,
    SIDES,
)
from outils.regles.duels import GREY, PINK_LINK, ROSE
from rendu import fenetres, feuilles, pieces, tableaux
from rendu.fenetres import soft

HOME, BACK, CHANCE, PLAYERS, BEFORE = range(1, 6)
PAGE, CARDS = numeros.FAMILY_PAGES, numeros.MAP_PAGES
GESTURE, KIND = 10_000_000, numeros.CLICKED
PLAY, WATCH, LOVE, LOVE_GATE = 1, 2, 3, 4  # gestures; the last one comes from the window of a game, and goes back to it
GAME, ARENA, PLAYER, SHOW, IDLE = 1, 2, 3, 4, 5  # kinds; an arena that one only watches, a player who is in no game
# What the window of the home may show, page after page: the orders of « mj_menu » that ask for it
CELLS = len(tableaux.CARDS)
LISTS = {"moment": (HOME, 6, 7), "favoris": (8, 9, 10), "recents": (11, 12)}
LISTED = [order for orders in LISTS.values() for order in orders]
assert sorted(LISTED[1:]) == list(range(min(LISTED[1:]), max(LISTED) + 1)), "« demande » reads them as one range"
FAVOURITES, RECENT = (CELLS * len(LISTS[name]) for name in ("favoris", "recents"))
SEATS = 20  # players the server takes
SEATS_AT = [(row, column) for row in (1, 2, 3) for column in range(1, 8)]  # in the window of the players
BUSY = 21  # the list of the games under way, after those where 0 to 20 players are missing
EMPTY = "\u00a0"  # a line of a square that says nothing
FAMILY = {family: k for k, family in enumerate(FAMILIES, 1)}
# The looks of a square of the home: « e », what a window asks of its arguments
CALM, WAITS, PLAYS, LIVE, IN_GAME, IN_LOBBY = range(1, 7)

click = lambda gesture, kind, number: gesture * GESTURE + kind * KIND + number
ask = lambda value: {"type": "player_command", "commands": [f"trigger mj_menu set {value}"]}
CLOSE = {"type": "close"}


def sheets(games=GAMES, families=FAMILIES):
    """The pages: (order, family, page, how many of them, its games). An empty family has none, and no tab."""
    out = []
    for family in families:
        mine = [g for g in games if g["family"] == family]
        cut = [mine[k : k + feuilles.PER_PAGE] for k in range(0, len(mine), feuilles.PER_PAGE)]
        out += [(numeros.family_page(FAMILY[family], n), family, n, len(cut), some) for n, some in enumerate(cut, 1)]
    return out


def first_page(family):
    return numeros.family_page(FAMILY[family], 1)


def tabbed(games=GAMES):
    """The families that have a tab, in the order of the column."""
    return [family for family in FAMILIES if any(g["family"] == family for g in games)]


def card_pages(halls):
    return [halls[k : k + fenetres.CARDS] for k in range(0, len(halls), fenetres.CARDS)]


def capacity(g):
    """How many can be in one of its games."""
    return max(g["modes"]) * len(g["bases"]) if g in DUELS else MOST(g)


people = lambda g: soft(f"{SHOWN(g)} à {capacity(g)} joueurs")


def told(g):
    """The first rule of a game, on two lines at most: who never played wants to know what it is."""
    found = textwrap.wrap(g["rules"][0], 44, max_lines=2, placeholder=" …")
    return [soft(line.replace(" :", ",").replace(":", ",")) for line in (*found, *[EMPTY] * (2 - len(found)))]


def square(g, **more):
    """What a square of the home shows, whatever it is about."""
    first, second = told(g)
    return {
        "e": CALM,
        "m": g["icon"].upper(),
        "n": 1,
        "d": g["id"],  # its name on the card is a picture, which has this one
        "t": soft(g["name"]),
        "c": g["hexa"],
        "x": people(g),
        "y": soft("Personne pour l'instant"),
        "z": first,
        "w": second,
        "o": str(KIND * GAME + NUMBER[g["id"]]),
        **more,
    }


PARTS = "mntcxyzwod"  # of a square, as arguments of the window
# The menu plugin remembers the arguments of the window before: those that say whether a square is there are always given
HOLLOW = {f"e{k}": 0 for k in range(1, CELLS + 1)}
SHOWS = "tete", "compte", "v", "j", "avant", "apres"  # what the window of the home asks for besides (tableaux.home)


def write(kit, follow):
    """follow: of an arena, the function that lets in who joins it, where one needs nothing else."""
    NS, SNBT = kit.NS, kit.SNBT
    ST, KEPT = f"{NS}:menu", f"{NS}:joueurs"
    F = lambda name, *lines: kit.W(kit.fn / f"menu/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:menu/{name}"
    compact = lambda what: json.dumps(what, ensure_ascii=False, separators=(",", ":"))
    grey = lambda text: {"text": text, "color": GREY}
    white = lambda text: {"text": text, "color": "white"}
    say = lambda *parts: "tellraw @s " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    no = "playsound entity.villager.no master @s ~ ~ ~ 0.7 1"
    outside = f"execute unless entity @s[{kit.nowhere}] run return run " + say(
        grey("Quitte d'abord ta partie : "), white("/hub")
    )
    get = lambda key, score: (
        f"execute store result storage {ST} {key} int 1 run scoreboard players get {score}"
    )
    put = lambda key, value: f"data modify storage {ST} {key} set value {compact(value)}"
    copy = lambda key, source: f"data modify storage {ST} {key} set from storage {source}"
    with_ = lambda name, key: f"{call(name)} with storage {ST} {key}"
    groups = f"function {NS}:groupe/"
    target = "@a[tag=mj_mn_but,limit=1]"

    # ------------------------------------------------------------------ what the squares say, written once
    def place(g):
        base = next(o for o in GAMES if o["id"] == BASE_OF(g))
        duel, maps = g in DUELS, base in MAPPED
        room = f"Salle {HALLS(base).index(g) + 1}"
        return {
            "i": g["id"],
            "n": NUMBER[g["id"]],
            "g": NUMBER[base["id"]],
            "a": base["id"],
            "f": base["family"],
            "b": SHOWN(base),
            "x": capacity(base),
            **({"c": 1} if g in FEW else {}),  # its places are counted, those on their way too
            "late": int(g in LATE_JOIN),
            "j": "menu/salle"
            if duel
            else f"carte/{base['id']}/va_{g['id']}"
            if maps
            else follow(g).removeprefix(f"function {NS}:"),
            # a duel says its size too, and only its room knows it
            **({"s": ["", *(soft(f"{room}, {side}") for side in _sides(base))]} if duel else {}),
            "k": square(
                base,
                x=soft(room if duel else g["map"]),
                z=EMPTY,
                w=EMPTY,
                o=str(KIND * ARENA + NUMBER[g["id"]]),
            ),
        }

    def game(g):
        i = g["id"]
        return {
            "i": i,
            "n": NUMBER[i],
            "j": f"salon/{i}/fenetre"
            if g in DUELS
            else f"carte/{i}/fenetre"
            if g in MAPPED
            else f"places/{i}/va"
            if g in FEW
            else "veille/entre",
            "v": f"salon/{i}/regarde"
            if g in DUELS
            else f"carte/{i}/regarde"
            if g in MAPPED
            else "menu/voir",
            "p": "menu/porte" if g in FEW + ALONE else f"{'salon' if g in DUELS else 'carte'}/{i}/fenetre",
            "k": square(g),
        }

    F(
        "donnees",
        put("jeux", [{}, *map(game, GAMES)]),
        f"data remove storage {ST} ar",
        *[put(f"ar.{g['id']}", place(g)) for g in ALL],
    )

    # ------------------------------------------------------------------ what is asked
    pages, mapped = sheets(), [(g, card_pages(HALLS(g))) for g in GAMES if g in MAPPED]
    turns = [(g, n, numeros.map_page(NUMBER[g["id"]], n)) for g, cut in mapped if len(cut) > 1 for n in range(1, len(cut) + 1)]
    taken = [BACK, BEFORE, CHANCE, PLAYERS, *LISTED, *(order for order, *_ in pages), *(order for *_, order in turns)]
    assert len(set(taken)) == len(taken), "two orders of mj_menu have the same number"
    F(
        "demande",
        "scoreboard players operation #mn_q mj_n = @s mj_menu",
        "scoreboard players set @s mj_menu 0",
        "scoreboard players enable @s mj_menu",
        f"execute unless score @s mj_num matches 1.. run {groups}numero",
        *[
            f"execute if score #mn_q mj_n matches {order} run return run {call(name)}"
            for order, name in (
                (HOME, "accueil"),
                (BACK, "revient"),
                (BEFORE, "precedente"),
                (CHANCE, "hasard"),
                (PLAYERS, "joueurs"),
            )
        ],
        *[
            f"execute if score #mn_q mj_n matches {order} run return run"
            f" function {NS}:carte/{g['id']}/fenetre{'' if n == 1 else f'_{n}'}"
            for g, n, order in turns
        ],
        "scoreboard players operation #mn_v mj_n = #mn_q mj_n",
        f"execute if score #mn_q mj_n matches {min(LISTED[1:])}..{max(LISTED)} run return run {call('liste')}",
        f"execute if score #mn_q mj_n matches {PAGE}..{CARDS - 1} run return run {call('page')}",
        "scoreboard players operation #mn_geste mj_n = #mn_q mj_n",
        f"scoreboard players operation #mn_geste mj_n /= #{GESTURE} mj_n",
        f"scoreboard players operation #mn_q mj_n %= #{GESTURE} mj_n",
        "scoreboard players operation #mn_genre mj_n = #mn_q mj_n",
        f"scoreboard players operation #mn_genre mj_n /= #{KIND} mj_n",
        f"scoreboard players operation #mn_q mj_n %= #{KIND} mj_n",
        get("q.n", "#mn_q mj_n"),
        get("q.id", "@s mj_num"),
        f"data remove storage {ST} e",
        *[
            f"execute if score #mn_genre mj_n matches {kind} if score #mn_geste mj_n matches {gesture} run return run {with_(name, 'q')}"
            for kind, gesture, name in (
                (PLAYER, PLAY, "rejoint"),
                (PLAYER, WATCH, "suit"),
                (IDLE, PLAY, "invite"),
            )
        ],
        f"execute if score #mn_genre mj_n matches {GAME} run {with_('prend_jeu', 'q')}",
        f"execute if score #mn_genre mj_n matches {ARENA} run {with_('prend_arene', 'q')}",
        f"execute if score #mn_genre mj_n matches {SHOW} run {with_('prend_arene', 'q')}",
        f"execute unless data storage {ST} e.i run return 0",  # nothing has that number
        f"execute if score #mn_geste mj_n matches {LOVE} run return run {call('aime_ici')}",
        f"execute if score #mn_geste mj_n matches {LOVE_GATE} run return run {call('aime_porte')}",
        f"execute if score #mn_genre mj_n matches {GAME} if score #mn_geste mj_n matches {PLAY} run return run {with_('joue', 'e')}",
        f"execute if score #mn_genre mj_n matches {GAME} if score #mn_geste mj_n matches {WATCH} run return run {with_('regarde', 'e')}",
        f"execute if score #mn_genre mj_n matches {ARENA} if score #mn_geste mj_n matches {PLAY} run return run {with_('entre', 'e')}",
        f"execute if score #mn_geste mj_n matches {PLAY}..{WATCH} run {with_('voir', 'e')}",
    )
    F("prend_jeu", f"$data modify storage {ST} e set from storage {ST} jeux[$(n)]")
    F("prend_arene", f"$function {NS}:menu/prend_nom with storage {veille.STORE} noms[$(n)]")
    F("prend_nom", f"$data modify storage {ST} e set from storage {ST} ar.$(i)")
    F("joue", f'$function {NS}:$(j) {{i:"$(i)"}}')
    F("regarde", f'$function {NS}:$(v) {{i:"$(i)"}}')

    # ------------------------------------------------------------------ the pages, and the one before
    F(
        "vue",  # the page #mn_v is the one they see now
        "execute unless score @s mj_pg = #mn_v mj_n run scoreboard players operation @s mj_pgv = @s mj_pg",
        "scoreboard players operation @s mj_pg = #mn_v mj_n",
    )
    F(
        "page",  # #mn_v; one that is no more, since an update, is the home
        *[
            f"execute if score #mn_v mj_n matches {order} run return run {call(f'page_{order}')}"
            for order, *_ in pages
        ],
        f"execute if score #mn_v mj_n matches {min(LISTED[1:])}..{max(LISTED)} run return run {call('liste')}",
        call("accueil"),
    )
    F("precedente", "scoreboard players operation #mn_v mj_n = @s mj_pgv", call("page"))
    F("revient", "scoreboard players operation #mn_v mj_n = @s mj_pg", call("page"))
    for order, family, _, _, games in pages:
        numbers = [NUMBER[g["id"]] for g in games]
        F(
            f"page_{order}",
            f"scoreboard players set #mn_v mj_n {order}",
            call("vue"),
            put("a", {f"{key}{k}": 0 for k in numbers for key in "nef"}),
            "scoreboard players set #mn_but mj_n 0",
            call("etats"),
            *[
                line
                for g, k in zip(games, numbers)
                for line in (
                    get(f"a.n{k}", f"#{g['id']}_tout mj_n"),
                    f"execute if score #{g['id']}_tout mj_n matches 1.. run {copy(f'a.e{k}', f'{ST} et.g{k}')}",
                )
            ],
            get("q.id", "@s mj_num"),
            with_("favoris_d", "q"),
            call("etoiles"),
            f"{with_(f'page_{order}_ouvre', 'a')}",
        )
        F(
            f"page_{order}_ouvre",
            f"$zmenu open mj_page_{family}_{order % 100} @s false "
            + " ".join(f"{key}{k}:$({key}{k})" for k in numbers for key in "nef"),
        )
    F("favoris_d", f"data modify storage {ST} d set value []", f"$data modify storage {ST} d set from storage {KEPT} p$(id).fav")
    F(
        "etoiles",  # of the favourite games, those that the page shows
        f"execute unless data storage {ST} d[0] run return 0",
        with_("etoile", "d[0]"),
        f"data remove storage {ST} d[0]",
        call("etoiles"),
    )
    F("etoile", f"$execute if data storage {ST} a.f$(n) run data modify storage {ST} a.f$(n) set value 1")

    # ------------------------------------------------------------------ what goes on, from the arenas that are awake
    F(
        "etats",  # #mn_but: 0 only « et », 1 the squares of the home too, 2 where chance may lead
        put("et", {}),
        f"execute if score #mn_but mj_n matches 1 run {put('l', {f'b{k}': [] for k in range(BUSY + 1)})}",
        "scoreboard players set #besoin mj_n 1",
        f"execute if score #mn_but mj_n matches 1.. if entity @s[tag=mj_gr_chef,{kit.nowhere}] run {groups}combien",
        copy("d", f"{veille.STORE} debout"),
        call("debout"),
    )
    F(
        "debout",
        f"execute unless data storage {ST} d[0] run return 0",
        with_("arene", "d[0]"),
        f"data remove storage {ST} d[0]",
        call("debout"),
    )
    F(
        "arene",
        "$execute unless score #$(i) mj_n matches 1.. run return 0",
        "$execute if score #$(i)_p mj_n matches 3.. run return 0",
        f"$data modify storage {ST} e set from storage {ST} ar.$(i)",
        "$scoreboard players operation #mn_ici mj_n = #$(i) mj_n",
        f"execute if data storage {ST} e{{c:1}} run {with_('reserve', 'e')}",
        "scoreboard players set #mn_joue mj_n 0",
        "$execute if score #$(i)_p mj_n matches 2 run scoreboard players set #mn_joue mj_n 1",
        f"execute store result score #mn_b mj_n run data get storage {ST} e.b",
        f"execute store result score #mn_x mj_n run data get storage {ST} e.x",
        # alone, one only visits: a second player makes it a game
        f"execute if score #mn_joue mj_n matches 1 if data storage {ST} e{{late:1}} unless data storage {ST} e.s"
        " if score #mn_ici mj_n < #mn_b mj_n run scoreboard players set #mn_joue mj_n 0",
        f"execute if data storage {ST} e.s run {with_('duel', 'e')}",
        with_("arene_etat", "e"),
    )
    F(
        "reserve",
        f"$function {NS}:places/$(i)/compte",
        "$scoreboard players operation #mn_ici mj_n = #$(i)_ici mj_n",
    )
    F(
        "duel",  # its room knows its size, and whether somebody may still come
        "$scoreboard players operation #mn_b mj_n = #$(i)_cap mj_n",
        "scoreboard players operation #mn_x mj_n = #mn_b mj_n",
        f"$function {NS}:salon/$(a)/compte",
        "$scoreboard players operation #mn_ici mj_n = #$(i)_ici mj_n",
        "scoreboard players set #mn_joue mj_n 1",
        f"$execute if function {NS}:$(i)/ouvert run scoreboard players set #mn_joue mj_n 0",
        "$" + get("e.taille", "#$(i)_mode mj_n"),
        with_("duel_taille", "e"),
    )
    F("duel_taille", f"$data modify storage {ST} e.k.x set from storage {ST} e.s[$(taille)]")
    F(
        "arene_etat",
        f"$execute if score #mn_joue mj_n matches 0 run data modify storage {ST} et.g$(g) set value 1",
        f"$execute unless data storage {ST} et.g$(g) run data modify storage {ST} et.g$(g) set value 2",
        "execute if score #mn_but mj_n matches 0 run return 0",
        "scoreboard players operation #mn_total mj_n = #mn_ici mj_n",
        "scoreboard players operation #mn_total mj_n += #besoin mj_n",
        # chance: where the group has its place, and makes a game
        "execute if score #mn_but mj_n matches 2 if score #mn_joue mj_n matches 1 run return 0",
        "$execute if score #mn_but mj_n matches 2 if score #mn_total mj_n >= #mn_b mj_n if score #mn_total mj_n <= #mn_x mj_n"
        f" run data modify storage {ST} h append value {{n:$(g)}}",
        "execute if score #mn_but mj_n matches 2 run return 0",
        # the home: who lacks few players comes first, what one can only watch comes last
        get("e.k.n", "#mn_ici mj_n"),
        get("m.n", "#mn_ici mj_n"),
        "scoreboard players operation #mn_manque mj_n = #mn_b mj_n",
        "scoreboard players operation #mn_manque mj_n -= #mn_ici mj_n",
        "execute if score #mn_manque mj_n matches ..-1 run scoreboard players set #mn_manque mj_n 0",
        f"execute if score #mn_manque mj_n matches {BUSY}.. run scoreboard players set #mn_manque mj_n {BUSY - 1}",
        get("m.k", "#mn_manque mj_n"),
        f"execute if score #mn_joue mj_n matches 1 run return run {with_('arene_joue', 'm')}",
        f"execute if score #mn_total mj_n > #mn_x mj_n run return run {with_('arene_pleine', 'm')}",
        with_("arene_attend", "m"),
    )
    watched = [
        f"data modify storage {ST} e.k.e set value {PLAYS}",
        f"execute store result score #mn_o mj_n run data get storage {ST} e.n",
        f"scoreboard players add #mn_o mj_n {KIND * SHOW}",
        get("e.k.o", "#mn_o mj_n"),
        f"data modify storage {ST} l.b{BUSY} append from storage {ST} e.k",
    ]
    count = lambda key, text: [  # « 1 joueur », « 2 joueurs »
        f"$data modify storage {ST} {key} set value \"{soft(text)}{EMPTY}$(n){EMPTY}joueurs\"",
        f"$execute if data storage {ST} m{{n:1}} run data modify storage {ST} {key} set value \"{soft(text)}{EMPTY}$(n){EMPTY}joueur\"",
    ]
    F("arene_joue", *count("e.k.y", "En jeu,"), *watched)
    F(
        "arene_pleine",
        *count("e.k.y", "En attente,"),
        f'data modify storage {ST} e.k.z set value "{soft("Il ne reste pas assez de places")}"',
        *watched,
    )
    F(
        "arene_attend",
        *count("e.k.y", "En attente,"),
        f"data modify storage {ST} e.k.e set value {WAITS}",
        f'$data modify storage {ST} e.k.z set value "{soft("Il manque")}{EMPTY}$(k){EMPTY}joueurs"',
        f'execute if score #mn_manque mj_n matches 1 run data modify storage {ST} e.k.z set value "{soft("Il manque 1 joueur, toi ?")}"',
        f'execute if score #mn_manque mj_n matches 0 run data modify storage {ST} e.k.z set value "{soft("Le départ est proche")}"',
        f"$data modify storage {ST} l.b$(k) append from storage {ST} e.k",
    )

    # ------------------------------------------------------------------ the home, the favourite games, the recent ones
    mine = lambda key, what: f"execute store result score #mn_{key} mj_n run data get storage {ST} {what}"
    at_home = f"execute if score #mn_l mj_n matches {HOME} "
    first = sorted((g for g in GAMES if "first" in g), key=lambda g: g["first"])
    F("accueil", f"scoreboard players set #mn_v mj_n {HOME}", call("liste"))  # as who opens it
    F(
        "liste",  # the page #mn_v of one of LISTS; #mn_l: the first page of that list, #mn_p: which one is asked
        f"execute unless score @s mj_num matches 1.. run {groups}numero",
        call("vue"),
        *[
            line
            for orders in LISTS.values()
            for n, order in enumerate(orders)
            for line in (
                f"execute if score #mn_v mj_n matches {order} run scoreboard players set #mn_l mj_n {orders[0]}",
                f"execute if score #mn_v mj_n matches {order} run scoreboard players set #mn_p mj_n {n}",
            )
        ],
        put("a", {**HOLLOW, **{f"d{k}": "rien" for k in range(1, CELLS + 1)}, "tete": "decouvre", "compte": "rien", "v": "rien", "j": 0, "avant": 0, "apres": 0, "s": ""}),
        get("q.id", "@s mj_num"),
        "scoreboard players set #mn_but mj_n 0",
        at_home + "run scoreboard players set #mn_but mj_n 1",
        call("etats"),
        put("s", []),
        put("d", []),
        *[
            line
            for name, key in (("favoris", "fav"), ("recents", "rec"))
            for line in (
                f"execute if score #mn_l mj_n matches {LISTS[name][0]} run {call('miens')}_{key} with storage {ST} q",
                f'execute if score #mn_l mj_n matches {LISTS[name][0]} run data modify storage {ST} a.tete set value "{name}"',
            )
        ],
        call("cases"),
        at_home + f"run {call('moment')}",
        mine("nb", "s"),
        # an empty list says so
        *[
            f"execute if score #mn_nb mj_n matches 0 if score #mn_l mj_n matches {LISTS[name][0]}"
            f' run data modify storage {ST} a.v set value "{name}"'
            for name in tableaux.NOTHING
        ],
        # the page that is asked, or the last one there is
        "scoreboard players operation #mn_m mj_n = #mn_nb mj_n",
        "scoreboard players remove #mn_m mj_n 1",
        f"scoreboard players operation #mn_m mj_n /= #{CELLS} mj_n",
        *[
            f"execute if score #mn_l mj_n matches {orders[0]} if score #mn_m mj_n matches {len(orders)}.. run scoreboard players set #mn_m mj_n {len(orders) - 1}"
            for orders in LISTS.values()
        ],
        "execute if score #mn_p mj_n > #mn_m mj_n run scoreboard players operation #mn_p mj_n = #mn_m mj_n",
        *[
            f"execute if score #mn_l mj_n matches {orders[0]} if score #mn_m mj_n matches {last} if score #mn_p mj_n matches {n}"
            f" run data modify storage {ST} a merge value "
            + compact({"compte": f"{n + 1}sur{last + 1}"} | ({"avant": orders[n - 1]} if n else {}) | ({"apres": orders[n + 1]} if n < last else {}))
            for orders in LISTS.values()
            for last in range(1, len(orders))
            for n in range(last + 1)
        ],
        *[f"execute if score #mn_p mj_n matches {n}.. run {call('saute')}" for n in range(1, max(map(len, LISTS.values())))],
        "scoreboard players set #mn_k mj_n 0",
        *[
            line
            for _ in range(CELLS)
            for line in (
                "scoreboard players add #mn_k mj_n 1",
                f"execute if data storage {ST} s[0] run {call('case')}",
            )
        ],
        # how many others are connected
        "execute store result score #mn_j mj_n if entity @a",
        "scoreboard players remove #mn_j mj_n 1",
        f"execute if score #mn_j mj_n matches {tableaux.MOST_TOLD + 1}.. run scoreboard players set #mn_j mj_n {tableaux.MOST_TOLD}",
        get("a.j", "#mn_j mj_n"),
        with_("ouvre", "a"),
    )
    F("saute", *[f"data remove storage {ST} s[0]"] * CELLS)  # a page further
    F(
        "moment",  # the home: who waits, who plays, then good games to start with, up to a whole page
        *[f"data modify storage {ST} s append from storage {ST} l.b{k}[]" for k in range(BUSY + 1)],
        mine("nb", "s"),
        f'data modify storage {ST} a.tete set value "decouvre"',
        f'execute if score #mn_nb mj_n matches 1.. run data modify storage {ST} a.tete set value "moment"',
        f'data modify storage {ST} a.compte set value "jeux"',
        "execute store result score #mn_tous mj_n if entity @a",
        *[  # those that as many players can play go first
            f"execute if score #mn_nb mj_n matches ..{CELLS - 1} {when} score #mn_tous mj_n matches {SHOWN(g)}.."
            f' unless data storage {ST} s[{{d:"{g["id"]}"}}] run {call("conseille")} {{n:{NUMBER[g["id"]]}}}'
            for when in ("if", "unless")
            for g in first
        ],
    )
    F("conseille", "scoreboard players add #mn_nb mj_n 1", f"$data modify storage {ST} s append from storage {ST} jeux[$(n)].k")
    for key in ("fav", "rec"):
        F(f"miens_{key}", f"$data modify storage {ST} d set from storage {KEPT} p$(id).{key}")
    F(
        "ouvre",
        "$zmenu open mj_jeux @s false "
        + " ".join(f"{key}:$({key})" for key in (*SHOWS, *HOLLOW, *(f"d{k}" for k in range(1, CELLS + 1))))
        + "$(s)",
    )
    F(
        "cases",  # the games of the list « d », as squares
        f"execute unless data storage {ST} d[0] run return 0",
        with_("case_jeu", "d[0]"),
        f"data remove storage {ST} d[0]",
        call("cases"),
    )
    F(
        "case_jeu",
        f"data remove storage {ST} e",
        f"$data modify storage {ST} e set from storage {ST} jeux[$(n)]",
        f"execute unless data storage {ST} e.i run return 0",
        with_("case_etat", "e"),
        f"data modify storage {ST} s append from storage {ST} e.k",
    )
    F(
        "case_etat",
        f"$execute unless data storage {ST} et.g$(n) run return 0",
        "$execute unless score #$(i)_tout mj_n matches 1.. run return 0",  # counted each second: an item cannot be none
        "$" + get("e.k.n", "#$(i)_tout mj_n"),
        "$" + get("m.n", "#$(i)_tout mj_n"),
        f"data modify storage {ST} e.k.e set value {LIVE}",
        with_("case_joue", "m"),
        f"$execute if data storage {ST} et{{g$(n):1}} run {with_('case_attend', 'm')}",
    )
    F("case_joue", *count("e.k.y", "En jeu,"))
    F("case_attend", *count("e.k.y", "En attente,"), f"data modify storage {ST} e.k.e set value {WAITS}")
    F(
        "case",  # the square #mn_k
        get("s[0].k", "#mn_k mj_n"),
        copy("s[0].v", f"{ST} a.s"),
        with_("case_ecrit", "s[0]"),
        f"data remove storage {ST} s[0]",
    )
    F(
        "case_ecrit",
        f"$data modify storage {ST} a.e$(k) set value $(e)",
        f'$data modify storage {ST} a.d$(k) set value "$(d)"',
        f'$data modify storage {ST} a.s set value "$(v) ' + " ".join(f"{key}$(k):$({key})" for key in PARTS if key != "d") + '"',
    )

    # ------------------------------------------------------------------ the others who are connected
    F(
        "autres",  # the list « s »: one's group, then who waits for a game, who plays, who is in the lobby
        put("s", []),
        put("p", {f"b{k}": [] for k in range(1, 5)}),
        "tag @s add mj_mn_moi",
        "scoreboard players set #mn_gr mj_n 0",
        "execute if score @s mj_gr matches 1.. run scoreboard players operation #mn_gr mj_n = @s mj_gr",
        f"execute as @a[tag=!mj_mn_moi] run {call('autre')}",
        "tag @s remove mj_mn_moi",
        *[f"data modify storage {ST} s append from storage {ST} p.b{k}[]" for k in range(1, 5)],
    )
    F(
        "autre",
        f"execute unless score @s mj_num matches 1.. run {groups}numero",
        put(
            "u",
            {
                "e": IN_LOBBY,
                "d": "rien",
                "m": "PLAYER_HEAD",
                "n": 1,
                "c": "#ffd9ea",
                "x": soft("Au hub"),
                "y": EMPTY,
                "z": EMPTY,
                "w": EMPTY,
            },
        ),
        get("u.id", "@s mj_num"),
        with_("autre_nom", "u"),
        "scoreboard players operation #mn_o mj_n = @s mj_num",
        "scoreboard players set #mn_a mj_n 0",
        "execute if score @s mj_lieu matches 1.. run scoreboard players operation #mn_a mj_n = @s mj_lieu",
        numeros.arena("#mn_a mj_n"),
        "scoreboard players set #mn_ordre mj_n 4",
        get("u.a", "#mn_a mj_n"),
        f"execute if score #mn_a mj_n matches 1.. run {with_('autre_ou', 'u')}",
        f"execute if score #mn_a mj_n matches 0 run scoreboard players add #mn_o mj_n {KIND * IDLE}",
        f"execute if score #mn_a mj_n matches 1.. run scoreboard players add #mn_o mj_n {KIND * PLAYER}",
        get("u.o", "#mn_o mj_n"),
        "execute if score #mn_gr mj_n matches 1.. if score @s mj_gr = #mn_gr mj_n run scoreboard players set #mn_ordre mj_n 1",
        f'execute if score #mn_ordre mj_n matches 1 run data modify storage {ST} u.z set value "{soft("De ton groupe")}"',
        *[
            f"execute if score #mn_ordre mj_n matches {k} run data modify storage {ST} p.b{k} append from storage {ST} u"
            for k in range(1, 5)
        ],
    )
    F("autre_ou", f"$function {NS}:menu/autre_jeu with storage {veille.STORE} noms[$(a)]")
    F(
        "autre_jeu",
        f"data modify storage {ST} u.e set value {IN_GAME}",
        f"$data modify storage {ST} u.x set from storage {ST} ar.$(i).k.t",
        f"$data modify storage {ST} u.c set from storage {ST} ar.$(i).k.c",
        "scoreboard players set #mn_ordre mj_n 3",
        f'data modify storage {ST} u.y set value "{soft("En jeu")}"',
        "$execute unless score #$(i)_p mj_n matches 2.. run scoreboard players set #mn_ordre mj_n 2",
        f'execute if score #mn_ordre mj_n matches 2 run data modify storage {ST} u.y set value "{soft("En attente de joueurs")}"',
        f'execute if score @s mj_lieu matches {numeros.WATCHING} run data modify storage {ST} u.y set value "{soft("Regarde une partie")}"',
        f"execute if score @s mj_lieu matches {numeros.WATCHING} run scoreboard players set #mn_ordre mj_n 3",
    )
    HEAD = "@e[type=item_display,tag=mj_mn_tete,limit=1]"
    F(
        "autre_nom",
        f"$execute unless data storage {KEPT} p$(id).nom run {call('nomme')} {{id:$(id)}}",
        f"$data modify storage {ST} u.t set from storage {KEPT} p$(id).nom",
    )
    F(
        "nomme",  # once for each player: their head is where the game writes a name we can read
        'summon item_display ~ ~ ~ {Tags:["mj_mn_tete"]}',
        f"loot replace entity {HEAD} contents loot {NS}:tete",
        f'$data modify storage {KEPT} p$(id).nom set from entity {HEAD} item.components."minecraft:profile".name',
        "kill @e[type=item_display,tag=mj_mn_tete]",
    )
    F(
        "joueurs",
        call("autres"),
        f"execute unless data storage {ST} s[0] run return run "
        + say(grey("Tu es seul sur le serveur pour l'instant.")),
        put("a", {**{f"e{k}": 0 for k in range(1, SEATS + 1)}, "s": ""}),
        "scoreboard players set #mn_k mj_n 0",
        *[
            line
            for _ in range(SEATS)
            for line in (
                "scoreboard players add #mn_k mj_n 1",
                f"execute if data storage {ST} s[0] run {call('case')}",
            )
        ],
        with_("joueurs_ouvre", "a"),
    )
    F(
        "joueurs_ouvre",
        "$zmenu open mj_joueurs @s false " + " ".join(f"e{k}:$(e{k})" for k in range(1, SEATS + 1)) + "$(s)",
    )

    # ------------------------------------------------------------------ to somebody, in their very arena
    gone = [
        "$tag @a[scores={mj_num=$(n)}] add mj_mn_but",
        f"execute unless entity {target} run return run " + say(grey("Ce joueur n'est plus en ligne.")),
        "execute if entity @s[tag=mj_mn_but] run return 0",
        f"scoreboard players operation #mn_a mj_n = {target} mj_lieu",
        "execute unless score #mn_a mj_n matches 1.. run return run "
        + say({"selector": target}, grey(" est revenu au hub.")),
        "scoreboard players operation #mn_but mj_n = #mn_a mj_n",
        numeros.arena("#mn_a mj_n"),
        get("q.n", "#mn_a mj_n"),
        with_("prend_arene", "q"),
        f"execute unless data storage {ST} e.i run return 0",
    ]
    for name in ("rejoint", "suit"):  # the mark of who is joined never stays on them
        F(name, f"$function {NS}:menu/{name}_va {{n:$(n)}}", "tag @a remove mj_mn_but")
    F(
        "rejoint_va",
        outside,
        *gone,
        # who watches is joined on the balcony
        f"execute if score #mn_but mj_n matches {numeros.WATCHING} run return run {with_('voir', 'e')}",
        with_("entre", "e"),
    )
    F("suit_va", outside, *gone, with_("voir", "e"))
    F(
        "invite",
        "tag @a remove mj_gr_vise",
        "$tag @a[scores={mj_num=$(n)}] add mj_gr_vise",
        f"{groups}invite",
    )
    watch_link = lambda text: {
        "text": f"[{text}]",
        "color": PINK_LINK,
        "bold": True,
        "click_event": {"action": "run_command", "command": "trigger mj_menu set $(o)"},
        "hover_event": {"action": "show_text", "value": "Clique pour suivre la partie"},
    }
    F(
        "entre",  # the arena « e », if it still takes somebody
        outside,
        "$execute if score #$(i)_p mj_n matches 3.. run return run "
        + say(grey("Cette partie vient de se terminer.")),
        f'$function {NS}:$(j) {{i:"$(i)",a:"$(a)",n:$(n)}}',
    )
    F(
        "salle",  # a room of a duel: for the whole group, or not at all
        f"$function {NS}:salon/$(a)/compte",
        "scoreboard players set #besoin mj_n 1",
        f"execute if entity @s[tag=mj_gr_chef] run {groups}combien",
        "$scoreboard players operation #mn_reste mj_n = #$(i)_reste mj_n",
        f"$execute unless function {NS}:$(i)/ouvert run return run {call('complet')} {{n:$(n)}}",
        "execute if score #mn_reste mj_n < #besoin mj_n run return run "
        + say(grey("Il n'y a plus assez de places dans cette salle pour tout ton groupe.")),
        f"$function {NS}:salon/$(a)/mene_$(i)",
    )
    F(
        "complet",
        "$scoreboard players set #mn_o mj_n $(n)",
        f"scoreboard players add #mn_o mj_n {click(WATCH, ARENA, 0)}",
        get("m.o", "#mn_o mj_n"),
        with_("complet_dit", "m"),
        no,
    )
    F(
        "complet_dit",
        "$" + say(grey("Cette partie est complète, ou elle a commencé.  "), watch_link("Regarder")),
    )
    F(
        "voir",  # the arena « e », from its balcony
        outside,
        "$execute if score #$(i) mj_n matches 1.. if score #$(i)_p mj_n matches 1..2 run return run"
        f' function {NS}:menu {{menu:"mj_voir_$(i)"}}',
        "$execute if score #$(i) mj_n matches 1.. unless score #$(i)_p mj_n matches 1.. run return run "
        + say(grey("La partie n'a pas encore commencé : entre pour jouer.")),
        say(grey("Personne ne joue à ce jeu pour l'instant.")),
    )

    # ------------------------------------------------------------------ favourite and recent games
    F(
        "aime_ici",  # the game of « e », then the same page again
        f"execute if score #mn_genre mj_n matches {GAME} run {copy('q.n', f'{ST} e.n')}",
        f"execute unless score #mn_genre mj_n matches {GAME} run {copy('q.n', f'{ST} e.g')}",
        with_("aime", "q"),
        call("revient"),
    )
    F("aime_porte", copy("q.n", f"{ST} e.n"), with_("aime", "q"), with_("rouvre", "e"))
    F("rouvre", f'$function {NS}:$(p) {{i:"$(i)",n:$(n)}}')
    F(
        "aime",
        f"$execute store success score #mn_deja mj_n run data remove storage {KEPT} p$(id).fav[{{n:$(n)}}]",
        "execute if score #mn_deja mj_n matches 1 run return run playsound block.amethyst_block.hit master @s ~ ~ ~ 1 0.8",
        "scoreboard players set #mn_nf mj_n 0",
        f"$execute store result score #mn_nf mj_n run data get storage {KEPT} p$(id).fav",
        f"execute if score #mn_nf mj_n matches {FAVOURITES}.. run {no}",
        f"execute if score #mn_nf mj_n matches {FAVOURITES}.. run return run "
        + say(grey(f"Tu as déjà {FAVOURITES} favoris : retires-en un d'abord.")),
        f"$data modify storage {KEPT} p$(id).fav append value {{n:$(n)}}",
        "playsound block.amethyst_block.chime master @s ~ ~ ~ 1 1.4",
    )
    F(
        "aimes",  # {n, ou}: is the game n a favourite one of who looks? told in « a.f » of the storage « ou »
        f'$data modify storage {ST} v set value {{n:$(n),ou:"$(ou)"}}',
        get("v.id", "@s mj_num"),
        with_("aimes_lit", "v"),
    )
    F(
        "aimes_lit",
        "$data modify storage $(ou) a.f set value 0",
        f"$execute if data storage {KEPT} p$(id).fav[{{n:$(n)}}] run data modify storage $(ou) a.f set value 1",
    )
    F(
        "porte",  # the window of a game without rooms nor maps; its arena wakes up while they read
        f'${veille_call(NS)}reveille {{i:"$(i)"}}',
        put("a", {"f": 0}),
        f'$data modify storage {ST} a.i set value "$(i)"',
        f'${call("aimes")} {{n:$(n),ou:"{ST}"}}',
        with_("porte_ouvre", "a"),
    )
    # a new number starts with nothing, even if a crash gave back one that had been used
    F("neuf", f"$data remove storage {KEPT} p$(neuf)")
    F("porte_ouvre", "$zmenu open mj_$(i) @s false f:$(f)")
    F(
        "recent",  # {n}: as who leaves a game
        f"$data modify storage {ST} v set value {{n:$(n)}}",
        get("v.id", "@s mj_num"),
        with_("recent_ecrit", "v"),
    )
    F(
        "recent_ecrit",
        f"$data remove storage {KEPT} p$(id).rec[{{n:$(n)}}]",
        f"$data modify storage {KEPT} p$(id).rec prepend value {{n:$(n)}}",
        f"$data remove storage {KEPT} p$(id).rec[{RECENT}]",
    )

    # ------------------------------------------------------------------ a game drawn by chance
    spare = [g for g in GAMES if len(HALLS(g)) > 1]
    for g in spare:
        F(
            f"libre_{g['id']}",
            *[f"execute unless score #{o['id']}_p mj_n matches 1.. run return 1" for o in HALLS(g)],
            "return fail",
        )
    for g in FEW:  # some may wait already, or be on their way
        F(
            f"libre_{g['id']}",
            f"execute if score #{g['id']}_p mj_n matches 1.. run return fail",
            f"function {NS}:places/{g['id']}/compte",
            f"scoreboard players operation #mn_total mj_n = #{g['id']}_ici mj_n",
            "scoreboard players operation #mn_total mj_n += #besoin mj_n",
            f"execute if score #mn_total mj_n matches ..{capacity(g)} run return 1",
            "return fail",
        )
    F(
        "hasard",  # one that as many players can play now, whose place is free
        put("h", []),
        "scoreboard players set #mn_but mj_n 2",
        call("etats"),
        *[
            f"execute if score #besoin mj_n matches {SHOWN(g)}..{capacity(g)}"
            + (
                f" if function {NS}:menu/libre_{g['id']}"
                if g in spare + FEW
                else f" unless score #{g['id']}_p mj_n matches 1.."
            )
            + f" run data modify storage {ST} h append value {{n:{NUMBER[g['id']]}}}"
            for g in GAMES
        ],
        f"execute unless data storage {ST} h[0] run return run "
        + say(grey("Aucun jeu n'est libre pour autant de joueurs en ce moment.")),
        # never the same twice, if there is another one
        get("m.n", "@s mj_mn_tire"),
        copy("h2", f"{ST} h"),
        with_("hasard_autre", "m"),
        f"execute if data storage {ST} h2[0] run {copy('h', f'{ST} h2')}",
        mine("nh", "h"),
        "scoreboard players remove #mn_nh mj_n 1",
        get("m.nh", "#mn_nh mj_n"),
        with_("hasard_tire", "m"),
        with_("hasard_jeu", "m"),
        copy("a", f"{ST} e.k"),
        f"execute store result score @s mj_mn_tire run data get storage {ST} e.n",
        get("m.n", "#besoin mj_n"),
        f'data modify storage {ST} a.y set value "{soft("Pour toi seul")}"',
        f"execute if score #besoin mj_n matches 2.. run {with_('hasard_groupe', 'm')}",
        with_("hasard_ouvre", "a"),
    )
    F("hasard_autre", f"$data remove storage {ST} h2[{{n:$(n)}}]")
    F(
        "hasard_tire",
        "scoreboard players set #mn_de mj_n 0",
        "$execute if score #mn_nh mj_n matches 1.. store result score #mn_de mj_n run random value 0..$(nh)",
        get("m.de", "#mn_de mj_n"),
    )
    F(
        "hasard_jeu",
        f"$data modify storage {ST} q.n set from storage {ST} h[$(de)].n",
        with_("prend_jeu", "q"),
    )
    F("hasard_groupe", f'$data modify storage {ST} a.y set value "{soft("Pour ton groupe de")}{EMPTY}$(n)"')
    F("hasard_ouvre", "$zmenu open mj_hasard @s false " + " ".join(f"{key}:$({key})" for key in "mtcxyzwo"))
    return dict(
        tick=[f"execute as @a[scores={{mj_menu=1..}}] at @s run {call('demande')}"],
        second=["scoreboard players enable @a mj_menu"],
        load=[
            "scoreboard objectives add mj_menu trigger",
            *(f"scoreboard objectives add {name} dummy" for name in ("mj_pg", "mj_pgv", "mj_mn_tire")),
            *(f"scoreboard players set #{n} mj_n {n}" for n in (GESTURE, KIND, CELLS)),
            call("donnees"),
        ],
    )


veille_call = lambda NS: f"function {NS}:veille/"


def _sides(g):
    """The sizes of a duel at the index of their number of players a side."""
    names = dict(zip(g["modes"], SIDES(g)))
    return [names.get(size, "") for size in range(1, max(g["modes"]) + 1)]


# ---------------------------------------------------------------------- the windows
arg = lambda key: f"%zmenu_argument_{key}%"
told_by = lambda key, value, how="EQUALS_STRING": {
    "type": "placeholder",
    "placeholder": arg(key),
    "value": str(value),
    "action": how,
}
SOUND = {"sound": "UI_BUTTON_CLICK"}
LEFT, RIGHT, KEY = ["LEFT", "SHIFT_LEFT"], ["RIGHT", "SHIFT_RIGHT"], ["SWAP_OFFHAND"]
GREEN, YELLOW, STAR = "<green>Clic gauche : ", "<yellow>Clic droit : ", "<#ffd65c>Touche F : "


def gestures(play=None, watch=None, love=None):
    """Each one: the actions of a click."""
    out = {}
    for name, clicks, act in (("jouer", LEFT, play), ("voir", RIGHT, watch), ("favori", KEY, love)):
        if act:
            out[name] = {"clicks": clicks, "success": act}
    return {**SOUND, "click-requirement": out}


def tabs(small, active, unseen=fenetres.unseen):
    """The column on the left: always there, in every page."""
    it = {}
    for k, family in enumerate([None, *tabbed()]):
        name, _, color = FAMILIES[family] if family else ("Accueil", None, "#ff9ecf")
        what = "Ce qui se passe, tes favoris" if family is None else _how_many(family)
        it[f"onglet_{family or 'accueil'}"] = {
            "slot": 9 * k,
            "item": unseen(
                f"<{color}><b>{small(name)}</b>",
                [f"<gray>{what}", "", "<#ff9ecf>Tu es ici" if k == active else "<green>Clique pour ouvrir"],
            ),
            **SOUND,
            "actions": [ask(first_page(family) if family else HOME)],
        }
    return it


def _how_many(family):
    count = sum(g["family"] == family for g in GAMES)
    return f"{count} jeu{'x' * (count > 1)}"


def _foot(small):
    button = lambda at, color, name, line, act, **more: {
        "slots": fenetres.spread(*at, 1),
        "item": fenetres.unseen(f"<{color}><b>{small(name)}</b>", [f"<gray>{line}"]),
        **SOUND,
        "actions": [act],
        **more,
    }
    return {
        "retour": button(
            feuilles.BACK, "#c77dff", "retour", "La dernière page que tu as vue", ask(BEFORE)
        ),
        "hasard": button(
            feuilles.CHANCE, "#6ece7a", "au hasard", "Un jeu libre, à ton nombre de joueurs", ask(CHANCE)
        ),
    }


def foot(small, row, number=None, unseen=None):
    """The last row of the window of a game: back, its star, the home. number: of the game, for its star (argument « f »).
    unseen: of a window made of pieces, which draws the star itself."""
    drawn, unseen = unseen, unseen or fenetres.unseen
    at = lambda key: fenetres.spread((row, fenetres.FOOT[key][0]), fenetres.FOOT[key][1], 1)
    out = {
        "retour": {
            "slots": at("retour"),
            "item": unseen(
                f"<#c77dff><b>{small('retour')}</b>", ["<gray>La dernière page que tu as vue"]
            ),
            **SOUND,
            "actions": [ask(BACK)],
        },
        "accueil": {
            "slots": at("accueil"),
            "item": unseen(
                f"<#ff9ecf><b>{small('accueil')}</b>", ["<gray>Ce qui se passe, tes favoris, tous les jeux"]
            ),
            **SOUND,
            "actions": [ask(HOME)],
        },
    }
    for state, material, picture, name, line in (
        (0, "GRAY_DYE", "favori_non", "<gray>Pas dans tes favoris", "<green>Clique pour l'ajouter"),
        (1, "NETHER_STAR", "favori", "<#ffd65c>Dans tes favoris", "<green>Clique pour le retirer"),
    ):
        lines = ["<gray>Tes favoris sont à l'accueil de la boussole", "", line]
        if number:
            out[f"favori_{state}"] = {
                "slot": 9 * row + fenetres.STAR,
                "view-requirement": {"requirements": [told_by("f", state)]},
                "item": drawn(name, lines)
                if drawn
                else {"material": material, "item-model": f"minijeux:{picture}", "name": name, "lore": lines},
                **SOUND,
                "actions": [ask(click(LOVE_GATE, GAME, number))],
            }
    return out


def _page(small, frame, sheet, lore):
    """A family. lore(g): the rules and the facts that every window tells of a game."""
    order, family, number, count, games = sheet
    name, icon, color = FAMILIES[family]
    it = tabs(small, 1 + tabbed().index(family))
    it[f"quartier_{family}"] = {  # its name leads to its quarter of the lobby
        "slots": fenetres.spread((0, 1), 8, 1),
        "item": fenetres.unseen(
            f"<{color}><b>{small(name)}</b>", ["<gray>Un quartier du hub", "", "<green>Clique pour y aller"]
        ),
        **SOUND,
        "actions": [
            CLOSE,
            {"type": "player_command", "commands": [quartiers.ORDER(family)]},
        ],
    }
    for k, g in enumerate(games):
        n = NUMBER[g["id"]]
        row, column = feuilles.card(k)
        slots = fenetres.spread((row, column), feuilles.WIDE, 1)
        opens = g in DUELS or g in MAPPED  # another window: nothing to close first, the mouse stays in place
        act = gestures(
            [*([] if opens else [CLOSE]), ask(click(PLAY, GAME, n))],
            [CLOSE, ask(click(WATCH, GAME, n))],
            [ask(click(LOVE, GAME, n))],
        )
        title = f"<{g['hexa']}><b>{small(g['name'])}</b>"
        plays = (
            "choisir la taille des équipes" if g in DUELS else "choisir la carte" if g in MAPPED else "jouer"
        )
        for state, now in enumerate(
            (
                "<gray>Personne pour l'instant",
                f"<#8fe08f>● En attente : <white>{arg(f'n{n}')}",
                f"<#ffd65c>● En jeu : <white>{arg(f'n{n}')}",
            )
        ):
            when = told_by(f"e{n}", state)
            text = lambda star: [
                *lore(g),
                now,
                "",
                GREEN + plays,
                YELLOW + "regarder",
                STAR + ("retirer des favoris" if star else "ajouter aux favoris"),
            ]
            for star in (0, 1):  # the whole card says the same
                seen = {"view-requirement": {"requirements": [when, told_by(f"f{n}", star)]}}
                it[f"{g['id']}_{state}_{star}"] = {
                    "slot": slots[0],
                    **seen,
                    "item": {
                        "material": g["icon"].upper(),
                        "amount": arg(f"n{n}") if state else 1,
                        "name": title,
                        "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                        "lore": text(star),
                        **({"glow": True} if state else {}),
                    },
                    **act,
                }
                it[f"{g['id']}_{state}_nom_{star}"] = {
                    "slots": slots[1:-1],
                    **seen,
                    "item": fenetres.unseen(title, text(star)),
                    **act,
                }
                item = fenetres.unseen(title, text(star))
                if star:
                    item = {**item, "material": "NETHER_STAR", "item-model": "minijeux:favori_coin"}
                it[f"{g['id']}_{state}_bout_{star}"] = {
                    "slot": slots[-1],
                    **seen,
                    "item": item,
                    **act,
                }
    for there, (at, columns), to, title in (
        (number > 1, feuilles.BEFORE, order - 1, "page précédente"),
        (number < count, feuilles.AFTER, order + 1, "page suivante"),
    ):
        if there:
            it[title.replace(" ", "_").replace("é", "e")] = {
                "slots": fenetres.spread(at, columns, 1),
                "item": fenetres.unseen(f"<#ffd9ea><b>{small(title)}</b>", [f"<gray>{number} sur {count}"]),
                **SOUND,
                "actions": [ask(to)],
            }
    it |= _foot(small)
    draw = lambda text: feuilles.page(
        text,
        _colours(),
        1 + tabbed().index(family),
        [(g.get("short", g["name"]), fenetres.rgb(g["hexa"])) for g in games],
        icon,
        fenetres.rgb(color),
        number,
        count,
    )
    return {"size": 54, "name": frame(f"page_{family}_{number}", draw, name, color), "items": it}


_colours = lambda: [(FAMILIES[f][1], fenetres.rgb(FAMILIES[f][2])) for f in tabbed()]
def _squares(k, slot, looks, beside=()):
    """The looks of the square k: only the one that its argument « e » names is seen. beside: the slots of its name."""
    o = arg(f"o{k}")
    does = lambda gesture: ask(f"{gesture}{o}")  # the digits follow each other
    lines = [f"<gray>{arg(f'x{k}')}", None, f"<gray>{arg(f'z{k}')}", f"<gray>{arg(f'w{k}')}", ""]
    thing = {"material": arg(f"m{k}"), "amount": arg(f"n{k}"), "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"], "model-id": pieces.MARK}
    head = {"playerHead": arg(f"t{k}")}
    play, watch, love = [CLOSE, does(PLAY)], [CLOSE, does(WATCH)], [does(LOVE)]
    all_looks = {
        CALM: (thing, "gray", [GREEN + "jouer", YELLOW + "regarder", STAR + "favori"], (play, watch, love)),
        LIVE: (thing, "#ffd65c", [GREEN + "jouer", YELLOW + "regarder", STAR + "favori"], (play, watch, love)),
        WAITS: (thing, "#8fe08f", [GREEN + "jouer avec eux", YELLOW + "regarder", STAR + "favori"], (play, watch, love)),
        PLAYS: (thing, "#ffd65c", ["<yellow>Clique pour regarder", STAR + "favori"], (watch, watch, love)),
        IN_GAME: (head, "#ffd65c", [GREEN + "rejoindre", YELLOW + "regarder"], (play, watch, None)),
        IN_LOBBY: (head, "gray", ["<green>Clique pour l'inviter dans ton groupe"], (play, play, None)),
    }
    out = {}
    for look in looks:
        item, color, hints, acts = all_looks[look]
        lore = [line or f"<{color}>{arg(f'y{k}')}" for line in lines[:-1]] + ["", *hints]
        name = f"<{arg(f'c{k}')}><b>{arg(f't{k}')}</b>"
        does_all = {"view-requirement": {"requirements": [told_by(f"e{k}", look)]}, **gestures(*acts)}
        out[f"case_{k}_{look}"] = {"slot": slot, "item": {**item, "name": name, "lore": lore}, **does_all}
        if beside:
            out[f"case_{k}_{look}_nom"] = {"slots": beside, "item": pieces.unseen(name, lore), **does_all}
    return out


def name_on_card(font, g):
    """The whole name of a game if it holds on one line, else the one that its sheet gives for the cards."""
    return g["name"] if font.wide(g["name"]) <= tableaux.NAME else g.get("short", g["name"])


def _home(small, font):
    """The home, one's favourite games and the recent ones: six cards, whatever they hold (tableaux.home)."""
    it = tabs(small, 0, pieces.unseen)
    for k, (row, column) in enumerate(tableaux.CARDS, 1):
        icon, *name = (9 * row + column + n for n in range(4))
        it |= _squares(k, icon, range(CALM, LIVE + 1), name)
    button = lambda row, columns, color, name, lines, order, **more: {
        "slots": [9 * row + column for column in columns],
        "item": pieces.unseen(f"<{color}><b>{small(name)}</b>", lines),
        **SOUND,
        "actions": [ask(order)],
        **more,
    }
    seen = lambda key, value, how="EQUALS_STRING": {"view-requirement": {"requirements": [told_by(key, value, how)]}}
    press = ["", "<green>Clique pour ouvrir"]
    it["favoris"] = button(4, range(1, 5), "#ffd65c", "favoris", ["<gray>La touche F, sur un jeu, l'ajoute ou le retire", *press], LISTS["favoris"][0])
    it["recents"] = button(4, range(5, 9), "#be86ff", "récents", ["<gray>Tes derniers jeux", *press], LISTS["recents"][0])
    chance = lambda columns: button(5, columns, "#ff9ecf", "jeu aléatoire", ["<gray>Un jeu libre, à ton nombre de joueurs"], CHANCE)
    it["hasard"] = chance(range(1, 7))
    it["hasard_bout"] = chance((7, 8)) | seen("j", 0)
    it["joueurs"] = button(
        5, (7, 8), "#7eb8ff", "joueurs connectés", [f"<gray>Avec toi : <white>{arg('j')}", "", "<green>Rejoins-les, ou invite-les"], PLAYERS
    ) | seen("j", 0, "DIFFERENT_STRING")
    for key, column, name in (("avant", 7, "page précédente"), ("apres", 8, "page suivante")):
        it[key] = {
            "slot": column,
            "item": pieces.unseen(f"<#ffd9ea><b>{small(name)}</b>", []),
            **SOUND,
            "actions": [ask(arg(key))],
            **seen(key, 0, "DIFFERENT_STRING"),
        }
    title = tableaux.home(font, {g["id"]: name_on_card(font, g) for g in GAMES}, tabbed(), LISTED)
    return {"size": 54, "name": title.written(), "items": it}


def windows(frame, small, lore, font):
    """name -> content. lore(g): what every window tells of a game; font: of the windows made of pieces."""
    out = {"jeux": _home(small, font)}
    # the families
    for sheet in sheets():
        out[f"page_{sheet[1]}_{sheet[2]}"] = _page(small, frame, sheet, lore)
    # everybody
    it = foot(small, 4)
    for k, (row, column) in enumerate(SEATS_AT[:SEATS], 1):
        it |= _squares(k, 9 * row + column, (IN_GAME, IN_LOBBY))
    draw = lambda text: feuilles.players(text, SEATS_AT)
    out["joueurs"] = {
        "size": 45,
        "name": frame("joueurs", draw, "joueurs connectés", "#ffd9ea"),
        "items": it,
    }
    # a game drawn by chance
    o, title = arg("o"), f"<{arg('c')}><b>{arg('t')}</b>"
    about = [f"<gray>{arg(key)}" for key in "zw"] + ["", f"<#ff9ecf>◆ <gray>{arg('x')}", f"<#ff9ecf>◆ <gray>{arg('y')}"]
    press = lambda column, name, color, lines, *acts: {
        "slots": fenetres.spread((2, column), 4, 2),
        "item": fenetres.unseen(f"<{color}><b>{small(name)}</b>", lines),
        **SOUND,
        "actions": list(acts),
    }
    draw = feuilles.chance
    out["hasard"] = {
        "size": 45,
        "name": frame("hasard", draw, "le hasard propose", "#ffd9ea"),
        "items": {
            "jeu": {
                "slot": 13,
                "item": {
                    "material": arg("m"),
                    "name": title,
                    "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                    "glow": True,
                    "lore": about,
                },
            },
            "jouer": press(0, "jouer", "#6ece7a", [title, *about], CLOSE, ask(f"{PLAY}{o}")),
            "autre": press(5, "un autre", "#ffd65c", ["<gray>Le hasard propose encore"], ask(CHANCE)),
            **foot(small, 4),
        },
    }
    return out
