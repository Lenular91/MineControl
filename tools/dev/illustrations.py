"""Puts the illustrations that a person generated where the windows of Hanami read them (docs/MENUS-HANAMI.md, part 3).

    PY tools/dev/illustrations.py [jeu_hanako ...] [--from FOLDER] [--dry]

Without a name: all that is in the folder. Each picture is cut, reduced, limited in colours and written, then a sheet « avant / nouveau » shows
where each crop was taken. --dry only writes that sheet. A name nobody knows or a picture of a wrong shape is refused, and the others go on.

Names: jeu_<game>, categorie_<family>, fenetre_<window>, carte_<game>_<n>, or planche_<...> for a sheet of six (SHEETS).
One source gives both the banner and the large picture of a game. Where each one is taken is in tools/minigames/images/cadrages.json, kept by git:

    "jeu_hanako": {"banniere": [x, y, width], "carte": [x, y, width]}        in points of a source of 1536 by 1024
    "planche_cartes_1": {"cases": [[x, y, width, height], ...]}              when the bands between the pictures are not found

The height follows from the width. What is not said there is taken as in FRAMES. The sources are heavy and stay out of git; what is made of them does not.
"""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/minigames")]
sys.dont_write_bytecode = True

from jeux.liste import FAMILIES, GAMES  # noqa: E402
from moteur.arenes import CHOICES, DUELS, HALLS, MAPPED  # noqa: E402

PICTURES, OF_GAMES = ROOT / "tools/minigames/images", ROOT / "tools/minigames/jeux"
WORK = ROOT / "dist/outils-session/illustrations"
SETTINGS = PICTURES / "cadrages.json"
SOURCE = 1536, 1024
SAFE = (600, 330, 1350, 690)  # of a source: where its subject is seen everywhere
SAFE_CARD = (330, 330, 1000, 690)  # of a thumbnail, whose right corner at the top holds the number of players
BANNER, ART, FADE = (344, 46), 152, 56  # the picture takes the right of a banner, and comes out of the dark on its left
SIZES = {"banniere": (ART, 46), "carte": (168, 78), "miniature": (96, 40)}
COLOURS = {"banniere": 200, "carte": 160, "miniature": 128}
FRAMES = {"banniere": (230, 330, 1190), "carte": (256, 222, 1240), "miniature": (170, 260, 1200)}  # x, y, width in the source
OTHERS = ["profil", "succes", "recompenses", "fondateur", "hasard", "joueurs"]  # windows that are about no game
CARDS = ["jump_1 jump_2 jump_3 hide_seek_1 hide_seek_2 hide_seek_3", " ".join(f"dropper_{n}" for n in range(1, 7)), " ".join(f"bateaux_{n}" for n in range(1, 7))]
SHEETS = {f"planche_cartes_{k}": [f"carte_{one}" for one in names.split()] for k, names in enumerate(CARDS, 1)}


class Refused(Exception):
    """What the person who made the picture has to change."""


def targets(name):
    """What a source gives: use -> file."""
    kind, _, rest = name.partition("_")
    games = {g["id"]: g for g in GAMES}
    if kind == "jeu" and rest in games:
        folder = OF_GAMES / rest / "images"
        alone = games[rest] not in DUELS + MAPPED  # only the window of a game with one map has a large picture
        return {"banniere": folder / "banniere.png"} | ({"carte": folder / "carte.png"} if alone else {})
    if (kind == "categorie" and rest in FAMILIES) or (kind == "fenetre" and rest in OTHERS):
        return {"banniere": PICTURES / "bannieres" / f"{name if kind == 'categorie' else rest}.png"}
    game, _, number = rest.rpartition("_")
    if kind == "carte" and game in games and games[game] in CHOICES and number.isdigit() and 1 <= int(number) <= len(HALLS(games[game])):
        return {"miniature": OF_GAMES / game / "images" / f"carte_{number}.png"}
    raise Refused("personne ne connaît ce nom")


