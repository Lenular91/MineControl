"""The windows of Hide and Seek: the objects one can turn into, and the sounds one can make."""

from rendu.pieces import image



def windows(g, make, suffix, sounds):
    """name -> window (rendu/menus.py). suffix: of what each map has for itself; sounds: the same everywhere."""
    out = {}
    for file, title, lore, order, found, extra in (
        (
            "deguise" + suffix,
            "Choisis ton objet",
            "Clique pour te déguiser",
            "mj_choix",
            [(block.split("[")[0], name.split(" ", 1)[1].capitalize()) for block, name in g["props"]],
            {"sound": "UI_BUTTON_CLICK"},
        ),
        # no click on top of the sound itself; the same sounds everywhere
        (
            "bruit",
            "Fais du bruit",
            "Clique pour te faire entendre",
            "mj_son",
            [s[:2] for s in sounds],
            {},
        ),
    ):
        rows = 2 + -(-len(found) // 9)  # whole rows of nine between a heading and some flowers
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
        w = make(file, title, rows)
        w.banner({**g, "id": g.get("of", g["id"])}, g["name"], sub=title)
        w.heading(0, "Ton déguisement" if extra else "Attire le chercheur", f"{len(found)} choix")
        w.cells([divmod(9 + k, 9) for k in range(len(found))])
        w.adopt(it)
        x, y, wide, high = w.rect((rows - 1, 0, 9, 1))
        w.drawn(("i_fleurs", lambda: image("icones/fleurs")), x, y, wide, high)
        out[f"mj_{file}"] = w.content()
    return out
