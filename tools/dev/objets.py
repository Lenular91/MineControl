"""How the game draws the items that stand on the cards of the menus: written once in rendu/objets.json.

    objets.py <client.jar>      the jar of the client, of the version of the server

A card needs the item a little smaller than the game draws it. Its model is a child of the one of the game, whose own size must
be known; without our texture pack, the item is then an ordinary one. Nothing of the game is copied but these few numbers.
"""

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/minigames"))
sys.dont_write_bytecode = True

from jeux.liste import GAMES  # noqa: E402

FILE = ROOT / "tools/minigames/rendu/objets.json"
PLAIN = {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}


def main() -> None:
    jar = zipfile.ZipFile(sys.argv[1])
    read = lambda kind, name: json.loads(jar.read(f"assets/minecraft/{kind}/{name.removeprefix('minecraft:')}.json"))

    def shown(name):
        """The place of a model in a window: its own, else the one of its parent."""
        while not name.removeprefix("minecraft:").startswith("builtin/"):
            model = read("models", name)
            if "gui" in model.get("display", {}):
                return PLAIN | model["display"]["gui"]
            if "parent" not in model:
                break
            name = model["parent"]
        return PLAIN

    def models(what):
        if isinstance(what, dict):
            for key, value in what.items():
                if key in ("model", "base") and isinstance(value, str):
                    yield value
                else:
                    yield from models(value)
        elif isinstance(what, list):
            for one in what:
                yield from models(one)

    out = {}
    for item in sorted({g["icon"] for g in GAMES}):
        drawn = read("items", item)["model"]
        out[item] = {"model": drawn, "gui": {name: shown(name) for name in sorted(set(models(drawn)))}}
    rows = (f"{json.dumps(item)}: {json.dumps(told, separators=(',', ':'))}" for item, told in out.items())
    FILE.write_text("{\n" + ",\n".join(rows) + "\n}\n", "utf-8", newline="\n")
    print(len(out), "items")


if __name__ == "__main__":
    main()
