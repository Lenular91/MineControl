"""How the maps reach the world: structures and commands, one slice at a time."""

from jeux.liste import GAMES
from moteur import atelier, records, structures
from moteur.arenes import AREA, BASE_OF, DRAWN, DUELS, OWN, RACES, ROOMS_AT, SIZE, VAST
from moteur.atelier import commands
from moteur.commun import DIM, NS, W
from moteur.monde import OVER
from outils.dessin.bruit import G


def relative(lines, x):
    """The same commands, from the middle of the arena: one drawing serves all the rooms of a game."""
    out = []
    for line in lines:
        words = line.split(" ")
        for k in {"setblock": (1,), "fill": (1, 4), "fillbiome": (1, 4), "place": (3,), "execute": (3,)}[
            words[0]
        ]:
            words[k] = f"~{int(words[k]) - x or ''}"
        out.append(" ".join(words))
    return out


def emit(site, name, L, dim, at=(), size=4000):
    """at: the middle of each arena drawn that way, when the commands are relative. size: how many commands in one
    tick; each of them is heavy on a vast map, and players would time out while the game stands still."""
    fn, parts = site.fn, site.parts
    site.stats[name] = len(L)
    slices = [[]]
    for line in L:
        if len(slices[-1]) >= size or slices[-1] and line.startswith("place "):  # one piece in a tick
            slices.append([])
        slices[-1].append(line)
    names = [f"pose/{name}_{i}" for i in range(len(slices))]
    for n, part in zip(names, slices):
        W(fn / f"{n}.mcfunction", "\n".join(part) + "\n")
    parts.extend((n, f"{dim} positioned {x} 0 0") for x in at for n in names)
    if not at:
        parts.extend((n, dim) for n in names)


def drawing(site, name, made):
    """The commands of a drawing: nearly all of it goes in structures, read once (structures.py)."""
    pack = site.pack
    before, pieces, after = made
    laid = []
    for k, ((x, y, z), data, ((a, b, c), block)) in enumerate(pieces):
        piece = f"decor/{name}" + (f"/{k}" if len(pieces) > 1 else "")
        file = pack / f"data/{NS}/structure/{piece}.nbt"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        laid += [
            f"place template {NS}:{piece} {x} {y} {z}",
            # a server short of memory leaves a piece out, and says so in its log only
            f"execute unless block {a} {b} {c} minecraft:{block} run scoreboard players set #rate mj_n 1",
        ]
        site.pieces.setdefault(name, []).append(piece)
    return [*before, *laid, *after]


def forget(site, name):
    """The game keeps a structure it has read until it stops: 52 bytes for each block, 360 MB for all the maps."""
    emit(
        site,
        f"oublie_{name}",
        [f'function {NS}:oublie {{n:"{piece}"}}' for piece in site.pieces[name]],
        "minecraft:overworld",
    )


# The lobby is drawn over the old one, which must go: trees, paths and islets may have moved
LAND = (-108, -105, 104, 88)  # what is loaded: at most 256 chunks


def around(x1, z1, x2, z2, w):
    """An area without the square of 2w + 1 blocks in its middle."""
    return ((x1, z1, x2, -w - 1), (x1, w + 1, x2, z2), (x1, -w, -w - 1, w), (w + 1, -w, x2, w))


moved = lambda B, x: {(a - x, b, c): block for (a, b, c), block in B.items()}


