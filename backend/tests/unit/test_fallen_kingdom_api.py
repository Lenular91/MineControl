"""The game master's routes under /api/v1/servers/{id}/fk."""

import re
import time
from collections.abc import Mapping

from fastapi.testclient import TestClient
from test_fallen_kingdom import Game
from test_fallen_kingdom import game as game  # fixture
from test_plugins import _code

from minecontrol.db.models import FkCombat, Server


def _url(server_id: str, path: str = "") -> str:
    return f"/api/v1/servers/{server_id}/fk{path}"


def _teams(game_master: str | None, *teams: dict[str, object]) -> dict[str, object]:
    return {"game_master": game_master, "teams": list(teams)}


RED = {"name": "Rouge", "color": "rouge", "players": ["Alice"], "x": 390, "z": 0}


def test_fk_routes_404_on_classic_server(client: TestClient, game: Game) -> None:
    server_id = game.server(combat=None)

    for response in (
        client.get(_url(server_id)),
        client.post(_url(server_id, "/prepare")),
        client.put(_url(server_id, "/players"), json={"expected_players": 4}),
    ):
        assert (response.status_code, _code(response)) == (404, "not_fallen_kingdom")
    response = client.get(_url("0" * 32))
    assert (response.status_code, _code(response)) == (404, "server_not_found")


def test_view(client: TestClient, game: Game) -> None:
    server_id = game.server(players=10, combat=FkCombat.LEGACY)

    body = client.get(_url(server_id)).json()

    assert (body["combat"], body["expected_players"], body["border_side"]) == ("legacy", 10, 1300)
    assert [split["label"] for split in body["splits"]][:3] == ["5v5", "4v3v3", "3v3v2v2"]
    assert body["splits"][0]["even"] is True
    assert body["live"]["phase"] == "unknown"
    assert body["colors"][:2] == ["rouge", "bleu"]
    assert {spec["name"] for spec in body["rule_specs"]} >= {"pvpCap", "dayDuration"}
    assert (body["has_pregame_backup"], body["launching"]) == (False, False)


def test_invalid_names_rejected_422(client: TestClient, game: Game) -> None:
    server_id = game.server()
    game.run(server_id)
    cases = [
        (_teams("Mai tre", RED), "invalid_player_name"),
        (_teams(None, {**RED, "name": "Rouge;op"}), "invalid_team_name"),
        (_teams(None, {**RED, "players": ["Al/ice"]}), "invalid_player_name"),
        (_teams(None, {**RED, "players": ["Alice\nop Eve"]}), "invalid_player_name"),
        (_teams(None, {**RED, "color": "red"}), "invalid_team_color"),
        (_teams(None, {**RED, "block": "stone; op Eve"}), "invalid_wall_block"),
        (_teams(None, {**RED, "radius": 2}), "invalid_base_radius"),
        (_teams(None, RED, {**RED, "players": []}), "duplicate_team"),
        (_teams(None, RED, {**RED, "name": "Bleu"}), "duplicate_player"),
        (_teams("Alice", RED), "game_master_in_team"),
    ]
    for body, code in cases:
        response = client.put(_url(server_id, "/teams"), json=body)
        assert (response.status_code, _code(response)) == (422, code), body

    rules = client.put(_url(server_id, "/rules"), json={"rules": {"pvpCap; op": 1}})
    assert (rules.status_code, _code(rules)) == (422, "invalid_rule")
    response = client.post(_url(server_id, "/bases/Rouge;op/go"))
    assert response.status_code == 422
    assert game.sent == []
    assert game.row(server_id).teams == []


def test_expected_players_change_anytime(client: TestClient, game: Game) -> None:
    server_id = game.server(players=10)
    client.post(_url(server_id, "/teams/split"), json={"sizes": [5, 5]})
    blue_moved = {"name": "Bleu", "color": "bleu", "players": [], "x": -100, "z": 50}
    body = client.put(_url(server_id, "/teams"), json=_teams(None, RED, blue_moved)).json()
    assert body["border_side"] == 1300

    response = client.put(_url(server_id, "/players"), json={"expected_players": 16})

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["expected_players"], body["border_side"]) == (16, 1900)
    assert body["splits"][0]["label"] == "8v8"
    red, blue = body["teams"]
    assert (red["x"], red["z"], red["manual"]) == (570, 0, False)
    assert (blue["x"], blue["z"], blue["manual"]) == (-100, 50, True)
    with game.database.session() as session:
        server = session.get(Server, server_id)
        assert server is not None
        assert server.max_players == 16
    for wrong in (1, 41):
        response = client.put(_url(server_id, "/players"), json={"expected_players": wrong})
        assert response.status_code == 422


