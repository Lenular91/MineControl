"""The windows of Hide and Seek: the objects one can turn into, and the sounds one can make."""

from rendu import fenetres


def windows(g, titled, suffix, sounds):
    """name -> window (rendu/menus.py). suffix: of what each map has for itself; sounds: the same everywhere."""
    out = {}
    for file, title, lore, order, found, extra in (
        (
            "deguise" + suffix,
            "choisis ton objet",
            "Clique pour te déguiser",
            "mj_choix",
            [(block.split("[")[0], name.split(" ", 1)[1].capitalize()) for block, name in g["props"]],
            {"sound": "UI_BUTTON_CLICK"},
        ),
        # no click on top of the sound itself; the same sounds everywhere
        (
            "bruit",
            "fais du bruit",
            "Clique pour te faire entendre",
            "mj_son",
            [s[:2] for s in sounds],
            {},
        ),
    ):
        rows = 2 + -(-len(found) // 9)  # whole rows of nine under the moon, petals below
        it = {}
        for k, (icon, name) in enumerate(found, 1):
            it[f"objet_{k}"] = {
                "slot": 8 + k,
                "item": {
                    "material": icon.upper(),
                    "name": f"<{g['hexa']}><b>{name}</b>",
                    "flags": ["HIDE_ADDITIONAL_TOOLTIP"],  # how long the firework flies
                    "lore": ["", f"<gray>{lore}"],
                },
                **extra,
                "actions": [
                    {"type": "close"},
                    {"type": "player_command", "commands": [f"trigger {order} set {k}"]},
                ],
            }
        places = [divmod(9 + k, 9) for k in range(len(found))]
        draw = lambda text: fenetres.grid(text, rows, places, fenetres.rgb(g["hexa"]), g["pill"][0])
        same = f"objets_{len(found)}" if file != "bruit" else file  # one drawing for all the maps
        out[f"mj_{file}"] = {"size": 9 * rows, "name": titled(same, draw, title, g["hexa"]), "items": it}
    return out