def opened(file):
    """A source, brought to the size that the settings speak of."""
    with Image.open(file) as im:
        im = im.convert("RGB")
    wide, high = im.size
    if wide < 1200 or abs(wide / high - SOURCE[0] / SOURCE[1]) > 0.02:
        raise Refused(f"elle fait {wide} x {high}, il faut 1536 x 1024")
    return im if im.size == SOURCE else im.resize(SOURCE, Image.LANCZOS)


# ---------------------------------------------------------------------- a sheet of six
def band(levels, near, reach):
    """(first, last) of the darkest band of a line of levels close to a place, or None: a generator never draws them where it was told."""
    low, high = near - reach, near + reach
    dark = min(levels[low:high]) + 12
    if dark > 60:
        return None
    runs, start = [], None
    for k in range(low, high + 1):
        if k < high and levels[k] <= dark:
            start = k if start is None else start
        elif start is not None:
            runs.append((start, k - 1))
            start = None
    found = max(runs, key=lambda run: run[1] - run[0])
    return found if found[1] - found[0] >= 3 else None


def cells(im, settings):
    """The six pictures of a sheet, in two columns and three rows, without what parts them."""
    if "cases" in settings:
        boxes = [(x, y, x + w, y + h) for x, y, w, h in settings["cases"]]
        if len(boxes) != 6:
            raise Refused("cadrages.json doit donner six cases")
        return [im.crop(box) for box in boxes]
    grey, (wide, high) = im.convert("L"), im.size
    # the lightest points of each column and row: a band is dark on its whole length, a night sky is not
    lines = lambda size, one: [sorted(one(k).tobytes())[-max(1, size // 20)] for k in range(size)]
    columns = lines(wide, lambda x: grey.crop((x, 0, x + 1, high)))
    rows = lines(high, lambda y: grey.crop((0, y, wide, y + 1)))
    across, down = band(columns, wide // 2, wide // 10), [band(rows, high * k // 3, high // 12) for k in (1, 2)]
    if not across or not all(down):
        raise Refused("les bandes noires entre les images ne se voient pas : donne les six « cases » dans cadrages.json")
    edge = 4  # a band is never straight to the point
    xs = [(edge, across[0] - edge), (across[1] + 1 + edge, wide - edge)]
    ys = [(edge, down[0][0] - edge), (down[0][1] + 1 + edge, down[1][0] - edge), (down[1][1] + 1 + edge, high - edge)]
    return [im.crop((x1, y1, x2, y2)) for y1, y2 in ys for x1, x2 in xs]


# ---------------------------------------------------------------------- one picture
def frame(use, settings, size, whole):
    """(x, y, x, y) of what is taken of a source. whole: the largest part of it in its middle, for the cell of a sheet."""
    w, h = SIZES[use]
    if use in settings:
        x, y, wide = settings[use]
    elif whole:
        wide = min(size[0], size[1] * w / h)
        x, y = (size[0] - wide) / 2, (size[1] - wide * h / w) / 2
    else:
        x, y, wide = FRAMES[use]
    box = tuple(round(v) for v in (x, y, x + wide, y + wide * h / w))
    if box[0] < 0 or box[1] < 0 or box[2] > size[0] or box[3] > size[1] or wide < 2 * w:
        raise Refused(f"le cadrage « {use} » {box} sort de l'image, qui fait {size[0]} x {size[1]}")
    return box


def limited(im, use):
    return im.quantize(COLOURS[use], kmeans=2, dither=0).convert("RGB")


def made(source, box, use):
    """The picture of the game: small, sharp, with few colours."""
    small = source.crop(box).resize(SIZES[use], Image.LANCZOS).filter(ImageFilter.UnsharpMask(0.8, 60, 2))
    if use != "banniere":
        return limited(small, use)
    with Image.open(PICTURES / "atelier/fond.png") as ground, Image.open(PICTURES / "atelier/coins.png") as corners:
        out, over = ground.convert("RGB"), corners.convert("RGBA")
    mask = Image.new("L", small.size, 255)
    for x in range(FADE):
        t = x / FADE
        mask.paste(round(255 * t * t * (3 - 2 * t)), (x, 0, x + 1, small.height))
    out.paste(small, (BANNER[0] - ART, 0), mask)
    out.paste(over, (0, 0), over)
    return limited(out, use)


# ---------------------------------------------------------------------- what the person looks at
def shown(name, source, results, safe):
    """The source with its crops, then each picture before and after, three times as large as its points."""
    left = source.copy()
    draw = ImageDraw.Draw(left)
    if safe:
        draw.rectangle(safe, outline=(120, 255, 140), width=5)
    for colour, (_, box, _, _) in zip(((255, 214, 92), (126, 220, 255)), results):
        draw.rectangle(box, outline=colour, width=5)
    left.thumbnail((620, 620))
    wide, high = 660 + 3 * 344, max(left.height + 50, 40 + sum(2 * 3 * im.height + 60 for *_, im in results))
    out = Image.new("RGB", (wide, high), (24, 17, 38))
    write = ImageDraw.Draw(out).text
    write((10, 8), f"{name}   vert : zone du sujet, jaune : premier cadrage, bleu : second", (255, 255, 255))
    out.paste(left, (10, 30))
    y = 30
    for use, _, before, after in results:
        for word, im in (("avant", before), ("nouveau", after)):
            write((650, y - 14), f"{use}, {word}", (255, 158, 207))
            if im:
                out.paste(im.resize((3 * im.width, 3 * im.height), Image.NEAREST), (650, y))
                if use == "miniature":  # where the number of players stands
                    ImageDraw.Draw(out).rectangle((650 + 3 * (im.width - 24), y, 650 + 3 * im.width, y + 3 * 22), outline=(255, 90, 90), width=2)
            y += 3 * after.height + 20
    return out


def sources(name, file, settings, alone):
    """(name, picture, settings, whether it comes from a sheet) of each picture that a file holds. alone: the names of all the files:
    a picture made by itself is never replaced by the one of a sheet."""
    if name not in SHEETS:
        return [(name, opened(file), settings.get(name, {}), False)]
    return [(one, im, settings.get(one, {}), True) for one, im in zip(SHEETS[name], cells(opened(file), settings.get(name, {}))) if one not in alone]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--from", dest="folder", type=Path, default=WORK / "a-integrer")
    parser.add_argument("--to", type=Path, default=WORK / "apercu", help="where the sheets « avant / nouveau » go")
    parser.add_argument("--dry", action="store_true", help="only these sheets")
    args = parser.parse_args()
    settings = json.loads(SETTINGS.read_text("utf-8"))
    files = {file.stem: file for file in sorted(args.folder.glob("*.png"))}
    names, bad, grown = args.names or list(files), 0, 0
    if not names:
        print(f"Aucune image dans {args.folder}")
    args.to.mkdir(parents=True, exist_ok=True)
    for name in names:
        try:
            if name not in files:
                raise Refused("aucun fichier de ce nom")
            for one, source, mine, whole in sources(name, files[name], settings, files):
                results = []
                for use, target in targets(one).items():
                    box = frame(use, mine, source.size, whole)
                    before = Image.open(target).convert("RGB") if target.exists() else None
                    was, after = target.stat().st_size if target.exists() else 0, made(source, box, use)
                    results.append((use, box, before, after))
                    if not args.dry:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        after.save(target, optimize=True)
                        grown += target.stat().st_size - was
                safe = None if whole else SAFE_CARD if "miniature" in targets(one) else SAFE
                shown(one, source, results, safe).save(args.to / f"{one}.png")
                print(f"ok  {one}: {', '.join(targets(one))}")
        except (Refused, OSError) as error:
            bad += 1
            print(f"NON {name}: {error}")
    print(f"{grown / 1024:+.1f} Ko d'images. Aperçus : {args.to}")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