def test_expected_players_change_while_running(client: TestClient, game: Game) -> None:
    server_id = game.server(players=10)
    game.run(server_id)
    properties = game.servers_dir / server_id / "server.properties"
    properties.write_text("max-players=10\nmotd=FK\n", encoding="utf-8")

    response = client.put(_url(server_id, "/players"), json={"expected_players": 12})

    assert response.json()["splits"][0]["label"] == "6v6"
    assert "max-players=12" in properties.read_text(encoding="utf-8")
    assert game.sent == []  # applied at the next « Préparer » and start


def test_prepare_refused_when_stopped(client: TestClient, game: Game) -> None:
    server_id = game.server()

    response = client.post(_url(server_id, "/prepare"))

    assert (response.status_code, _code(response)) == (409, "server_not_running")
    assert game.sent == []


def test_prepare_steps(client: TestClient, game: Game) -> None:
    server_id = game.server()
    client.put(_url(server_id, "/teams"), json=_teams("Maitre", RED))
    game.run(server_id)

    steps = client.post(_url(server_id, "/prepare")).json()

    assert [step["label"] for step in steps] == [
        "Langue du plugin en français",
        "Bordure de 1300 blocs",
        "Maitre maître du jeu et opérateur",
        "Joueurs dans la whitelist",
        "Équipe Rouge",
    ]
    assert all(step["ok"] for step in steps)


def test_go_to_base(client: TestClient, game: Game) -> None:
    server_id = game.server()
    client.put(_url(server_id, "/teams"), json=_teams("Maitre", RED))
    game.run(server_id)

    offline = client.post(_url(server_id, "/bases/Rouge/go"))
    assert (offline.status_code, _code(offline)) == (409, "game_master_offline")
    game.online = ["Maitre"]
    missing = client.post(_url(server_id, "/bases/Vert/go"))
    assert (missing.status_code, _code(missing)) == (404, "fk_team_not_found")

    response = client.post(_url(server_id, "/bases/Rouge/go"))

    assert response.json() == {"command": "/fk team setBase Rouge 15"}
    assert game.sent[:3] == [
        "forceload add 390 0",
        "execute positioned 390 0 0 positioned over motion_blocking run tp Maitre ~ ~ ~",
        "forceload remove 390 0",
    ]


def test_game_actions(client: TestClient, game: Game) -> None:
    server_id = game.server()

    stopped = client.post(_url(server_id, "/game/start"))
    assert (stopped.status_code, _code(stopped)) == (409, "server_not_running")
    assert client.post(_url(server_id, "/game/explode")).status_code == 422
    game.run(server_id)
    assert client.post(_url(server_id, "/game/start")).status_code == 409
    client.put(
        _url(server_id, "/teams"),
        json=_teams("Maitre", RED, {**RED, "name": "Bleu", "x": -390, "players": ["Bob"]}),
    )
    body = client.post(_url(server_id, "/game/start")).json()

    assert body["has_pregame_backup"] is True
    assert game.sent == ["<backup Avant la partie>", "fk game start"]


def test_replay(client: TestClient, game: Game) -> None:
    server_id = game.server(name="Mon FK")
    no_backup = client.post(_url(server_id, "/replay"), json={"confirm": "Mon FK"})
    assert (no_backup.status_code, _code(no_backup)) == (409, "no_pregame_backup")
    game.run(server_id)
    client.put(
        _url(server_id, "/teams"),
        json=_teams("Maitre", RED, {**RED, "name": "Bleu", "x": -390, "players": ["Bob"]}),
    )
    client.post(_url(server_id, "/game/start"))
    game.statuses[server_id] = game.statuses[server_id].STOPPED

    wrong = client.post(_url(server_id, "/replay"), json={"confirm": "Autre"})
    assert (wrong.status_code, _code(wrong)) == (422, "confirmation_mismatch")
    assert game.backups.restored == []

    response = client.post(_url(server_id, "/replay"), json={"confirm": "mon fk"})

    assert response.status_code == 200, response.text
    assert game.backups.restored == [game.backups.made[-1]]


