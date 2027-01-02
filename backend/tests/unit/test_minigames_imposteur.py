"""The impostor: tasks on a flying ship, one player who pretends, votes and exile (ADR 0098)."""

import io
import json
import re
import zipfile

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _players_pack, _settings

GAME = "function/imposteur/"
TASKS = 16
SMALL: dict[str, str | int | None] = dict(
    zip("abcdefghijklmnopqrstuvwxyz", "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ", strict=True)  # noqa: RUF001
)
CHAINS = {"sceaux": 10, "recette": 4, "message": 4, "etoiles": 7, "code": 4}  # squares to press


def _function(name: str) -> str:
    return _data_pack()[f"{GAME}{name}.mcfunction"]


def _all() -> str:
    return "\n".join(text for name, text in _data_pack().items() if name.startswith(GAME))


def _guards(name: str, before: str) -> str:
    """What a function checks before a line."""
    lines = _function(name).splitlines()
    return "\n".join(lines[: next(k for k, line in enumerate(lines) if before in line)])


def _menu(name: str) -> dict[str, dict[str, object]]:
    menu: dict[str, dict[str, object]] = _settings(f"zMenu/inventories/{name}.yml")["items"]
    return menu


def _small(text: str) -> str:
    """Small capitals, as the titles are written."""
    return text.translate(str.maketrans(SMALL))


def _constant(path: str) -> str:
    """What the storage holds from the start."""
    head = f"data modify storage minijeux:imposteur {path} set value "
    (line,) = (li for li in _data_pack()["function/charge.mcfunction"].splitlines() if head in li)
    return line.removeprefix(head)


def test_the_game_is_there_from_four_players() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "imposteur")
    assert (game.name, game.min_players) == ("L'imposteur", 4)
    draw = _function("tirage").splitlines()
    visit = next(k for k, line in enumerate(draw) if "imposteur/visites" in line)
    assert any("matches ..3 run scoreboard players set #imposteur_seul mj_n 1" in li for li in draw)
    assert "run return run" in draw[visit]
    assert min(k for k, line in enumerate(draw) if "imposteur/designe" in line) > visit
    assert "matches 4.. run return run function minijeux:imposteur/reprise" in _function("rejoint")


def test_a_second_impostor_from_eight_players() -> None:
    lines = [line for line in _function("tirage").splitlines() if "imposteur/designe" in line]
    assert len(lines) == 2
    assert lines[1].startswith("execute if score #n mj_n matches 8.. run ")


def test_five_tasks_each_and_never_twice_the_same() -> None:
    draw = _function("taches")
    assert draw.count("function minijeux:imposteur/pioche_longue\n") == 1
    assert draw.count("function minijeux:imposteur/pioche_courte\n") == 3
    common = [line for line in draw.splitlines() if "imposteur_commune" in line]
    assert len(common) == 2  # the same one for everybody
    for kind in ("longue", "courte"):
        lines = _function(f"pioche_{kind}").splitlines()
        first, last = map(int, re.findall(r"random value (\d+)\.\.(\d+)", lines[0])[0])
        for k, line in enumerate(lines[1:-1], first):
            assert f"matches {k} unless entity @s[tag=mj_im_t{k}] run return run tag @s add" in line
        assert len(lines) == last - first + 3
        assert lines[-1] == f"function minijeux:imposteur/pioche_{kind}"  # another draw


def test_every_task_is_on_the_list_and_can_be_finished() -> None:
    given = _all()
    direct = {int(n) for n in re.findall(r"set #tache mj_n (\d+)", given)}
    opened = {int(n) for n in re.findall(r"set @s mj_im_ouvre ([1-9]\d*)", given)}
    assert direct | (opened - {17, 18}) == set(range(1, TASKS + 1))  # 17, 18: the repairs
    written = _function("liste")
    for k in range(1, TASKS + 1):
        assert f"@s[tag=mj_im_t{k}" in written
        assert f"@s[tag=mj_im_d{k}]" in written


