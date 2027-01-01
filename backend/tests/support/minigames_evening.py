"""An evening of minigames, followed from the console."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from minecontrol.db.database import Database
from minecontrol.db.models import Difficulty, GameMode, InstallState, Server, ServerSoftware
from minecontrol.services.errors import ConflictError
from minecontrol.services.lifecycle import ServerStatus, StatusView
from minecontrol.services.minigames import DATAPACK, minigames_bundle
from minecontrol.services.minigames_evening import MinigamesEvening
from minecontrol.services.minigames_tracker import MinigamesTracker, RoundResult

GAMES = (
    "tnt_run",
    "spleef",
    "jump",
    "hide_seek",
    "murder",
    "loup_garou",
    "build_battle",
    "dropper",
    "de_a_coudre",
    "bedwars",
    "rush",
    "tours",
    "hikabrain",
    "towers",
    "hanako",
    "kamikakushi",
    "bateaux",
    "elytres",
    "block_party",
    "gun_game",
    "peinture",
    "banniere",
    "pictionary",
    "telephone",
    "imposteur",
)
ROOMS = (("bedwars_s2", "bedwars"), ("hikabrain_s2", "hikabrain"), ("hikabrain_s3", "hikabrain"))
SID = "a" * 32


class Console:
    """What a real server prints, line by line."""

    def __init__(self, server_id: str = SID, tracker: MinigamesTracker | None = None) -> None:
        self.now = 0.0
        self.rounds: list[tuple[str, str, list[RoundResult]]] = []
        self.tracker = tracker or MinigamesTracker(GAMES, ROOMS, lambda: self.now)
        if tracker is None:
            self.tracker.on_round = lambda sid, game, results: self.rounds.append(
                (sid, game, results)
            )
        self.server_id = server_id
        self.tracker.begin(server_id)

    def say(self, *messages: str) -> None:
        for message in messages:
            self.tracker.line(self.server_id, f"[17:28:04] [Server thread/INFO]: {message}")

    def phase(self, game: str, number: int) -> None:
        self.say(f"Running function minijeux:phase/{game}_{number}")

    def place(self, number: int, *names: str) -> None:
        self.say(*(f"{name} has {number} [mj_lieu]" for name in names))

    def rank(self, name: str, number: int) -> None:
        self.say(f"{name} has {number} [mj_rang]")

    def play(self, *names: str, game: str = "spleef") -> None:
        """``names`` start a round together."""
        self.place([*GAMES, *(room for room, _ in ROOMS)].index(game) + 1, *names)
        self.phase(game, 1)
        self.phase(game, 2)


def _results(*rows: tuple[str, int, int]) -> list[RoundResult]:
    return [RoundResult(*row) for row in rows]


def _arena(
    directory: Path, name: str, number: int, *, known: bool = True, balcony: int = 1000
) -> None:
    file = directory / f"plugins/ArenaSpleef/arenas/{name}.yml"
    file.parent.mkdir(parents=True, exist_ok=True)
    order = "run-command{command=scoreboard players set %player% mj_lieu "
    file.write_text(
        f"events:\n  on-join:\n  - {order}{number};source=console}}\n"
        f"  on-spectate:\n  - {order}{balcony + number};source=console}}\n"
        f"  on-leave:\n  - {order}0;source=console}}\n",
        encoding="utf-8",
    )
    if known:
        end = directory / DATAPACK / f"data/minijeux/function/soiree/fin_{name}.mcfunction"
        end.parent.mkdir(parents=True, exist_ok=True)
        end.touch()


class FakeLifecycle:
    def __init__(self, evening: "Evening") -> None:
        self.evening = evening

    def status(self, server_id: str) -> StatusView:
        return StatusView(self.evening.status, None)

    def send_internal(self, server_id: str, command: str) -> None:
        if self.evening.status is not ServerStatus.RUNNING:
            raise ConflictError("server_not_running", "Not running.")
        self.evening.sent.append(command)


class Evening:
    def __init__(self, client: TestClient) -> None:
        app: Any = client.app
        self.client = client
        self.database: Database = app.state.database
        self.servers_dir = app.state.layout.servers_dir
        self.status = ServerStatus.RUNNING
        self.online: list[str] | None = ["Ana", "Bob"]
        self.sent: list[str] = []
        self.tracker = MinigamesTracker(GAMES, minigames_bundle().rooms)
        self.now = datetime(2026, 12, 22, 20, 0, tzinfo=UTC)
        self.service = app.state.minigames_evening = MinigamesEvening(
            self.database,
            app.state.layout,
            lambda _session: FakeLifecycle(self),  # type: ignore[arg-type, return-value]
            self.tracker,
            lambda _server_id: self.online,
            now=lambda: self.now,
            run_later=lambda task: task(),
        )

    def server(
        self,
        *,
        minigames: bool = True,
        functions: bool = True,
        boards: bool = False,
        titles: bool = False,
        profiles: bool = False,
        records: bool = False,
        port: int = 25565,
    ) -> str:
        with self.database.session() as session:
            server = Server(
                name=f"Soirée {port}",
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
            server_id = server.id
        pack = self.servers_dir / server_id / DATAPACK
        pack.mkdir(parents=True)
        if functions:
            folder = pack / "data/minijeux/function/soiree"
            folder.mkdir(parents=True)
            for name in (*(f"aller_{game}" for game in GAMES), "rappel"):
                (folder / f"{name}.mcfunction").write_text("say\n", encoding="utf-8")
            revision = minigames_bundle().revision
            (pack / "minecontrol.json").write_text(
                json.dumps({"revision": revision}), encoding="utf-8"
            )
        if boards:  # the lobby knows how to show a ranking
            folder = pack / "data/minijeux/function/classement"
            folder.mkdir(parents=True)
            (folder / "maj.mcfunction").write_text("say\n", encoding="utf-8")
        if titles:
            folder = pack / "data/minijeux/function/titres"
            folder.mkdir(parents=True)
            (folder / "maj.mcfunction").write_text("say\n", encoding="utf-8")
        if profiles:
            folder = pack / "data/minijeux/function/profil"
            folder.mkdir(parents=True)
            (folder / "importe.mcfunction").write_text("say\n", encoding="utf-8")
        if records:
            folder = pack / "data/minijeux/function/records"
            folder.mkdir(parents=True)
            (folder / "reprend.mcfunction").write_text("say\n", encoding="utf-8")
        return server_id

    def shown(self) -> dict[str, list[tuple[int, str, str]]]:
        """The rankings of the last command sent to the lobby."""
        order, boards = self.sent[-1].split(" {", 1)
        assert order == "function minijeux:classement/maj"
        return {
            board: [(row["rang"], row["nom"], row["points"]) for row in rows]
            for board, rows in json.loads("{" + boards).items()
        }

    def round(self, server_id: str, *names: str, game: str = "spleef") -> None:
        """``names`` in their order of arrival."""
        console = Console(server_id, self.tracker)
        console.play(*names, game=game)
        for number, name in reversed(list(enumerate(names, 1))):
            if number == 1:
                console.phase(game, 3)
            console.rank(name, number)
        console.place(0, *names)

    def get(self, server_id: str) -> dict[str, Any]:
        response = self.client.get(_url(server_id))
        assert response.status_code == 200, response.text
        body: dict[str, Any] = response.json()
        return body

    def post(self, server_id: str, path: str, **body: Any) -> httpx2.Response:
        return self.client.post(_url(server_id, path), json=body or None)


def _url(server_id: str, path: str = "") -> str:
    return f"/api/v1/servers/{server_id}/minigames{path}"


@pytest.fixture
def evening(client: TestClient) -> Evening:
    return Evening(client)