def test_rules_and_presets(client: TestClient, game: Game) -> None:
    server_id = game.server()

    body = client.put(_url(server_id, "/rules"), json={"rules": {"pvpCap": 4}}).json()
    assert (body["rules"], body["rules_pending"]) == ({"pvpCap": 4}, True)
    wrong = client.put(_url(server_id, "/rules"), json={"rules": {"pvpCap": 0}})
    assert (wrong.status_code, _code(wrong)) == (422, "invalid_rule_value")

    body = client.post(_url(server_id, "/rules/preset"), json={"preset": "classique"}).json()

    assert body["rules"]["pvpCap"] == 2
    assert body["rules"]["dayDuration"] == 20
    assert client.post(_url(server_id, "/rules/preset"), json={"preset": "x"}).status_code == 422


def test_split_and_shuffle_errors(client: TestClient, game: Game) -> None:
    server_id = game.server()

    shuffle = client.post(_url(server_id, "/teams/shuffle"))
    assert (shuffle.status_code, _code(shuffle)) == (409, "no_teams")
    assert client.post(_url(server_id, "/teams/split"), json={"sizes": [10]}).status_code == 422

    body = client.post(_url(server_id, "/teams/split"), json={"sizes": [4, 3, 3]}).json()

    assert [(t["name"], t["color"]) for t in body["teams"]] == [
        ("Rouge", "rouge"),
        ("Bleu", "bleu"),
        ("Vert", "vert"),
    ]


def test_invalid_layout_keeps_saved_teams(client: TestClient, game: Game) -> None:
    sid = game.server()
    for x, code in [(405, "fk_overlap"), (640, "fk_border")]:
        result = client.put(
            _url(sid, "/teams"),
            json=_teams(None, RED, {**RED, "name": "Bleu", "players": [], "x": x}),
        )
        assert (result.status_code, _code(result)) == (422, code)
    assert game.row(sid).teams == []
    assert client.post(_url(sid, "/teams/split"), json={"sizes": [7, 3]}).status_code == 422
    assert client.put(_url(sid, "/rules"), json={"rules": {"creeperTnt": 2}}).status_code == 422


def test_in_game_links_have_fixed_commands_and_online_recipient(
    client: TestClient, game: Game
) -> None:
    import json

    sid = game.server()
    client.put(_url(sid, "/teams"), json=_teams("Maitre", RED))
    path = _url(sid, "/tools")
    body = {"tool": "crystal", "value": "Rouge"}
    assert client.post(path, json=body).status_code == 409
    game.run(sid)
    assert _code(client.post(path, json=body)) == "game_master_offline"
    game.online = ["Maitre"]
    for payload in [
        {"tool": "stop"},
        {"tool": "title", "value": "a\nop Eve"},
        {"tool": "deny", "value": "stone;stop"},
        {"tool": "line", "value": "ok", "line": 16},
        {"tool": "line", "value": "/op Eve"},
        {"tool": "line", "value": "test", "color": "@a"},
        {"tool": "score", "command": "op Eve"},
    ]:
        assert client.post(path, json=payload).status_code == 422
    assert game.sent == []
    for payload, cmd in [
        (body, "/fk team chestsRoom spawn Rouge"),
        ({"tool": "title", "value": "Mon FK", "color": "b"}, "/fk scoreboard setName &bMon FK"),
        # Lines are shown 1 to 15; the plugin numbers them 0 to 14.
        ({"tool": "line", "line": 5, "value": "Equipe"}, "/fk scoreboard setLine 4 &fEquipe"),
        ({"tool": "line", "line": 1, "value": "Haut"}, "/fk scoreboard setLine 0 &fHaut"),
        ({"tool": "line", "line": 15, "value": "Bas"}, "/fk scoreboard setLine 14 &fBas"),
        ({"tool": "starter"}, "/fk game starterInv save"),
        ({"tool": "chests"}, "/fk team chestsRoom enabled true"),
        ({"tool": "allow", "value": "torch"}, "/fk rules allowBlock torch"),
        ({"tool": "prefix", "value": "!"}, "/fk rules globalChatPrefix !"),
    ]:
        result = client.post(path, json=payload)
        assert result.status_code == 204, result.text
        assert game.sent[-1].startswith("tellraw Maitre ")
        link = json.loads(game.sent[-1].split(" ", 2)[2])[2]
        assert link["clickEvent"]["value"] == link["click_event"]["command"] == cmd