@pytest.mark.parametrize("game", CHAINS)
def test_each_step_of_a_window_has_its_answer(game: str) -> None:
    answers = json.loads(_constant(f"suites.{game}"))
    shown = json.loads(_constant(f"vues.{game}"))
    assert len(answers) == len(shown) == 4
    for right, views in zip(answers, shown, strict=True):
        assert len(right) == len(views) == CHAINS[game]
        for view in views:
            assert all(":" in part for part in view.split(" "))  # no space in what is shown
    menus = [f"mj_im_{game}_{v}" for v in range(4)] if game == "etoiles" else [f"mj_im_{game}"]
    for v, menu in enumerate(menus):
        sent = {int(n) - 300 for n in re.findall(r"mj_im_choix set (\d+)", str(_menu(menu)))}
        wanted = answers if game != "etoiles" else [answers[v]]
        assert {n for right in wanted for n in right} <= sent


def test_what_the_impostor_does_is_never_counted() -> None:
    before = _guards("avance", "imposteur/reussi")
    assert "if entity @s[tag=mj_im_imposteur] run return run" in before
    assert "mj_im_fait" not in _function("semblant")
    assert "tag=!mj_im_imposteur" in _function("compte")


def test_what_proves_an_innocent_is_never_shown_for_the_impostor() -> None:
    (halo,) = (li for li in _function("passe_examen").splitlines() if "imposteur/halo" in li)
    (fall,) = (li for li in _function("tient_7").splitlines() if "imposteur/largue" in li)
    assert "unless entity @s[tag=mj_im_imposteur]" in halo
    assert "unless entity @s[tag=mj_im_imposteur]" in fall
    assert "if entity @s[tag=mj_im_imposteur] run return run" in _guards(
        "clic_tir", "imposteur/fusee"
    )


def test_only_an_impostor_still_there_strikes() -> None:
    before = _guards("frappe", "imposteur/lame")
    assert "unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return 0" in before
    assert "if score @s mj_im_cd matches 1.. run return 0" in before
    assert "#imposteur_e mj_n matches 1 run return 0" in before  # never during a meeting
    assert "unless entity @s[tag=mj_im_vivant,tag=!mj_im_imposteur] run return 0" in _guards(
        "tue", "imposteur/corps"
    )


@pytest.mark.parametrize("item", ["lame_ombre", "esprit", "carte"])
def test_nobody_else_sees_what_one_holds(item: str) -> None:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        model = json.loads(pack.read(f"assets/minijeux/items/{item}.json"))["model"]
    assert model["property"] == "minecraft:display_context"
    assert model["fallback"] == {"type": "minecraft:empty"}
    shown = {place for case in model["cases"] for place in case["when"]}
    assert shown == {"gui", "firstperson_righthand", "firstperson_lefthand"}


def test_a_vote_needs_a_clear_majority() -> None:
    lines = _function("fin_3").splitlines()
    sent = next(k for k, line in enumerate(lines) if "imposteur/choisi" in line)
    before = [line for line in lines[:sent] if "imposteur/personne" in line]
    assert [line.split(" run ")[0] for line in before] == [
        "execute if score #max mj_n matches 0",  # nobody voted
        "execute if score #ex mj_n matches 2..",  # as many voices
        "execute if score #bl mj_n >= #max mj_n",  # blank
    ]


def test_a_vote_stays_secret_until_the_end() -> None:
    told = [line for line in _function("vote").splitlines() if "tellraw" in line]
    assert told
    assert not any("mj_im_la" in line for line in told)
    assert "vote contre" in _function("voix").replace("a voté contre", "vote contre")


def test_the_dead_neither_vote_nor_ring() -> None:
    assert "unless entity @s[tag=mj_im_vivant] run return 0" in _guards("vote", "mj_im_vise = #o")
    lines = _function("trie").splitlines()
    for name in ("signale", "cloche", "clic_main_1", "clic_code_2", "clic_lumieres", "clic_appel"):
        (line,) = (line for line in lines if line.endswith(f"imposteur/{name}"))
        assert "as @a[tag=mj_im_moi,tag=mj_im_vivant]" in line


