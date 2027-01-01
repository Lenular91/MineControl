"""The data pack itself, and the two worlds: the lobby and the arenas, with their skies."""

from jeux.liste import GAMES
from moteur import ciel
from moteur.arenes import DRAWN
from moteur.commun import NS, J, W
from moteur.plan import found

OVER = {g["id"]: g.get("sky") for g in DRAWN}  # the sky of each map


def monde(site):
    """Its name for the game, the second world and the skies."""
    pack = site.pack
    W(
        pack / "pack.mcmeta",
        J(
            {
                "pack": {
                    "description": "Lobby des mini-jeux (MineControl)",
                    "min_format": [101, 0],
                    "max_format": [101, 1],
                }
            }
        ),
    )

    # Second world, so that the hub plugin protects only the hub
    W(
        pack / f"data/{NS}/dimension/arenes.json",
        J(
            {
                "type": f"{NS}:arenes",
                "generator": {
                    "type": "minecraft:flat",
                    "settings": {
                        "biome": "minecraft:the_void",
                        "layers": [{"block": "minecraft:air", "height": 1}],
                        "structure_overrides": [],
                    },
                },
            }
        ),
    )
    W(pack / f"data/{NS}/dimension_type/arenes.json", J(ciel.dimension_type()))
    skies = dict(ciel.BIOMES)
    for g in GAMES:
        if "skies" in g:
            own = found(g["skies"]).BIOMES
            assert not own.keys() & skies.keys(), (g["id"], own.keys() & skies.keys())
            skies |= own
    for name in sorted({*filter(None, OVER.values()), *(b[4] for g in DRAWN for b in g.get("biomes", ()))}):
        W(pack / f"data/{NS}/worldgen/biome/{name}.json", J(skies[name]))
