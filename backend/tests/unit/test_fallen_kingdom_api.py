"""The game master's routes under /api/v1/servers/{id}/fk."""

import time

from fastapi.testclient import TestClient

from minecontrol.db.models import FkCombat, Server
from minecontrol.services.fk_commands import HUD
from support.fallen_kingdom import Game
from support.fallen_kingdom import game as game  # fixture
from support.plugins import _code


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


def test_the_game_master_can_play_in_a_team(client: TestClient, game: Game) -> None:
    server_id = game.server()
    response = client.put(_url(server_id, "/teams"), json=_teams("Alice", RED))
    assert response.status_code == 200, response.text
    assert response.json()["game_master"] == "Alice"
    assert "Alice" in response.json()["teams"][0]["players"]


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
    start = ["fk game start", "fk game start"]
    assert game.sent == ["<backup Avant la partie>", "forceload query", *start]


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
        {"tool": "line", "value": "ok", "line": 15},
        {"tool": "line", "value": "ok", "line": -1},
        {"tool": "line", "value": "/op Eve"},
        {"tool": "line", "value": "test", "color": "@a"},
        {"tool": "score", "command": "op Eve"},
    ]:
        assert client.post(path, json=payload).status_code == 422
    assert game.sent == []
    for payload, cmd in [
        (body, "/fk team chestsRoom spawn Rouge"),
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
    assert client.put(url + "/players", json={"expected_players": 8}).json()["border_side"] == 1200
    game.run(sid)
    assert (
        _code(client.put(url + "/arena", json={"world": "world", "arena": None}))
        == "server_running"
    )
    assert client.post(url + "/prepare").status_code == 200
    assert "worldborder center 1800 -700" in game.sent
    assert "worldborder set 1200" in game.sent


class Board:
    """The scoreboard of FallenKingdom 2.24.10, as its commands change it: lines
    are numbered from the bottom, and a number above the top adds lines."""

    def __init__(self, game: Game, limit: int) -> None:
        self.limit = limit
        self.title, self.lines = "[Fk]", [f"old {i}" for i in range(13)]
        self.errors: list[str] = []
        self.silent = False
        game.reply = self.reply

    def reply(self, command: str) -> str | None:
        assert command.startswith("fk scoreboard ")
        verb, _, rest = command.removeprefix("fk scoreboard ").partition(" ")
        if verb == "reset":
            if self.silent:
                return None
            self.title, self.lines = "[Fk]", [f"default {i}" for i in range(13)]
            return "[12:00:00] [Server thread/INFO]: Le scoreboard a été réinitialisé !"
        if verb == "setName":
            self.title = rest
            if len(rest) >= 32:
                self.errors.append(command)
            return None
        number, _, text = rest.partition(" ")
        at = len(self.lines) - int(number) - 1
        if verb == "removeLine":
            if not 0 <= at < len(self.lines):
                self.errors.append(command)
            else:
                del self.lines[at]
            return None
        assert verb == "setLine"
        if len(text) > self.limit:
            self.errors.append(command)
        elif at < 0:
            self.lines = [text, *[""] * (-at - 1), *self.lines]
        else:
            self.lines[at] = text
        return None


def _old(game: Game, sid: str) -> None:
    with game.database.session() as session:
        server = session.get(Server, sid)
        assert server is not None
        server.minecraft_version = "1.8.8"
        session.commit()


def test_scoreboard_model_replaces_the_whole_board(client: TestClient, game: Game) -> None:
    sid = game.server()
    _old(game, sid)
    board = Board(game, limit=32)
    tool = _url(sid, "/tools")
    assert _code(client.post(tool, json={"tool": "hud"})) == "server_not_running"
    game.run(sid)

    # Nobody needs to be online: the console does it.
    for _ in range(2):
        assert client.post(tool, json={"tool": "hud"}).status_code == 204
        assert board.errors == []
        assert board.title == "&6&lFALLEN KINGDOM"
        assert board.lines == HUD
    assert "Jour {D}" in board.lines[1] and "{END?}" in board.lines[-1]

    assert client.post(tool, json={"tool": "reset"}).status_code == 204
    assert board.lines[0] == "default 0"

    board.silent = True
    game.sent.clear()
    assert _code(client.post(tool, json={"tool": "hud"})) == "fk_scoreboard"
    assert game.sent == ["fk scoreboard reset"]


def test_scoreboard_lines_use_the_plugin_numbers(client: TestClient, game: Game) -> None:
    sid = game.server()
    game.run(sid)
    tool = _url(sid, "/tools")
    board = Board(game, limit=64)
    body = {"tool": "line", "line": 0, "value": "Bas"}
    assert client.post(tool, json=body).status_code == 204
    assert client.post(tool, json={**body, "line": 12, "value": "Haut"}).status_code == 204
    assert (board.lines[-1], board.lines[0], len(board.lines)) == ("&fBas", "&fHaut", 13)
    title = {"tool": "title", "color": "b"}
    assert client.post(tool, json={**title, "value": "Mon FK"}).status_code == 204
    assert board.title == "&bMon FK"
    assert _code(client.post(tool, json={**title, "value": "a" * 30})) == "fk_score_length"
    assert client.post(tool, json={**body, "value": "a" * 40}).status_code == 204
    _old(game, sid)
    board.limit = 32
    assert _code(client.post(tool, json={**body, "value": "a" * 29})) == "fk_score_length"
    assert client.post(tool, json={**body, "value": "a" * 28}).status_code == 204
    assert board.errors == []


def test_public_chat(client: TestClient, game: Game) -> None:
    sid = game.server()
    game.run(sid)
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