def test_the_bell_rests_between_two_meetings() -> None:
    assert "if score #imposteur_gong mj_n matches 1.. run return run" in _guards(
        "cloche", "imposteur/reunion"
    )
    for name in ("tirage", "reprend"):
        assert "scoreboard players set #imposteur_gong mj_n" in _function(name)
    assert "scoreboard players remove #imposteur_gong mj_n 1" in _function("joue")


def test_a_meeting_ends_every_sabotage() -> None:
    assert "function minijeux:imposteur/calme" in _function("reunion")
    calm = _function("calme")
    for what in ("eclaire", "clair", "fin_crise", "portes_fin"):
        assert f"function minijeux:imposteur/{what}" in calm


def test_one_sabotage_at_a_time() -> None:
    (go,) = (li for li in _function("sabotage").splitlines() if "imposteur/declenche" in li)
    for what in ("crise", "noir", "brouille", "sab"):
        assert f"if score #imposteur_{what} mj_n matches 0" in go
    assert "tag=mj_im_vivant,tag=mj_im_imposteur] run return 0" in _guards(
        "sabotage", "imposteur/declenche"
    )


@pytest.mark.parametrize("parts", [("clic_main_1", "m"), ("code_bon", "k")])
def test_the_ship_is_saved_by_both_places(parts: tuple[str, str]) -> None:
    name, key = parts
    (saved,) = (li for li in _function(name).splitlines() if "imposteur/sauve" in li)
    assert f"#imposteur_{key}1 mj_n matches 1" in saved
    assert f"#imposteur_{key}2 mj_n matches 1" in saved
    assert "imposteur/gagne_crise" in _function("crise_tic")  # or lost


def test_a_door_never_closes_on_somebody() -> None:
    pack = _data_pack()
    names = [n for n in pack if re.search(r"imposteur/ferme_\w+\.", n)]
    assert len(names) == 14  # every room but the bridge
    for name in names:
        shut = [li for li in pack[name].splitlines() if " fill " in li]
        clear = [
            li for li in pack[name.replace("ferme_", "rouvre_")].splitlines() if " fill " in li
        ]
        assert len(shut) == len(clear) >= 2
        for close, opened in zip(shut, clear, strict=True):
            box = re.search(
                r"unless entity @a\[x=(\S+?),y=(\S+?),z=(\S+?),dx=(\d+),dy=2,dz=(\d+)\]"
                r" run fill (\S+ \S+ \S+ \S+ \S+ \S+) (\w+) replace air",
                close,
            )
            assert box
            x, y, z, dx, dz = (int(v) for v in box.groups()[:5])
            x1, y1, z1, x2, y2, z2 = (int(v) for v in box[6].split())
            assert (x1, z1, x2, z2) == (x, z, x + dx, z + dz)
            assert y <= y1 <= y2 <= y + 2
            assert f"fill {box[6]} air replace {box[7]}" in opened


def test_the_passages_are_for_the_impostor() -> None:
    way = _function("paravent").splitlines()
    assert "unless entity @s[tag=mj_im_imposteur] run return run" in way[0]
    ends = [line for line in _function("traverse").splitlines() if " run tp @s " in line]
    assert len(ends) == 24  # twelve screens, there and back
    assert len({line.split(" tp @s ")[1] for line in ends}) == 24


def test_who_looks_through_a_mirror_can_be_struck() -> None:
    assert "imposteur/dedouble" in _function("clic_camera")
    assert "tag=mj_im_double" in _function("lame")
    for name in ("reunion", "fin", "brouille"):
        assert "imposteur/rentre" in _function(name)
    assert "tag @s remove mj_pv_attend" in _function("sort")


def test_the_game_is_judged_once() -> None:
    assert _function("juge").startswith(
        "execute unless score #imposteur_p mj_n matches 2 run return 0"
    )
    assert _function("fin").count("function minijeux:phase/imposteur_3") == 1


