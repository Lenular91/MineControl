"""The scores of the Fallen Kingdom games, over HTTP (ADR 0068)."""

import pytest
from fastapi.testclient import TestClient

from support.fallen_kingdom import Game
from support.fallen_kingdom import game as game  # fixture
from support.fk_reports import die, finished, playing, ready, stopped
from support.fk_reports import distinct_moments as distinct_moments  # fixture
from support.plugins import _code


def test_the_running_and_the_finished_games(client: TestClient, game: Game) -> None:
    sid, plugin = playing(game, blue="CAPTURED")
    url = f"/api/v1/servers/{sid}/fk/reports"
    running = client.get(url).json()
    assert running["reports"] == []
    assert running["current"]["day"] == 3
    assert running["current"]["saved_at"] is not None
    assert running["current"]["standing"] == "Rouge"
    assert running["current"]["teams"] == [
        {
            "name": "Rouge",
            "color": "#ff5555",
            "captured": False,
            "players": [
                {"name": "Alice", "kills": 4, "deaths": 0},
                {"name": "Bob", "kills": 0, "deaths": 0},
            ],
        },
        {
            "name": "Bleu",
            "color": "#5555ff",
            "captured": True,
            "players": [{"name": "Carol", "kills": 0, "deaths": 4}],
        },
    ]
    assert client.post(f"/api/v1/servers/{sid}/fk/game/stop").status_code == 200
    ended = client.get(url).json()
    assert ended["current"] is None
    (report,) = ended["reports"]
    assert (report["winner"], report["standing"], report["day"]) == (None, "Rouge", 3)
    assert report["teams"] == running["current"]["teams"]
    assert plugin.running is False


def test_a_game_the_plugin_did_not_save(client: TestClient, game: Game) -> None:
    sid, _ = ready(game)
    url = f"/api/v1/servers/{sid}/fk"
    started = client.post(f"{url}/game/start").json()["live"]
    assert (started["phase"], started["autosave"]) == ("starting", True)
    die(game, sid, "Carol was slain by Bob")
    current = client.get(f"{url}/reports").json()["current"]
    assert (current["saved_at"], current["day"], current["standing"]) == (None, None, None)
    assert [team["captured"] for team in current["teams"]] == [None, None]
    assert client.post(f"{url}/game/stop").json()["live"]["autosave"] is False
    (report,) = client.get(f"{url}/reports").json()["reports"]
    assert report["teams"] == current["teams"]


def test_the_winner_the_announcement_and_the_removal(client: TestClient, game: Game) -> None:
    sid, report_id = finished(game)
    url = f"/api/v1/servers/{sid}/fk/reports"
    chosen = client.put(f"{url}/{report_id}/winner", json={"winner": "Bleu"})
    assert chosen.status_code == 200
    assert chosen.json()["reports"][0]["winner"] == "Bleu"
    assert client.post(f"{url}/{report_id}/announce").status_code == 204
    assert len(game.sent) == 3
    assert client.delete(f"{url}/{report_id}").status_code == 204
    assert client.get(url).json() == {"current": None, "reports": []}
    gone = client.delete(f"{url}/{report_id}")
    assert (gone.status_code, _code(gone)) == (404, "fk_report_missing")


def test_a_server_stopped_during_its_game(client: TestClient, game: Game) -> None:
    sid, _ = playing(game)
    url = f"/api/v1/servers/{sid}/fk/reports"
    refused = client.post(url)
    assert (refused.status_code, _code(refused)) == (409, "server_running")
    stopped(game, sid)
    assert len(client.post(url).json()["reports"]) == 1


@pytest.mark.parametrize(
    "body", [{}, {"winner": 3}, {"winner": "Bleu", "more": 1}, {"winner": "x" * 33}]
)
def test_an_invalid_winner_is_refused(
    client: TestClient, game: Game, body: dict[str, object]
) -> None:
    sid, report_id = finished(game)
    url = f"/api/v1/servers/{sid}/fk/reports/{report_id}/winner"
    assert client.put(url, json=body).status_code == 422


def test_a_team_of_another_game_cannot_win(client: TestClient, game: Game) -> None:
    sid, report_id = finished(game)
    answer = client.put(
        f"/api/v1/servers/{sid}/fk/reports/{report_id}/winner", json={"winner": "Vert"}
    )
    assert (answer.status_code, _code(answer)) == (422, "fk_report_team")


def test_only_for_fallen_kingdom_servers(client: TestClient, game: Game) -> None:
    classic = game.server(combat=None)
    answer = client.get(f"/api/v1/servers/{classic}/fk/reports")
    assert (answer.status_code, _code(answer)) == (404, "not_fallen_kingdom")
