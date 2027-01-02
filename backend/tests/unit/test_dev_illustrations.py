"""tools/dev/illustrations.py: illustrations become the pictures of the windows."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "tools/dev/illustrations.py"
SIX = [(200, 40, 40), (40, 180, 60), (50, 70, 210), (210, 190, 50), (190, 60, 190), (60, 190, 200)]


def _ask(code: str, *args: str) -> str:
    """Runs a few lines with the tool: its modules are not those of MineControl."""
    made = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-X",
            "utf8",
            "-c",
            f"import json, sys, illustrations as i\n{code}",
            *args,
        ],
        cwd=TOOL.parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert made.returncode == 0, made.stderr[-900:]
    return made.stdout.strip()


def _sheet(
    file: Path, across: int = 768, down: tuple[int, int] = (341, 683), band: int = 9
) -> None:
    """Six plain pictures under a night sky, parted where the generator felt like it."""
    im = Image.new("RGB", (1536, 1024), (2, 2, 4))
    draw = ImageDraw.Draw(im)
    xs = [(0, across - band), (across + band, 1536)]
    ys = [(0, down[0] - band), (down[0] + band, down[1] - band), (down[1] + band, 1024)]
    for colour, (y1, y2, x1, x2) in zip(SIX, [(*y, *x) for y in ys for x in xs], strict=True):
        draw.rectangle((x1, y1, x2 - 1, y2 - 1), fill=(22, 16, 40))  # dark, as most of the scenes
        draw.rectangle((x1 + 150, y1 + 20, x2 - 150, y2 - 20), fill=colour)
    im.save(file)


CELLS = """
im = i.opened(sys.argv[1])
found = i.cells(im, json.loads(sys.argv[2]))
print(json.dumps([[one.size, one.getpixel((one.width // 2, one.height // 2))] for one in found]))
"""


@pytest.mark.parametrize(
    ("across", "down"), [(768, (341, 683)), (731, (318, 712)), (812, (380, 668))]
)
def test_a_sheet_is_cut_where_its_bands_really_are(
    tmp_path: Path, across: int, down: tuple[int, int]
) -> None:
    _sheet(tmp_path / "s.png", across, down)
    found = json.loads(_ask(CELLS, str(tmp_path / "s.png"), "{}"))
    assert [tuple(colour) for _, colour in found] == SIX
    wide = {size[0] for size, _ in found[::2]}
    assert wide == {across - 9 - 8}  # nothing of the band, nothing lost but its edge


def test_a_sheet_without_bands_asks_for_its_cells(tmp_path: Path) -> None:
    Image.new("RGB", (1536, 1024), (120, 90, 160)).save(tmp_path / "s.png")
    refused = (
        f"try:\n {CELLS.strip().replace(chr(10), chr(10) + ' ')}\nexcept i.Refused as e: print(e)"
    )
    assert "cadrages.json" in _ask(refused, str(tmp_path / "s.png"), "{}")
    by_hand = {"cases": [[700 * (k % 2), 300 * (k // 2), 600, 280] for k in range(6)]}
    found = json.loads(_ask(CELLS, str(tmp_path / "s.png"), json.dumps(by_hand)))
    assert {tuple(size) for size, _ in found} == {(600, 280)}


def test_each_picture_has_the_size_its_window_reads() -> None:
    """And the subject stays whole in each of them, clear of the number of players."""
    asked = json.loads(
        _ask(
            "from PIL import Image\n"
            "im = Image.new('RGB', i.SOURCE, (30, 60, 90))\n"
            "print(json.dumps({use: [i.made(im, i.frame(use, {}, im.size, False), use).size,"
            " i.frame(use, {}, im.size, False)] for use in i.SIZES}"
            " | {'safe': i.SAFE, 'card': i.SAFE_CARD}))"
        )
    )
    assert asked["banniere"][0] == [344, 46]
    assert asked["carte"][0] == [168, 78]
    assert asked["miniature"][0] == [96, 40]
    for use in ("banniere", "carte", "miniature"):
        x1, y1, x2, y2 = asked[use][1]
        left, top, right, bottom = asked["card" if use == "miniature" else "safe"]
        assert x1 <= left and y1 <= top and x2 >= right and y2 >= bottom, use
    x1, y1, x2, _ = asked["miniature"][1]
    assert (asked["card"][2] - x1) / (x2 - x1) <= 72 / 96  # the number takes the last 24 points


def test_the_settings_move_one_picture_without_the_other() -> None:
    moved = "{'banniere': [100, 200, 1000]}"
    asked = json.loads(
        _ask(
            f"print(json.dumps([i.frame(use, {moved}, i.SOURCE, False)"
            " for use in ('banniere', 'carte')] + [i.frame('carte', {}, i.SOURCE, False)]))"
        )
    )
    assert asked[0][:3] == [100, 200, 1100]
    assert asked[1] == asked[2]


def test_names_lead_to_the_folder_of_their_game() -> None:
    """Only the window of a game with one map has a large picture; a mistake is never guessed."""
    asked = json.loads(
        _ask(
            "def ask(name):\n"
            "    try: return [f.relative_to(i.ROOT).as_posix() for f in i.targets(name).values()]\n"
            "    except i.Refused: return None\n"
            "print(json.dumps({n: ask(n) for n in sys.argv[1:]}))",
            *["jeu_hanako", "jeu_hikabrain", "categorie_duel", "carte_bateaux_2", "fenetre_profil"],
            *["jeu_rien", "carte_bateaux_7", "carte_hanako_1", "../jeu_hanako", "categorie_rien"],
        )
    )
    games = "tools/minigames/jeux"
    assert asked["jeu_hanako"] == [f"{games}/hanako/images/{n}.png" for n in ("banniere", "carte")]
    assert asked["jeu_hikabrain"] == [f"{games}/hikabrain/images/banniere.png"]
    assert asked["categorie_duel"] == ["tools/minigames/images/bannieres/categorie_duel.png"]
    assert asked["carte_bateaux_2"] == [f"{games}/bateaux/images/carte_2.png"]
    assert asked["fenetre_profil"] == ["tools/minigames/images/bannieres/profil.png"]
    for wrong in (
        "jeu_rien",
        "carte_bateaux_7",
        "carte_hanako_1",
        "../jeu_hanako",
        "categorie_rien",
    ):
        assert asked[wrong] is None, wrong


def test_an_icon_loses_its_green_and_keeps_its_colours(tmp_path: Path) -> None:
    """Turquoise is no green; nothing of the ground stays around the object."""
    im = Image.new("RGB", (1024, 1024), (0, 255, 0))
    draw = ImageDraw.Draw(im)
    draw.rectangle((300, 200, 700, 800), fill=(30, 20, 40))
    draw.rectangle((340, 240, 660, 760), fill=(20, 190, 180))
    im.save(tmp_path / "icone_hanako.png")
    Image.new("RGB", (1024, 1024), (90, 20, 40)).save(tmp_path / "plein.png")
    asked = json.loads(
        _ask(
            "one = i.icon(sys.argv[1])\n"
            "try: i.icon(sys.argv[2])\n"
            "except i.Refused as e: why = str(e)\n"
            "print(json.dumps([one.size, one.getpixel((one.width // 2, 20)),"
            " [p for p in one.get_flattened_data()"
            " if p[3] and p[1] > 1.3 * max(p[0], p[2])], why]))",
            str(tmp_path / "icone_hanako.png"),
            str(tmp_path / "plein.png"),
        )
    )
    size, middle, green, why = asked
    assert size == [29, 44]
    assert middle[3] == 255 and abs(middle[1] - 190) < 12 and abs(middle[2] - 180) < 12
    assert green == []
    assert "#00ff00" in why


def test_a_dark_picture_is_made_lighter_without_losing_its_lights() -> None:
    dark, mid, light = json.loads(
        _ask(
            "from PIL import Image\n"
            "one = lambda v: i.lighter(Image.new('RGB', (1, 1), (v,) * 3), 1.35)\n"
            "print(json.dumps([one(v).getpixel((0, 0))[0] for v in (40, 120, 255)]))"
        )
    )
    assert dark > 50 and mid > 130 and light == 255


def test_a_picture_made_alone_is_not_replaced_by_its_sheet(tmp_path: Path) -> None:
    _sheet(tmp_path / "planche_cartes_3.png")
    found = json.loads(
        _ask(
            "from pathlib import Path\n"
            "file = Path(sys.argv[1])\n"
            "print(json.dumps([one for one, *_ in"
            " i.sources(file.stem, file, {}, {file.stem, 'carte_bateaux_2'})]))",
            str(tmp_path / "planche_cartes_3.png"),
        )
    )
    assert found == [f"carte_bateaux_{n}" for n in (1, 3, 4, 5, 6)]


def test_a_wrong_picture_is_refused_and_the_others_go_on(tmp_path: Path) -> None:
    Image.new("RGB", (1024, 1024)).save(tmp_path / "jeu_hanako.png")
    Image.new("RGB", (1536, 1024), (80, 60, 120)).save(tmp_path / "jeu_spleef.png")
    Image.new("RGB", (1536, 1024)).save(tmp_path / "photo.png")
    places = ["--from", str(tmp_path), "--to", str(tmp_path / "apercu")]
    made = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", str(TOOL), "--dry", *places],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert made.returncode == 1
    assert "NON jeu_hanako: elle fait 1024 x 1024" in made.stdout
    assert "ok  jeu_spleef" in made.stdout and "NON photo" in made.stdout
    assert [file.name for file in (tmp_path / "apercu").iterdir()] == ["jeu_spleef.png"]
