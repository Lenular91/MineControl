"""Discord (ADR 0075): the server's state and the evening's results, through a webhook."""

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from minecontrol.db.database import Database
from minecontrol.db.models import (
    Difficulty,
    GameMode,
    InstallState,
    MinigameRound,
    Server,
    ServerSoftware,
)
from minecontrol.services.discord import DiscordClient, Webhook, parse_webhook
from minecontrol.services.discord_posts import DiscordPosts
from minecontrol.services.discord_texts import escape
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.remote import build_http_client

HOOK_ID = "123456789012345678"
TOKEN = "aB3-_" * 13 + "xyz"
LINK = f"https://discord.com/api/webhooks/{HOOK_ID}/{TOKEN}"
START = datetime(2026, 12, 27, 20, 0, tzinfo=UTC)


class FakeDiscord:
    """What Discord does with a webhook, seen from outside."""

    def __init__(self) -> None:
        self.messages: dict[str, dict[str, Any]] = {}
        self.requests: list[httpx2.Request] = []
        self.answer: Callable[[], httpx2.Response] | None = None  # instead of the normal one
        self.gone = False
        self._next = 1000

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.answer is not None:
            return self.answer()
        parts = request.url.path.split("/")
        assert parts[:4] == ["", "api", "v10", "webhooks"]
        if self.gone or parts[4:6] != [HOOK_ID, TOKEN]:
            return httpx2.Response(404, json={"message": "Unknown Webhook", "code": 10015})
        if len(parts) == 6 and request.method == "GET":
            return httpx2.Response(200, json={"id": HOOK_ID, "name": "Hanami", "token": TOKEN})
        if len(parts) == 6:
            assert request.method == "POST"
            assert request.url.params["wait"] == "true"
            self._next += 1
            self.messages[str(self._next)] = json.loads(request.content)
            return httpx2.Response(200, json={"id": str(self._next)})
        if parts[7] not in self.messages:
            return httpx2.Response(404, json={"message": "Unknown Message", "code": 10008})
        if request.method == "DELETE":
            del self.messages[parts[7]]
            return httpx2.Response(204)
        assert request.method == "PATCH"
        self.messages[parts[7]] = json.loads(request.content)
        return httpx2.Response(200, json={"id": parts[7]})

    @property
    def methods(self) -> list[str]:
        return [request.method for request in self.requests]

    def titled(self, words: str) -> list[dict[str, Any]]:
        embeds = [message["embeds"][0] for message in self.messages.values()]
        return [embed for embed in embeds if words in embed["title"]]


class FakeLifecycle:
    def __init__(self, board: "Board") -> None:
        self.board = board

    def status(self, _server_id: str) -> Any:
        process = None
        if self.board.status is not ServerStatus.STOPPED:
            process = SimpleNamespace(started_at=START, ready_at=self.board.ready_at)
        return SimpleNamespace(status=self.board.status, process=process)