def test_imported_map_centres_and_capacity(client: TestClient, game: Game) -> None:
    sid = game.server(players=6)
    url = _url(sid)
    game.service.split(sid, [3, 3])
    area = {"x": 1800, "z": -700, "side": 1200, "capacity": 2}
    assert (
        _code(client.put(url + "/arena", json={"world": "other", "arena": area})) == "world_changed"
    )
    response = client.put(url + "/arena", json={"world": "world", "arena": area})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["capacities"] == {"world": 2}
    assert body["arena"] == area
    assert len(body["splits"]) == 1
    assert _code(client.post(url + "/teams/split", json={"sizes": [2, 2, 2]})) == "fk_capacity"
    assert _code(client.get(url + "/spot")) == "fk_centres"
    red, blue = body["teams"]
    assert (red["x"], red["z"]) == (2160, -700)
    assert (
        _code(client.put(url + "/teams", json=_teams(None, {**red, "block": "stone"}, blue)))
        == "fk_wall"
    )
    assert (
        _code(client.put(url + "/teams", json=_teams(None, {**red, "x": 2400}, blue)))
        == "fk_border"
    )
    plan = [{**t, "manual": True} for t in [red, blue]]
    assert client.put(url + "/teams", json=_teams(None, *plan)).status_code == 200
    assert client.get(url + "/spot").json() == {
        "x": 1800,
        "z": -700,
        "nearest": 360,
        "farthest": 360,
    }
    assert client.put(url + "/players", json={"expected_players": 8}).json()["border_side"] == 1200
    game.run(sid)
    assert (
        _code(client.put(url + "/arena", json={"world": "world", "arena": None}))
        == "server_running"
    )
    assert client.post(url + "/prepare").status_code == 200
    assert "worldborder center 1800 -700" in game.sent
    assert "worldborder set 1200" in game.sent


def test_private_hud_and_public_chat(client: TestClient, game: Game) -> None:
    sid = game.server()
    client.put(_url(sid, "/teams"), json=_teams("Maitre", RED))
    game.run(sid)
    tool = _url(sid, "/tools")
    assert _code(client.post(tool, json={"tool": "hud"})) == "game_master_offline"
    game.online = ["Maitre"]
    assert client.post(tool, json={"tool": "hud"}).status_code == 204
    assert len(game.sent) == 9
    assert all("Maitre" in s and "/fk scoreboard " in s and "@a" not in s for s in game.sent)
    assert "{D}" in game.sent[1] and "{END?}" in game.sent[-1]
    chat = _url(sid, "/chat")
    game.sent.clear()
    for msg in (" ", "hello\nop Eve", "/kill", '{"text":"hi"}', "a" * 181):
        assert client.post(chat, json={"text": msg}).status_code == 422
    assert not game.sent
    assert client.post(chat, json={"text": "À vos bases !", "tone": "aqua"}).status_code == 204
    assert game.sent[0].startswith("minecraft:tellraw @a ") and "À vos bases !" in game.sent[0]


