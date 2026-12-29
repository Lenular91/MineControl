"""The impostor: the tasks done in a window. Each one is a chain of pages with a single right square.

The page is counted by the rules (imposteur.py), never by the window: a click only sends its number.
"""

import random

import fenetres

ROWS, VARIANTS = 5, 3
WRONG = 399  # what a wrong square sends; the right one of page p sends 300 + p
FOOD = [
    ("SALMON", "Saumon"),
    ("EGG", "Œuf"),
    ("CARROT", "Carotte"),
    ("BEETROOT", "Radis"),
    ("SWEET_BERRIES", "Baies"),
    ("BROWN_MUSHROOM", "Champignon"),
    ("DRIED_KELP", "Algue"),
    ("HONEY_BOTTLE", "Miel"),
    ("PUMPKIN", "Potiron"),
    ("BAMBOO", "Pousse de bambou"),
    ("WHEAT", "Riz"),
    ("POTATO", "Patate douce"),
]


def seen(material, name, lines=(), amount=1):
    item = {
        "material": material,
        "name": f"<white><b>{name}</b>",
        "lore": [f"<gray>{line}" for line in lines],
    }
    return item | ({"amount": amount} if amount > 1 else {})


def recipe(rnd):
    """Four ingredients to add in the order written on top."""
    foods = rnd.sample(FOOD, len(FOOD))
    spots = rnd.sample([(r, c) for r in (2, 3, 4) for c in range(1, 8)], len(FOOD))
    order = rnd.sample(foods, 4)
    for p in range(4):
        page = {}
        for k, (material, name) in enumerate(order):
            done = k < p
            page[0, 1 + 2 * k] = (
                seen(
                    "LIME_DYE" if done else material,
                    name,
                    ["Déjà dans la marmite" if done else f"Ingrédient {k + 1}"],
                ),
                None,
            )
        for (material, name), at in zip(foods, spots):
            page[at] = (seen(material, name, ["Clique pour l'ajouter"]), (material, name) == order[p])
        yield page


def scrolls(rnd):
    """Eight scrolls to pick up from the first to the last."""
    spots = rnd.sample([(r, c) for r in range(ROWS) for c in range(9)], 8)
    for p in range(8):
        yield {
            at: (seen("PAPER", f"Rouleau {k + 1}", ["Range-les dans l'ordre"], k + 1), k == p)
            for k, at in enumerate(spots)
            if k >= p
        }


def stars(rnd):
    """The star that shines, among the clouds."""
    for _ in range(7):
        spots = rnd.sample([(r, c) for r in range(ROWS) for c in range(9)], 9)
        yield {
            at: (seen("GRAY_DYE", "Nuage") if k else seen("NETHER_STAR", "Étoile", ["Relie-la vite"]), not k)
            for k, at in enumerate(spots)
        }


def strokes(rnd):
    """A sign to draw again, stroke by stroke."""
    cells = rnd.sample([(r, c) for r in (1, 2, 3) for c in (1, 2, 3)], 6)
    for p in range(6):
        page = {
            at: (seen("INK_SAC", f"Trait {k + 1}", ["Le modèle"], k + 1), None) for k, at in enumerate(cells)
        }
        for r in (1, 2, 3):
            for c in (1, 2, 3):
                done = (r, c) in cells[:p]
                page[r, c + 4] = (
                    (seen("INK_SAC", "Tracé"), None)
                    if done
                    else (seen("PAPER", "Case vide", ["Trace dans l'ordre du modèle"]), (r, c) == cells[p])
                )
        yield page


# name: title, pages, how many
GAMES = {
    "recette": ("suis la recette", recipe, 4),
    "rouleaux": ("range les rouleaux", scrolls, 8),
    "etoiles": ("relie les étoiles", stars, 7),
    "calligraphie": ("reproduis le signe", strokes, 6),
}


def pages(name, variant):
    return list(GAMES[name][1](random.Random(f"{name}{variant}")))


def windows(frame, hexa, icon):
    """name of the window -> its content."""
    out = {}
    every = [(r, c) for r in range(ROWS) for c in range(9)]
    for name, (title, _, count) in GAMES.items():
        for v in range(1, VARIANTS + 1):
            found = pages(name, v)
            assert len(found) == count
            for p, page in enumerate(found, 1):
                assert sum(right is True for _, right in page.values()) == 1
                items = {}
                for (r, c), (item, right) in page.items():
                    button = {"slot": 9 * r + c, "item": item}
                    if right is not None:
                        button["actions"] = [
                            {
                                "type": "player_command",
                                "commands": [f"trigger mj_im_choix set {300 + p if right else WRONG}"],
                            }
                        ]
                    items[f"case_{r}_{c}"] = button
                draw = lambda text: fenetres.grid(text, ROWS, every, fenetres.rgb(hexa), icon)
                out[f"mj_im_{name}_{v}_{p}"] = {
                    "size": 9 * ROWS,
                    "name": frame("im_epreuve", draw, title, hexa),
                    "items": items,
                }
    return out
