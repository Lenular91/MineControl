"""One picture of every window of the impostor, with its items in place, to look at them without the game.

    backend/.venv/Scripts/python -X utf8 tools/dev/sheets.py windows.png
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "minigames"))

from jeux.imposteur import epreuves  # noqa: E402
from PIL import Image  # noqa: E402

WIDE, HIGH, ROW = 372, 480, 4


def main(out: str) -> None:
    drawn = []

    def frame(sheet, draw, title, tone):
        drawn.append((sheet, draw(title)))
        return "x</font></white>y"

    menus, icons = epreuves.windows(frame, "#ff7a7a", "masque"), epreuves.icons()
    page = Image.new("RGB", (ROW * WIDE, -(-len(drawn) // ROW) * HIGH), (20, 20, 20))
    for n, (name, picture) in enumerate(drawn):
        picture = picture.convert("RGBA")
        for item in (menus.get("mj_" + name) or {}).get("items", {}).values():
            if "view-requirement" in item and name != "im_feuilles":
                continue  # only shown to some players
            model = re.sub(r"%zmenu_argument_\w+%", str(n % 2), item["item"].get("item-model", "").replace("minijeux:im/", ""))
            if model in icons:
                picture.alpha_composite(icons[model].convert("RGBA"), (8 + 18 * (item["slot"] % 9), 18 + 18 * (item["slot"] // 9)))
        picture = picture.resize((picture.width * 2, picture.height * 2), 0)
        page.paste(picture, ((n % ROW) * WIDE, (n // ROW) * HIGH), picture)
        print(n, name)
    page.save(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__))