def test_calendar_only_announces_observed_milestones(client: TestClient, game: Game) -> None:
    sid = game.server()
    game.service.set_rules(sid, {"pvpCap": 1, "netherCap": 2, "tntCap": 2, "endCap": 4})
    game.run(sid)
    game.save_file(sid, "BEFORE_STARTING", 0)
    assert client.put(_url(sid, "/automatic"), json={"enabled": True}).status_code == 204
    for moment, (phase, day) in enumerate(
        [
            ("BEFORE_STARTING", 0),
            ("STARTED", 1),
            ("PAUSE", 2),
            ("STARTED", 2),
            ("STARTED", 2),
            ("STARTED", 1),
            ("STARTED", 2),
        ]
    ):
        game.save_file(sid, phase, day)
        game.service.tick(sid, moment)
        if phase == "PAUSE":
            assert len(game.sent) == 1
    assert len(game.sent) == 2, game.sent
    assert "PvP" in game.sent[0]
    assert "Nether" in game.sent[1] and "assauts" in game.sent[1]
    game.run(sid)
    game.save_file(sid, "STARTED", 4)
    game.service.tick(sid, 10)
    assert not client.get(_url(sid)).json()["automatic"]
    assert len(game.sent) == 2


PRIZE = {
    "world": "world",
    "x": 0,
    "z": 0,
    "reveal": 2,
    "spawn": 5,
    "cooldown": 10,
    "message": {"text": "Coffre en approche !"},
    "rewards": [{"item": "diamond", "count": 2}, {"item": "ender_pearl", "count": 5}],
}


def test_prize_rejects_bad_commands_and_wrong_game(client: TestClient, game: Game) -> None:
    sid = game.server(players=6)
    game.service.split(sid, [3, 3])
    game.run(sid)
    url = _url(sid, "/prize")
    assert _code(client.post(url, json=PRIZE)) == "fk_phase"
    game.save_file(sid, "STARTED", 1)
    patch: Mapping[str, object]
    for patch in (
        {"spawn": -1},
        {"x": "0 run op Eve"},
        {"cooldown": 0},
        {"reveal": 20},
        {"y": -99},
        {"rewards": []},
        {"rewards": [{"item": "ender_pearl", "count": 17}]},
        {"rewards": [{"item": "command_block", "count": 1}]},
        {"message": {"text": "Eve\nstop"}},
        {"rewards": [{"item": "tnt", "count": 1, "nbt": "stop"}]},
    ):
        assert client.post(url, json={**PRIZE, **patch}).status_code == 422, patch
    for x in (270, 449, -1000):
        assert _code(client.post(url, json={**PRIZE, "x": x})) == "fk_prize_spot"
    assert _code(client.post(url, json={**PRIZE, "world": "other"})) == "world_changed"
    with game.database.session() as session:
        server = session.get(Server, sid)
        assert server
        server.minecraft_version = "1.8.8"
        session.commit()
    assert _code(client.post(url, json=PRIZE)) == "fk_drop_version"
    assert not game.sent


def test_prize_waits_for_marker_freezes_and_releases_once(client: TestClient, game: Game) -> None:
    sid = game.server(players=6)
    game.service.split(sid, [3, 3])
    game.run(sid)
    game.save_file(sid, "STARTED", 1)
    url = _url(sid, "/prize")
    assert client.post(url, json=PRIZE).status_code == 204
    assert _code(client.post(url, json=PRIZE)) == "fk_drop_active"
    start = time.monotonic()

    def tick(sec: int) -> str:
        game.service.tick(sid, start + sec)
        return str(client.get(_url(sid)).json()["prize"]["phase"])

    assert "Coordonnées dans 2 s" in game.sent[0]
    assert tick(3) == "scheduled"
    assert "X 0" in game.sent[-1]
    assert tick(6) == "locating"
    summon = next(cmd for cmd in game.sent if "summon" in cmd)
    assert "if loaded" in summon and "positioned over" in summon
    match = re.search("mcfk_[a-f0-9]{20}", summon)
    assert match
    token = match.group()
    game.tracker.line(sid, f'<Alice> data: ["{token}"]')
    assert tick(18) == "locating"
    game.tracker.line(sid, f'Item Display has the following entity data: ["{token}"]')
    assert tick(19) == "locked"
    game.save_file(sid, "PAUSE", 1)
    assert tick(27) == "locked"
    assert tick(300) == "locked"
    game.save_file(sid, "STARTED", 1)
    assert tick(301) == "locked"
    assert tick(310) == "locked"
    assert not any("setblock" in s or "diamond" in s for s in game.sent)
    assert tick(311) == "checking"
    assert tick(318) == "checking"
    assert not any("setblock" in s for s in game.sent)
    game.tracker.line(sid, f'Item Display has the following entity data: ["{token}"]')
    assert tick(319) == "sent"
    assert tick(320) == "sent"
    placements = [cmd for cmd in game.sent if "setblock" in cmd]
    assert len(placements) == 1
    assert 'id:"minecraft:diamond",count:2' in placements[0]
    assert token in placements[0] and placements[0].endswith(" keep")
    assert "unless block" in placements[0] and "store success" in placements[0]
    assert "minecraft:kill @e[type=minecraft:item_display,tag=" + token in game.sent[-1]