class Board:
    """The real service and database, with a pretend server and Discord."""

    def __init__(self, client: TestClient) -> None:
        app: Any = client.app
        self.client = client
        self.database: Database = app.state.database
        app.state.discord.shutdown()  # its own thread would post by itself
        self.discord = FakeDiscord()
        self.status = ServerStatus.STOPPED
        self.ready_at: datetime | None = START
        self.online: list[str] | None = []
        self.games: list[str] = []
        self.now = START
        self.service = app.state.discord = DiscordPosts(
            self.database,
            DiscordClient(build_http_client(httpx2.MockTransport(self.discord))),
            lambda _session: FakeLifecycle(self),  # type: ignore[arg-type, return-value]
            lambda _server_id: self.online,
            lambda _server_id: self.games,
            now=lambda: self.now,
        )
        self.id = self.server()

    def server(self, *, minigames: bool = True, port: int = 25565, name: str = "HANAMI") -> str:
        with self.database.session() as session:
            server = Server(
                name=name,
                software=ServerSoftware.PAPER,
                minecraft_version="26.1.2",
                java_major=25,
                memory_min_mb=1024,
                memory_max_mb=2048,
                port=port,
                max_players=20,
                gamemode=GameMode.ADVENTURE,
                difficulty=Difficulty.PEACEFUL,
                minigames=minigames,
                install_state=InstallState.INSTALLED,
            )
            session.add(server)
            session.commit()
            return server.id

    def later(self, **time: float) -> None:
        """Time passes, then MineControl looks again."""
        self.now += timedelta(**time)
        self.service.tick()

    def open(self, *names: str) -> None:
        self.status, self.online = ServerStatus.RUNNING, list(names)

    def round(self, *names: str, game: str = "spleef") -> None:
        """``names`` in their order of arrival, at this very moment."""
        points = [3, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]
        with self.database.session() as session:
            session.add(
                MinigameRound(
                    server_id=self.id,
                    game=game,
                    ended_at=self.now,
                    results=[
                        {"name": name, "place": place, "points": points[place - 1]}
                        for place, name in enumerate(names, 1)
                    ],
                )
            )
            session.commit()

    def new_evening(self) -> None:
        with self.database.session() as session:
            server = session.get(Server, self.id)
            assert server is not None
            server.evening_started_at = self.now
            session.commit()

    def url(self, path: str = "", server_id: str | None = None) -> str:
        return f"/api/v1/servers/{server_id or self.id}/discord{path}"

    def get(self) -> dict[str, Any]:
        response = self.client.get(self.url())
        assert response.status_code == 200, response.text
        body: dict[str, Any] = response.json()
        return body

    def connect(self, *, state: bool = True, results: bool = True) -> None:
        response = self.client.put(self.url(), json={"url": LINK})
        assert response.status_code == 200, response.text
        response = self.client.patch(self.url(), json={"state": state, "results": results})
        assert response.status_code == 200, response.text

    def shown(self) -> dict[str, Any]:
        (embed,) = self.discord.titled("HANAMI")
        return embed

    def ranking(self) -> list[dict[str, Any]]:
        return self.discord.titled("Résultats")


@pytest.fixture
def board(client: TestClient) -> Board:
    return Board(client)