def test_no_blow_goes_through_a_wall() -> None:
    pack = _data_pack()
    stop = set(json.loads(pack["tags/block/mur_navire.json"])["values"])
    for block in ("red_terracotta", "white_terracotta", "glass", "barrier", "smooth_quartz"):
        assert f"minecraft:{block}" in stop
    # a left click on what one uses only counts if the arena lets one hit what is not a player
    options = _settings("ArenaSpleef/arenas/imposteur.yml")["phases"]["ingame"]["options"]
    assert "damage-entities{option=always}" in options
    assert "damage-players{option=always}" not in options


def test_a_window_only_opens_through_a_macro() -> None:
    """The game reads its functions before zMenu brings its command: only a macro waits."""
    for name, text in _data_pack().items():
        for line in text.splitlines() if name.endswith(".mcfunction") else ():
            assert "zmenu " not in line or line.startswith("$"), f"{name}: {line}"


def test_an_empty_ship_has_no_furniture() -> None:
    wait = _function("attente_sec").splitlines()
    assert "unless entity @a[tag=mj_imposteur] run return run function" in wait[0]
    clear = _function(wait[0].rsplit("imposteur/", 1)[1])
    assert "#imposteur_meuble mj_n 0" in clear
    assert "mj_im_ent" in clear


def test_each_colour_has_its_own_list() -> None:
    load = _data_pack()["function/charge.mcfunction"]
    sides = re.findall(r"setdisplay sidebar\.team\.(\w+) mj_im_l(\d+)", _function("montre_liste"))
    assert len({side for side, _ in sides}) == len({n for _, n in sides}) == 12
    for side, k in sides:
        assert f"team modify mj_im_{k} color {side}\n" in load


def test_a_list_is_only_on_screen_during_the_game() -> None:
    """A list shows to every team of its colour: the founder's in the lobby, or a BedWars side."""
    shows = re.compile(r"setdisplay sidebar\S* mj_")
    assert [name for name, text in _data_pack().items() if shows.search(text)] == [
        f"{GAME}montre_liste.mcfunction"
    ]
    for line in _function("montre_liste").splitlines():
        assert line.startswith(
            "execute if score @s mj_im_id matches "
        )  # only the kimonos somebody wears
    enters = _function("entre")
    assert enters.index("imposteur/taches") < enters.index(
        "imposteur/montre_liste"
    )  # written first
    hides = _function("cache_listes")
    assert (
        len(re.findall(r"^scoreboard objectives setdisplay sidebar\.team\.\w+$", hides, re.M)) == 12
    )
    for name in ("pret", "fin", "demeuble"):
        assert "function minijeux:imposteur/cache_listes" in _function(name)
    load = _data_pack()["function/charge.mcfunction"]  # what the version before left on the screens
    assert "function minijeux:imposteur/cache_listes" in load


def test_every_picture_of_the_windows_is_in_the_pack() -> None:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        there = set(pack.namelist())
    models = set(re.findall(r"minijeux:(im/[a-z_0-9]+)\\?\"", _all()))
    assert len(models) > 60
    for model in models:
        assert f"assets/minijeux/items/{model}.json" in there
    for name in ("sceaux", "vote", "carte", "sabotage", "kimonos"):
        for item in _menu(f"mj_im_{name}").values():
            shown = str(item["item"].get("item-model", ""))  # type: ignore[attr-defined]
            if shown.startswith("minijeux:im/") and "%" not in shown:
                assert f"assets/minijeux/items/{shown.removeprefix('minijeux:')}.json" in there


def test_each_window_says_what_to_do() -> None:
    told = {
        "fils": "relie les couleurs",
        "sceaux": "presse de 1 à 10",
        "recette": "suis la recette",
        "message": "copie le modèle",
        "code": "tape le code",
        "talismans": "allume les talismans",
        "lumieres": "lève tous les leviers",
    }
    for name, text in told.items():
        title = str(_settings(f"zMenu/inventories/mj_im_{name}.yml")["name"])
        # drawn on the banner; the same words are the title of who has no pack
        assert title.endswith(f":'{text[0].upper()}{text[1:]}'/>"), name
    lore = " ".join(_menu("mj_im_talismans")["case_0"]["item"]["lore"])  # type: ignore[index]
    assert "éteint" in lore