def test_prize_cancel_timeout_and_restart(client: TestClient, game: Game) -> None:
    sid = game.server(players=6)
    game.service.split(sid, [3, 3])
    game.run(sid)
    game.save_file(sid, "STARTED", 1)
    url = _url(sid, "/prize")
    for action in ("cancel", "timeout", "restart", "stop"):
        assert client.post(url, json={**PRIZE, "y": 88}).status_code == 204
        start = time.monotonic()
        game.service.tick(sid, start + 10)
        assert "positioned 0 88 0" in game.sent[-2]
        if action == "cancel":
            assert client.delete(url).status_code == 204
        elif action == "restart":
            game.run(sid)
        elif action == "stop":
            game.save_file(sid, "BEFORE_STARTING", 0)
        game.service.tick(sid, start + 500)
        status = client.get(_url(sid)).json()["prize"]
        if action == "restart":
            assert status is None
        else:
            assert status["phase"] == ("failed" if action == "timeout" else "cancelled")
    assert not any("setblock" in cmd for cmd in game.sent)


def test_tour_uses_only_exact_master_commands_and_stops(client: TestClient, game: Game) -> None:
    sid = game.server()
    url = _url(sid)
    blue = {"name": "Bleu", "color": "bleu", "players": ["Bob"], "x": -390, "z": 0}
    assert client.put(url + "/teams", json=_teams("Maitre", RED, blue)).status_code == 200
    game.run(sid)
    payload = {"world": "world"}
    assert _code(client.post(url + "/tour", json=payload)) == "game_master_offline"
    game.online = ["Maitre"]
    assert _code(client.post(url + "/tour", json={"world": "elsewhere"})) == "world_changed"
    line = "[12:30:45 INFO]: Maitre issued server command: /fk team setBase Rouge 15"
    game.tracker.line(sid, line)
    start = time.monotonic()
    response = client.post(url + "/tour", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["tour"] == {
        "team": "Rouge",
        "number": 1,
        "total": 2,
        "state": "visiting",
    }
    assert _code(client.post(url + "/tour", json=payload)) == "fk_tour_active"
    assert _code(client.post(url + "/game/start")) == "fk_tour_active"
    assert _code(client.post(url + "/prepare")) == "fk_tour_active"
    for other in (
        line.replace("Maitre", "Alice"),
        line.replace("15", "25"),
        line.replace("Maitre", "<Alice> Maitre"),
    ):
        game.tracker.line(sid, other)
        game.service.tick(sid, start + 1)
    assert len(game.sent) == 4
    game.tracker.line(sid, line)
    game.service.tick(sid, start + 2)
    game.service.tick(sid, start + 3)
    assert len(game.sent) == 8 and game.sent[4] == "forceload add -390 0"
    assert client.get(url).json()["tour"]["team"] == "Bleu"
    game.tracker.line(
        sid, line.replace(" INFO]", "] [Server thread/INFO]").replace("Rouge", "Bleu")
    )
    game.service.tick(sid, start + 4)
    assert client.get(url).json()["tour"]["state"] == "finished"
    assert client.delete(url + "/tour").status_code == 204
    assert client.get(url).json()["tour"] is None
    assert client.post(url + "/tour", json=payload).status_code == 200
    game.service.tick(sid, start + 130)
    assert client.get(url).json()["tour"]["state"] == "interrupted"
    assert len(game.sent) == 12