def wipe(site, g):
    """A drawing that changed: the old one must go, from the top so that no water is left falling."""
    cx, w = g["x"], g["half"]
    top = min(319, max(y for _, y, _ in site.blocks[g["id"]]) + 12)  # not over the top of the world
    deep = 64  # few commands: the game keeps every line in memory
    erase = [
        f"fill {x} {y + 1 - deep} {z} {min(x + 63, cx + w)} {y} {min(z + 63, w)} air"
        for y in range(top, 45, -deep)
        for x in range(cx - w, cx + w + 1, 64)
        for z in range(-w, w + 1, 64)
    ]
    if (
        g in VAST
    ):  # nothing to take away the first time: a game that looks at 70 million blocks for nothing stands still
        erase = [f"execute if score #{g['id']}_dessin mj_n matches 1 run {line}" for line in erase]
    at = ROOMS_AT(g)
    emit(site, f"vide_{g['id']}", relative(erase, cx) if at else erase, DIM, at, SIZE(g) // 4)


def lay(site, g, held):
    lines = drawing(site, g["id"], held)
    at = ROOMS_AT(g)
    emit(site, g["id"], relative(lines, g["x"]) if at else lines, DIM, at, SIZE(g))
    forget(site, g["id"])


def paint_sky(site, g):
    """From below the clouds to well above who watches."""
    if not OVER[g["id"]]:
        return
    cx, w = g["x"], AREA(g)
    high = 319 if g in VAST else 255
    sky = [
        f"fillbiome {x} 0 {z} {min(x + 63, cx + w)} {high} {min(z + 63, w)} {NS}:{OVER[g['id']]}"
        for x in range(cx - w, cx + w + 1, 64)
        for z in range(-w, w + 1, 64)
    ] + [
        "fillbiome {} {} {} {} {} {} {}:{}".format(
            x1, *(ys or (0, 255))[:1], z1, x2, *(ys or (0, 255))[1:], z2, NS, name
        )
        for x1, z1, x2, z2, name, *ys in g.get("biomes", ())
    ]
    at = ROOMS_AT(g)
    emit(site, f"ciel_{g['id']}", relative(sky, cx) if at else sky, DIM, at)


def squares(cx, w):
    """The parts of an area that can be loaded: 256 chunks at most for one command, or it loads nothing."""
    return [
        f"{x} {z} {min(x + 239, cx + w)} {min(z + 239, w)}"
        for x in range(cx - w, cx + w + 1, 240)
        for z in range(-w, w + 1, 240)
    ]


def dessins(site):
    """The lobby, then each map: what draws it, slice after slice."""
    fn = site.fn
    # A structure block that marks a corner drops the structure of its name when a signal reaches it
    W(
        fn / "oublie.mcfunction",
        f'$setblock 0 -63 0 structure_block[mode=corner]{{mode:"CORNER",name:"{NS}:$(n)"}}\n'
        "setblock 0 -62 0 redstone_block\nsetblock 0 -62 0 air\nsetblock 0 -63 0 air\n",
    )
    DEEP = min(y for _, y, _ in site.hub)
    top = max(y for _, y, _ in site.hub)
    top += (G - top) % 4  # by layers of four, one of which ends with the ground
    emit(
        site,
        "vide_hub",
        [
            f"fill {x} {y - 3} {z} {min(x + 63, x2)} {y} {min(z + 63, z2)} air"
            for y in range(top, DEEP - 1, -4)
            # who stands on the plaza meanwhile keeps the ground under their feet: it does not move
            for x1, z1, x2, z2 in (around(*LAND, 20) if y == G else (LAND,))
            for x in range(x1, x2 + 1, 64)
            for z in range(z1, z2 + 1, 64)
        ],
        "minecraft:overworld",
    )
    first, *rest = atelier.spread(
        structures.drawn,
        [commands(site.hub, "stone")] + [site.commands[g["id"]] + g.get("copy", []) for g in DRAWN],
    )
    emit(site, "hub", drawing(site, "hub", first), "minecraft:overworld")
    forget(site, "hub")
    for g in DUELS:
        first = next(o for o in GAMES if o["id"] == BASE_OF(g))
        assert moved(site.blocks[g["id"]], g["x"]) == moved(site.blocks[first["id"]], first["x"]), g["id"]
    for g, laid in zip(
        DRAWN, rest
    ):  # one after the other, and loaded for that time only: together they would fill the memory
        held = [
            area
            for x in ROOMS_AT(g) or [g["x"]]
            for area in squares(x, g["half"] + 8 if g in VAST else max(AREA(g), g["half"]))
        ]
        emit(site, f"ouvre_{g['id']}", [f"forceload add {area}" for area in held], DIM, size=1)
        if g in OWN:
            wipe(site, g)
        lay(site, g, laid)
        paint_sky(site, g)
        emit(site, f"ferme_{g['id']}", [f"forceload remove {area}" for area in held], DIM, size=1)


RULES = {
    "advance_time": "false",
    "advance_weather": "false",
    "spawn_mobs": "false",
    "fall_damage": "false",
    "respawn_radius": "0",
    "block_drops": "false",
    "show_advancement_messages": "false",
    "show_death_messages": "false",
    "random_tick_speed": "0",
    "locator_bar": "false",
    "tnt_explodes": "false",
    "spawn_wandering_traders": "false",
    "spawn_phantoms": "false",
    "fire_spread_radius_around_player": "0",
}
ARENA_RULES = {
    "max_block_modifications": "4000000",  # a sky is laid at once over a large box
    "immediate_respawn": "true",
    "natural_health_regeneration": "false",  # much too fast in a duel: the game gives it back slowly
    "mob_griefing": "false",
    "tnt_explodes": "true",  # to light the TNT of Rush; the game then does the explosion itself, or takes it away
    "limited_crafting": "true",  # no recipe is known but in The Towers: elsewhere metals buy things
}


def construire(site):
    """The order of the slices, and what ends the drawing."""
    fn, parts = site.fn, site.parts
    load = (
        [
            f"execute in {d} run gamerule {k} {v}"
            for d in ("minecraft:overworld", DIM)
            for k, v in RULES.items()
        ]
        + [f"execute in {DIM} run gamerule {k} {v}" for k, v in ARENA_RULES.items()]
        + [
            f"forceload add {' '.join(map(str, LAND))}"
        ]  # the lobby alone: each arena is loaded while it is drawn
    )
    load += [
        "time set 13000",
        f"execute in {DIM} run time set 13000",  # each dimension has its own clock
        "weather clear",
        "setworldspawn 0 101 9 180 0",
        "scoreboard players set #etape mj_n 0",
        "scoreboard players set #rate mj_n 0",
        f"schedule function {NS}:pose 100t",
    ]
    W(fn / "construire.mcfunction", "\n".join(load) + "\n")
    # One slice every few ticks: the game stops a chain at 65536 commands
    for i, (n, d) in enumerate(parts):
        W(fn / f"etape/{i}.mcfunction", f"execute in {d} run function {NS}:{n}\n")
    # The next slice is a number, and always the same planned function: a server stopped in the middle of a drawing
    # starts it again, and two drawings at once would let the first one unload what the second still has to lay
    W(
        fn / "pose.mcfunction",
        f"execute store result storage {NS}:pose a.n int 1 run scoreboard players get #etape mj_n\n"
        "scoreboard players add #etape mj_n 1\n"
        f"execute if score #etape mj_n matches ..{len(parts)} run schedule function {NS}:pose 3t\n"
        f"execute if score #etape mj_n matches {len(parts) + 1}.. run return run function {NS}:fini\n"
        f"function {NS}:etape/suite with storage {NS}:pose a\n",
    )
    W(fn / "etape/suite.mcfunction", f"$function {NS}:etape/$(n)\n")
    for name, best in (("records", "mj_record"), ("puits", "mj_record_puits")):
        W(
            fn / f"oublie_{name}.mcfunction",  # another course: the old times mean nothing
            f"scoreboard players reset * {best}\n"
            + "".join(
                f"scoreboard players reset #{g['id']}_record mj_n\n"
                + records.forget(NS, g["id"])
                + f"scoreboard players set #{g['id']}_oubli mj_n 1\n"  # its board goes when the arena wakes up
                for g in RACES
                if g.get("best", "mj_record") == best
            ),
        )
    W(
        fn / "fini.mcfunction",
        f"execute unless score #carte mj_n matches {site.COURSE}.. run function {NS}:oublie_records\n"
        f"execute unless score #carte mj_n matches {site.WELLS_MAP}.. run function {NS}:oublie_puits\n"
        + "".join(f"scoreboard players set #{g['id']}_dessin mj_n 1\n" for g in VAST)
        + f"scoreboard players set #carte mj_n {site.MAP}\nfunction {NS}:deco\nfunction {NS}:charge\n"
        f"execute if score #rate mj_n matches 1 run schedule clear {NS}:construire\n"  # not now: at the next start
        "execute if score #rate mj_n matches 1 run return run"
        " say MINIJEUX: il manque un morceau de carte, tout sera redessiné au prochain démarrage\n"
        "say MINIJEUX: carte construite\n",
    )
