"""Who holds the record of each race (ADR 0095).

The scoreboard only keeps a time (``#<arena>_record``). The name goes with it in a storage, as
``{jump: {nom: "Bob", temps: 1853}}``: MineControl reads that line in the console, and the windows of
the maps show it. Before, it was only on the sign in front of the gate, where ``reprend`` finds the
name of who already held a record.
"""

TOLD = "rpb"  # for a window: the record, who holds it, the best time of who looks


def store(ns):
    return f"storage {ns}:records"


def write(kit, races):
    """races: their arenas. Returns what to run at the start of the server."""
    NS, ST = kit.NS, store(kit.NS)
    W = lambda name, *lines: kit.W(kit.fn / f"records/{name}.mcfunction", "\n".join(lines) + "\n")
    HEAD = "@e[type=item_display,tag=mj_record_tete,limit=1]"
    time = "execute store result {} {}.temps int 1 run scoreboard players get #{}_record mj_n"
    W(
        "note",  # as who made it, {jeu}: a player's head is where the game writes a name we can read
        'summon item_display ~ ~ ~ {Tags:["mj_record_tete"]}',
        f"loot replace entity {HEAD} contents loot {NS}:tete",
        f'$data modify {ST} $(jeu).nom set from entity {HEAD} item.components."minecraft:profile".name',
        "kill @e[type=item_display,tag=mj_record_tete]",
        "$" + time.format(ST, "$(jeu)", "$(jeu)"),
    )
    W(
        "reprend",  # those made before: the sign was written with the name of the player
        *[
            line
            for i in races
            for line in (
                f"execute if score #{i}_record mj_n matches 0.. unless data {ST} {i}.nom run data modify {ST} {i}.nom"
                f" set from entity @e[type=text_display,tag=mj_record_{i},limit=1] text.extra[0].insertion",
                f"execute if data {ST} {i}.nom run " + time.format(ST, i, i).removeprefix("execute run "),
            )
        ],
    )
    return [f"schedule function {NS}:records/reprend 5s"]  # the signs are not there at once


def forget(ns, i):
    return f"data remove {store(ns)} {i}\n"


def told(ns, st, k, i, best):
    """Commands that give all three to a window, for its k-th map."""
    L = []
    for what, score in (("r", f"#{i}_record mj_n"), ("b", f"@s {best}")):
        L += [
            f'data modify storage {st} a.{what}{k} set value "aucun"',
            f"execute if score {score} matches 0.. run scoreboard players operation #u mj_n = {score}",
            f'execute if score {score} matches 0.. run function {ns}:carte/duree {{vers:"{what}{k}"}}',
        ]
    return [
        *L,
        f'data modify storage {st} a.p{k} set value "personne"',
        f"data modify storage {st} a.p{k} set from {store(ns)} {i}.nom",
    ]


def lines(k):
    """What the window shows of it."""
    row = lambda what, key, color="white": f"<#ff9ecf>◆ <gray>{what} : <{color}>%zmenu_argument_{key}{k}%"
    return [
        row("Record du serveur", "r"),
        row("Tenu par", "p", "#ffd65c"),
        row("Ton meilleur temps", "b"),
        "",
    ]