def _refusal(response: httpx2.Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


# ----------------------------------------------------------------------------- the link


@pytest.mark.parametrize(
    "link",
    [
        LINK,
        f"  {LINK}\n",
        LINK.replace("discord.com", "discordapp.com"),
        LINK.replace("discord.com", "ptb.discord.com"),
        LINK.replace("discord.com", "canary.discord.com"),
        LINK.replace("/api/", "/api/v10/"),
    ],
)
def test_a_link_copied_from_discord(link: str) -> None:
    assert parse_webhook(link) == Webhook(HOOK_ID, TOKEN)


@pytest.mark.parametrize(
    "link",
    [
        "",
        "https://discord.gg/abc",
        LINK.replace("https", "http"),
        LINK.replace("discord.com", "discord.com.example.org"),
        LINK.replace("discord.com", "example.org"),
        LINK.replace("https://", "https://me@"),
        LINK.replace("discord.com", "discord.com:8080"),
        LINK + "/slack",
        LINK + "?wait=true",
        LINK + "/../../x",
        f"https://discord.com/api/webhooks/{HOOK_ID}",
    ],
)
def test_any_other_link_is_refused(link: str) -> None:
    with pytest.raises(RuleViolationError) as refused:
        parse_webhook(link)
    assert refused.value.code == "discord_link_invalid"
    assert TOKEN not in str(refused.value)


def test_the_link_never_comes_back(board: Board, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    connected = board.client.put(board.url(), json={"url": LINK})
    assert connected.json()["name"] == "Hanami"
    board.service.tick()
    board.discord.answer = lambda: httpx2.Response(500, text=TOKEN)
    board.open("Ana")
    board.later(minutes=1)

    assert TOKEN not in connected.text
    assert TOKEN not in board.client.get(board.url()).text
    assert TOKEN not in repr(parse_webhook(LINK))
    assert "webhooks" in caplog.text  # the requests are logged...
    assert TOKEN not in caplog.text  # ...without their secret


def test_a_link_discord_does_not_know(board: Board) -> None:
    board.discord.gone = True
    response = board.client.put(board.url(), json={"url": LINK})
    assert _refusal(response) == (409, "discord_webhook_gone")
    assert board.get()["connected"] is False


def test_discord_cannot_be_reached(board: Board) -> None:
    def broken() -> httpx2.Response:
        raise httpx2.ConnectError("no network")

    board.discord.answer = broken
    response = board.client.put(board.url(), json={"url": LINK})
    assert _refusal(response) == (503, "discord_unreachable")


def test_a_wrong_link_is_refused_without_a_request(board: Board) -> None:
    response = board.client.put(board.url(), json={"url": "https://example.org/x"})
    assert _refusal(response) == (422, "discord_link_invalid")
    assert board.discord.requests == []


def test_no_redirect_is_followed(board: Board) -> None:
    board.discord.answer = lambda: httpx2.Response(302, headers={"Location": "https://example.org"})
    response = board.client.put(board.url(), json={"url": LINK})
    assert response.status_code == 409
    assert len(board.discord.requests) == 1


def test_nothing_is_sent_until_a_link_is_given(board: Board) -> None:
    board.open("Ana")
    board.later(minutes=1)
    assert board.discord.requests == []
    assert board.get() == {
        "connected": False,
        "name": None,
        "state": False,
        "results": False,
        "waiting_rounds": 0,
        "problem": None,
    }
    assert _refusal(board.client.patch(board.url(), json={"state": True, "results": True})) == (
        409,
        "discord_not_connected",
    )
    assert _refusal(board.client.get(board.url(server_id="0" * 32))) == (404, "server_not_found")


# ----------------------------------------------------------------------------- the state


def test_one_message_follows_the_server(board: Board) -> None:
    board.connect()
    board.service.tick()
    assert "Fermé" in board.shown()["description"]

    board.status, board.ready_at = ServerStatus.RUNNING, None
    board.later(minutes=1)
    assert "Démarrage" in board.shown()["description"]

    board.ready_at = START
    board.open("Ana", "Bob")
    board.games = ["BedWars"]
    board.later(minutes=1)
    text_shown = board.shown()["description"]
    assert "Ouvert" in text_shown
    assert f"<t:{int(START.timestamp())}:R>" in text_shown
    assert "2 joueurs sur 20" in text_shown.replace("*", "")
    assert "BedWars" in text_shown
    assert len(board.discord.messages) == 1  # the same message all along


def test_the_first_message_rings_nobody(board: Board) -> None:
    board.connect()
    board.service.tick()
    (message,) = board.discord.messages.values()
    assert message["flags"] == 1 << 12
    assert message["allowed_mentions"] == {"parse": []}


def test_nothing_is_sent_when_nothing_changes(board: Board) -> None:
    board.connect()
    board.open("Ana")
    board.service.tick()
    sent = len(board.discord.requests)
    for _ in range(5):
        board.later(minutes=1)
    assert len(board.discord.requests) == sent


def test_changes_close_together_are_sent_once(board: Board) -> None:
    board.connect()
    board.open("Ana")
    board.service.tick()
    sent = len(board.discord.requests)
    for names in (["Ana", "Bob"], ["Ana"], ["Ana", "Bob", "Cyd"]):
        board.online = names
        board.later(seconds=2)
    assert len(board.discord.requests) == sent
    board.later(seconds=30)
    assert len(board.discord.requests) == sent + 1
    assert "3 joueurs" in board.shown()["description"].replace("*", "")


def test_a_deleted_message_is_posted_again(board: Board) -> None:
    board.connect()
    board.service.tick()
    board.discord.messages.clear()
    board.open("Ana")
    board.later(minutes=1)
    assert "Ouvert" in board.shown()["description"]


def test_unknown_players_are_not_counted(board: Board) -> None:
    board.connect()
    board.status, board.online = ServerStatus.ORPHANED, None
    board.later(minutes=1)
    assert "joueur" not in board.shown()["description"]


def test_a_deleted_webhook_is_left_alone(board: Board) -> None:
    board.connect()
    board.service.tick()
    board.discord.gone = True
    board.open("Ana")
    board.later(minutes=1)
    assert board.get()["problem"] == "discord_webhook_gone"
    sent = len(board.discord.requests)
    board.online = []
    for _ in range(5):
        board.later(hours=1)
    assert len(board.discord.requests) == sent

    board.discord.gone = False
    board.connect()
    board.service.tick()
    assert board.get()["problem"] is None
    assert len(board.discord.titled("HANAMI")) >= 1


def test_discord_asks_to_wait(board: Board) -> None:
    board.connect()
    board.service.tick()
    board.discord.answer = lambda: httpx2.Response(429, json={"retry_after": 300.0, "code": 30046})
    board.open("Ana")
    board.later(minutes=1)
    sent = len(board.discord.requests)
    board.discord.answer = None
    board.later(minutes=4)
    assert len(board.discord.requests) == sent
    board.later(minutes=2)
    assert "Ouvert" in board.shown()["description"]


def test_a_network_failure_is_tried_again(board: Board) -> None:
    board.connect()
    board.discord.answer = lambda: httpx2.Response(502, text="<html>")
    board.service.tick()
    assert board.get()["problem"] == "discord_unreachable"
    board.discord.answer = None
    board.later(minutes=2)
    assert "Fermé" in board.shown()["description"]
    assert board.get()["problem"] is None


def test_the_state_is_taken_away_with_its_option(board: Board) -> None:
    board.connect()
    board.service.tick()
    response = board.client.patch(board.url(), json={"state": False, "results": True})
    assert response.json()["state"] is False
    assert board.discord.messages == {}
    board.later(minutes=1)
    assert board.discord.messages == {}


def test_disconnecting_takes_the_state_away(board: Board) -> None:
    board.connect()
    board.service.tick()
    assert board.client.delete(board.url()).json()["connected"] is False
    assert board.discord.messages == {}
    with board.database.session() as session:
        assert session.execute(text("SELECT count(*) FROM discord_webhooks")).scalar() == 0


def test_disconnecting_works_without_discord(board: Board) -> None:
    board.connect()
    board.service.tick()
    board.discord.answer = lambda: httpx2.Response(500)
    assert board.client.delete(board.url()).json()["connected"] is False


def test_names_are_not_read_as_markdown() -> None:
    assert escape("_Bob_") == "\\_Bob\\_"
    assert escape("<@123> **x**") == "\\<\\@123\\> \\*\\*x\\*\\*"


# ----------------------------------------------------------------------------- the results


def test_the_results_wait_until_everyone_has_left(board: Board) -> None:
    board.connect(state=False)
    board.open("Ana", "Bob", "Cyd")
    board.round("Ana", "Bob", "Cyd")
    board.round("Bob", "Ana", game="tnt_run")
    board.later(minutes=30)
    assert board.ranking() == []
    assert board.get()["waiting_rounds"] == 2

    board.online = []
    board.later(minutes=1)
    board.later(minutes=3)
    assert board.ranking() == []
    board.later(minutes=3)
    (embed,) = board.ranking()
    assert embed["description"].splitlines() == [
        "🥇 **Ana** 5 points",
        "🥇 **Bob** 5 points",
        "🥉 **Cyd** 1 point",
    ]
    assert "TNT Run" in json.dumps(embed, ensure_ascii=False)
    assert "Spleef" in json.dumps(embed, ensure_ascii=False)
    assert "HANAMI" in embed["footer"]["text"]
    assert board.get()["waiting_rounds"] == 0

    board.later(hours=1)
    assert len(board.ranking()) == 1  # only once


def test_an_evening_that_goes_on_keeps_its_message(board: Board) -> None:
    board.connect(state=False)
    board.open()
    board.round("Ana", "Bob")
    board.later(minutes=1)
    board.later(minutes=6)
    assert "3 points" in board.ranking()[0]["description"]
    board.round("Ana", "Bob")
    board.later(minutes=1)
    board.later(minutes=6)
    (embed,) = board.ranking()
    assert "6 points" in embed["description"]


def test_the_next_day_is_another_evening(board: Board) -> None:
    board.connect(state=False)
    board.open()
    board.round("Ana", "Bob")
    board.later(minutes=1)
    board.later(minutes=6)
    board.now += timedelta(days=1)
    board.round("Bob", "Ana")
    board.later(minutes=1)
    board.later(minutes=6)
    first, second = board.ranking()
    assert "🥇 **Ana** 3 points" in first["description"]
    assert "🥇 **Bob** 3 points" in second["description"]


def test_the_older_evenings_are_not_read_again(board: Board) -> None:
    """Without « Nouvelle soirée », everything since the first day was read after each round."""
    board.connect(state=False)
    board.now += timedelta(days=1)
    for _ in range(300):
        board.round("Ana", "Bob")
        board.now += timedelta(minutes=1)
    board.service.publish(board.id)
    board.now += timedelta(days=1)
    board.round("Bob", "Ana")
    board.now += timedelta(hours=5)
    board.round("Bob", "Ana")
    facts = board.service._facts(board.id)
    assert facts is not None
    read = board.service._rounds(board.id, facts)
    assert [[r.name for r in done.results] for done in read] == [["Bob", "Ana"]] * 2
    board.service.publish(board.id)
    assert "2 manches" in str(board.ranking()[-1])


def test_a_new_evening_publishes_the_one_before(board: Board) -> None:
    board.connect(state=False)
    board.open("Ana", "Bob")
    board.round("Ana", "Bob")
    board.now += timedelta(minutes=1)
    board.new_evening()
    board.now += timedelta(minutes=1)
    board.round("Bob", "Ana")
    board.service.tick()
    (embed,) = board.ranking()
    assert "🥇 **Ana** 3 points" in embed["description"]

    board.online = []
    board.later(minutes=1)
    board.later(minutes=6)
    assert "🥇 **Bob** 3 points" in board.ranking()[1]["description"]


def test_older_rounds_are_not_published_when_connecting(board: Board) -> None:
    board.round("Ana", "Bob")
    board.now += timedelta(minutes=1)
    board.connect(state=False)
    board.later(hours=1)
    board.later(hours=1)
    assert board.ranking() == []


def test_a_restart_of_minecontrol_loses_nothing(board: Board) -> None:
    board.connect(state=False)
    board.open("Ana", "Bob")
    board.round("Ana", "Bob")
    again = DiscordPosts(
        board.database,
        board.service.client,
        board.service.lifecycle,
        board.service.online,
        board.service.playing,
        now=lambda: board.now,
    )
    board.online = []
    again.tick()
    board.now += timedelta(minutes=6)
    again.tick()
    assert len(board.ranking()) == 1


def test_closing_minecontrol_says_everything(board: Board) -> None:
    board.connect()
    board.open("Ana", "Bob")
    board.service.tick()
    board.round("Ana", "Bob")
    board.status, board.online = ServerStatus.STOPPED, None
    board.service.shutdown()
    assert "Fermé" in board.shown()["description"]
    assert len(board.ranking()) == 1


def test_closing_never_fails_because_of_discord(
    board: Board, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken() -> None:
        raise RuntimeError("database is locked")

    with monkeypatch.context() as patch:
        patch.setattr(board.service.database, "session", broken)
        board.service.shutdown()  # what comes next in the closing still runs


def test_publishing_now(board: Board) -> None:
    board.connect(state=False, results=False)
    board.open("Ana", "Bob")
    nothing = board.client.post(board.url("/results"))
    assert _refusal(nothing) == (409, "discord_nothing_to_publish")
    board.round("Ana", "Bob")
    board.later(hours=1)
    assert board.ranking() == []  # not by itself: the option is off
    assert board.client.post(board.url("/results")).status_code == 200
    assert len(board.ranking()) == 1
    board.discord.gone = True
    board.round("Ana", "Bob")
    refused = board.client.post(board.url("/results"))
    assert _refusal(refused) == (409, "discord_webhook_gone")


def test_a_long_evening_fits_in_a_message(board: Board) -> None:
    board.connect(state=False)
    names = [f"Joueur_Numero_{number}" for number in range(12)]
    for start in range(12):
        board.round(*names[start:], *names[:start])
    board.client.post(board.url("/results"))
    (embed,) = board.ranking()
    assert len(embed["description"].splitlines()) == 11  # ten names, and how many others
    assert "2 autres" in embed["description"]
    assert "Joueur\\_Numero\\_" in embed["description"]


def test_results_are_for_minigames_servers(board: Board) -> None:
    board.id = board.server(minigames=False, port=25566, name="Survie")
    connected = board.client.put(board.url(), json={"url": LINK}).json()
    assert (connected["state"], connected["results"]) == (True, False)
    response = board.client.patch(board.url(), json={"state": True, "results": True})
    assert _refusal(response) == (404, "not_minigames")


def test_deleting_a_server_forgets_its_link(board: Board) -> None:
    board.connect()
    with board.database.session() as session:
        session.delete(session.get(Server, board.id))
        session.commit()
        assert session.execute(text("SELECT count(*) FROM discord_webhooks")).scalar() == 0
    board.later(minutes=1)
