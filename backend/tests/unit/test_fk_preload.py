"""Loading the surroundings of the bases before a Fallen Kingdom game (ADR 0052)."""

import gzip
import re
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from minecontrol.db.models import FkGame, Server
from minecontrol.services import fk_preload as pre
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.lifecycle import ServerStatus
from support.fallen_kingdom import READY, TEAMS, Game
from support.fallen_kingdom import game as game  # the fixture

HEAD = "[12:00:00] [Server thread/INFO]: "
OVER = "minecraft:overworld"
BASES = 2 * (2 * pre.MAX_RADIUS + 1) ** 2


def chunks(areas: list[pre.Area]) -> list[tuple[int, int]]:
    return [
        (x, z) for x1, z1, x2, z2 in areas for x in range(x1, x2 + 1) for z in range(z1, z2 + 1)
    ]


# ---------------------------------------------------------------- areas


def test_radius_follows_the_view_distance_within_limits() -> None:
    assert pre.radius(6, 4) == 6
    assert pre.radius(32, 4) == pre.MAX_RADIUS
    assert 10 * (2 * pre.radius(32, 10) + 1) ** 2 <= pre.MAX_CHUNKS
    assert pre.radius(0, 2) == pre.MIN_RADIUS


def test_tiles_cover_the_square_once() -> None:
    area = pre.square(-200, 340, 10)
    tiles = pre.tiles(area, 8)
    assert area == (-23, 11, -3, 31)
    found = chunks(tiles)
    assert len(found) == len(set(found)) == 21 * 21
    assert set(found) == set(chunks([area]))
    assert all((x2 - x1 + 1) * (z2 - z1 + 1) <= 64 for x1, z1, x2, z2 in tiles)


def test_tiles_leave_the_chunks_forced_by_someone_else() -> None:
    area = (0, 0, 15, 15)
    found = chunks(pre.tiles(area, 16, frozenset({(3, 4), (40, 40)})))
    assert set(found) == set(chunks([area])) - {(3, 4)}
    assert len(found) == 255


def test_commands_take_block_coordinates() -> None:
    assert pre.add((-2, 0, -1, 3)) == "forceload add -32 0 -16 48"
    assert pre.remove((-2, 0, -1, 3)) == "forceload remove -32 0 -16 48"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Marked 64 chunks in minecraft:overworld from [0, 0] to [7, 7] to be force loaded", True),
        ("Marked chunk [0, 0] in minecraft:overworld to be force loaded", True),
        ("No chunks were marked for force loading", True),
        ("<Bob> No chunks were marked for force loading", False),
        ("That position is not loaded", False),
    ],
)
def test_answer_to_an_add(text: str, expected: bool) -> None:
    assert (pre.added(HEAD + text) is not None) is expected
    assert (pre.added("[12:00:00 INFO]: " + text) is not None) is expected


def test_answer_to_the_query() -> None:
    many = "2 force loaded chunks were found in minecraft:overworld at: [-3, 4], [0, 12]"
    one = "A force loaded chunk was found in minecraft:overworld at: [7, -1]"
    none = "No force loaded chunks were found in minecraft:overworld"
    replies = [pre.listed(HEAD + text) for text in (many, one, none)]
    assert [pre.forced(r or "") for r in replies] == [{(-3, 4), (0, 12)}, {(7, -1)}, set()]
    assert pre.listed(HEAD + "<Bob> " + none) is None


def test_missing_chunks_are_read_from_the_region_headers(tmp_path: Path) -> None:
    region = tmp_path / "region"
    region.mkdir()
    index = bytearray(4096)
    index[4 * (5 * 32 + 31) + 3] = 1  # chunk (-1, 5) of region -1, 0
    (region / "r.-1.0.mca").write_bytes(bytes(index))
    wanted = {(-1, 5), (0, 5), (-1, 6)}
    assert pre.missing(tmp_path, wanted) == {(0, 5), (-1, 6)}
    assert pre.missing(tmp_path / "nothing", wanted) == wanted


# ---------------------------------------------------------------- service


class World:
    """Answers forceload like the server, and keeps what is forced."""

    def __init__(self, game: Game, forced: set[tuple[int, int]] | None = None) -> None:
        self.game = game
        self.forced = set(forced or ())
        self.silent_add = False
        game.reply = self.reply
        game.service.preload_pause = 0

    def reply(self, command: str) -> str | None:
        if command == "forceload query":
            if not self.forced:
                return HEAD + "No force loaded chunks were found in minecraft:overworld"
            at = ", ".join(f"[{x}, {z}]" for x, z in sorted(self.forced))
            n = len(self.forced)
            return f"{HEAD}{n} force loaded chunks were found in minecraft:overworld at: {at}"
        match = re.fullmatch(r"forceload (add|remove) (-?\d+) (-?\d+) (-?\d+) (-?\d+)", command)
        if match is None:
            return None
        x1, z1, x2, z2 = (int(v) >> 4 for v in match.groups()[1:])
        area = set(chunks([(x1, z1, x2, z2)]))
        assert len(area) <= 256
        if match[1] == "remove":
            self.forced -= area
            return None
        if self.silent_add:
            return None
        self.forced |= area
        return (
            HEAD
            + "Marked 64 chunks in minecraft:overworld from [0, 0] to [7, 7] to be force loaded"
        )


def ready_game(game: Game) -> str:
    sid = game.server()
    game.run(sid)
    game.service.set_teams(sid, "Maitre", TEAMS)
    return sid


def held(game: Game, sid: str) -> dict[str, list[list[int]]]:
    return game.row(sid).preloaded


def test_launch_loads_the_bases_then_starts_then_releases(game: Game) -> None:
    sid = ready_game(game)
    world = World(game, {(500, 500), (24, 0)})  # (24, 0) is in the red base

    game.service.game(sid, "start")

    assert game.sent[0] == "<backup Avant la partie>"
    assert game.sent[-1] == "fk game start"
    assert len(world.forced) == BASES + 1
    assert held(game, sid)
    game.service.release_due(0)
    assert held(game, sid)  # not yet
    game.service.release_due(float("inf"))
    assert world.forced == {(500, 500), (24, 0)}  # someone else's stay
    assert held(game, sid) == {}
    count = len(game.sent)
    game.service.release_due(float("inf"))
    assert len(game.sent) == count  # once


def test_progress_and_skip(game: Game) -> None:
    sid = ready_game(game)
    world = World(game)
    seen: list[tuple[int, int, bool]] = []
    answer = world.reply

    def reply(command: str) -> str | None:
        progress = game.service.view(sid).preload
        if command.startswith("forceload add"):
            assert progress is not None
            seen.append((progress.ready, progress.bases, progress.launch))
            if progress.ready == 1:
                game.service.skip_preload(sid)
        return answer(command)

    game.reply = reply
    game.service.game(sid, "start")

    assert seen[0] == (0, 2, True)
    assert seen[-1] == (1, 2, True)
    assert game.sent[-1] == "fk game start"
    assert len(world.forced) < BASES
    assert game.service.view(sid).preload is None
    with pytest.raises(ConflictError):
        game.service.skip_preload(sid)


def test_a_server_that_stops_answering_is_not_started(game: Game) -> None:
    sid = ready_game(game)
    World(game).silent_add = True
    game.service.game(sid, "start")
    assert "fk game start" not in game.sent
    view = game.service.view(sid)
    assert (view.launching, view.launch_error) == (False, "fk_preload_failed")
    assert any(c.startswith("forceload remove") for c in game.sent)
    assert held(game, sid) == {}


def test_a_server_stopped_meanwhile_is_released_at_its_next_start(game: Game) -> None:
    sid = ready_game(game)
    world = World(game)
    answer = world.reply

    def reply(command: str) -> str | None:
        done = answer(command)
        if command.startswith("forceload add") and len(world.forced) > 100:
            game.statuses[sid] = ServerStatus.STOPPED
        return done

    game.reply = reply
    game.service.game(sid, "start")
    assert "fk game start" not in game.sent
    assert game.service.view(sid).launch_error == "server_not_running"
    assert held(game, sid)

    game.reply = answer
    game.run(sid)
    game.tracker.line(sid, READY)
    assert world.forced == set()
    assert held(game, sid) == {}


def test_closing_minecontrol_releases_and_does_not_start(game: Game) -> None:
    sid = ready_game(game)
    world = World(game)
    answer = world.reply

    def reply(command: str) -> str | None:
        done = answer(command)  # the lock makes the closing wait for the command
        if command.startswith("forceload add"):
            game.service.close_preloads()
        return done

    game.reply = reply
    game.service.game(sid, "start")
    assert "fk game start" not in game.sent
    assert held(game, sid) == {}
    assert world.forced == set()


def test_old_versions_start_as_before(game: Game) -> None:
    sid = ready_game(game)
    with game.database.session() as session:
        server = session.get(Server, sid)
        assert server is not None
        server.minecraft_version = "1.12.2"
        session.commit()
    assert game.service.preload_plan(sid).mode == "none"
    game.service.game(sid, "start")
    assert game.sent == ["<backup Avant la partie>", "fk game start", "fk game start"]
    with pytest.raises(ConflictError):
        game.service.generate_bases(sid)


def test_plan_counts_chunks_and_those_not_generated(game: Game) -> None:
    sid = ready_game(game)
    directory = game.servers_dir / sid
    (directory / "server.properties").write_text("view-distance=5\n", encoding="utf-8")
    region = directory / "world" / "region"
    region.mkdir(parents=True)
    (region / "r.0.0.mca").write_bytes(b"\x00\x00\x02\x01" * 1024)
    plan = game.service.preload_plan(sid)
    assert (plan.mode, plan.bases, plan.chunks) == ("load", 2, 2 * 11 * 11)
    # Red: chunks 19..29 by -5..5; only z >= 0 is in the saved region.
    assert plan.missing == 11 * 11 + 11 * 5


def test_generate_only_loads_and_releases_without_starting(game: Game) -> None:
    sid = ready_game(game)
    world = World(game)
    game.service.generate_bases(sid)
    assert "fk game start" not in game.sent
    assert "<backup Avant la partie>" not in game.sent
    steps = [c for c in game.sent if c.startswith("forceload add")]
    assert len(steps) == 2 * 6 * 6  # 21 chunks a side, by 4 at most: no terrain yet
    assert world.forced == set()
    assert game.service.view(sid).launch_error is None

    world.silent_add = True
    game.service.generate_bases(sid)
    assert game.service.view(sid).launch_error == "fk_generation_failed"


def test_launch_again_before_the_release(game: Game) -> None:
    sid = ready_game(game)
    world = World(game, {(500, 500)})
    game.service.game(sid, "start")
    game.tracker.cancel(sid)
    game.service.game(sid, "start")
    game.service.release_due(float("inf"))
    assert world.forced == {(500, 500)}


def test_api(game: Game, client: TestClient) -> None:
    sid = ready_game(game)
    World(game)
    base = f"/api/v1/servers/{sid}/fk"
    plan = client.get(f"{base}/preload")
    assert plan.status_code == 200
    assert plan.json() == {"mode": "load", "bases": 2, "chunks": BASES, "missing": BASES}
    assert client.post(f"{base}/preload/skip").status_code == 409
    made = client.post(f"{base}/preload")
    assert made.status_code == 200
    assert made.json()["preload"] is None
    assert client.get(base).json()["launching"] is False


def test_model_default(game: Game) -> None:
    assert isinstance(game.row(game.server()), FkGame)
    assert held(game, game.server(name="B")) == {}


# ---------------------------------------------------------------- 1.8.8


class OldWorld:
    """Answers like Paper 1.8.8: a marker visits the chunks, no forceload."""

    def __init__(self, game: Game, sid: str) -> None:
        self.game, self.sid = game, sid
        self.marker = False
        self.made: list[tuple[int, int]] = []
        self.lose_at: int | None = None
        root = game.servers_dir / sid / "world"
        root.mkdir(exist_ok=True)
        spawn = b"".join(
            b"\x03\x00\x06" + n + v.to_bytes(4, "big", signed=True)
            for n, v in ((b"SpawnX", 149), (b"SpawnY", 64), (b"SpawnZ", -251))
        )
        (root / "level.dat").write_bytes(gzip.compress(b"\x0a\x00\x00" + spawn + b"\x00"))
        with game.database.session() as session:
            server = session.get(Server, sid)
            assert server is not None
            server.minecraft_version = "1.8.8"
            session.commit()
        game.reply = self.reply
        game.service.preload_pause = 0

    def reply(self, command: str) -> str | None:
        if command.startswith("kill "):
            self.marker = False
        elif command.startswith("summon "):
            assert command.startswith("summon ArmorStand 149 64 -251 ")
            self.marker = True
            return HEAD + "Object successfully summoned"
        elif command.startswith("spreadplayers "):
            if self.lose_at is not None and len(self.made) >= self.lose_at:
                self.lose_at, self.marker = None, False
            if not self.marker:
                return HEAD + "That entity cannot be found"
            x, z = (int(v) for v in command.split()[1:3])
            self.made.append((x >> 4, z >> 4))
            if len(self.made) % 2:
                return f"{HEAD}Could not spread 1 players around {x + 0.5},{z + 0.5} (too many)"
            # Minecraft prints the middle of the block: -200 is -199.5.
            return f"{HEAD}Successfully spread 1 players around {x + 0.5},{z + 0.5}"
        else:
            assert "forceload" not in command
        return None


def test_old_version_generates_only_what_is_missing(game: Game) -> None:
    sid = ready_game(game)
    world = OldWorld(game, sid)
    region = game.servers_dir / sid / "world" / "region"
    region.mkdir()
    (region / "r.0.0.mca").write_bytes(b"\x00\x00\x02\x01" * 1024)
    plan = game.service.preload_plan(sid)
    assert (plan.mode, plan.chunks) == ("generate", BASES)

    game.service.game(sid, "start")

    assert game.sent[-1] == "fk game start"
    assert len(world.made) == len(set(world.made)) == plan.missing
    assert not any(0 <= x < 32 and 0 <= z < 32 for x, z in world.made)
    assert world.marker is False
    # Not on the disk yet, but known: nothing to do again during this run.
    assert game.service.preload_plan(sid).missing == 0
    game.tracker.end(sid)
    game.tracker.begin(sid)
    assert game.service.preload_plan(sid).missing == plan.missing


def test_old_version_with_saved_terrain_starts_at_once(game: Game) -> None:
    sid = ready_game(game)
    OldWorld(game, sid)
    region = game.servers_dir / sid / "world" / "region"
    region.mkdir()
    for name in (f"r.{x}.{z}" for x in (-2, -1, 0, 1) for z in (-1, 0)):
        (region / f"{name}.mca").write_bytes(b"\x00\x00\x02\x01" * 1024)
    game.sent.clear()
    game.service.game(sid, "start")
    assert game.sent == ["<backup Avant la partie>", "fk game start", "fk game start"]


def test_old_version_recalls_a_lost_marker(game: Game) -> None:
    sid = ready_game(game)
    world = OldWorld(game, sid)
    world.lose_at = 50
    game.service.generate_bases(sid)
    assert game.service.view(sid).launch_error is None
    assert len(set(world.made)) == BASES
    assert world.marker is False


def test_old_version_without_a_known_spawn(game: Game) -> None:
    sid = ready_game(game)
    OldWorld(game, sid)
    (game.servers_dir / sid / "world" / "level.dat").write_bytes(b"broken")
    game.service.generate_bases(sid)
    assert game.service.view(sid).launch_error == "fk_generation_failed"


def test_wall_block_names_follow_the_version(game: Game) -> None:
    sid = ready_game(game)
    walls = [replace(team, block="wool:14") for team in TEAMS]
    with pytest.raises(RuleViolationError):
        game.service.set_teams(sid, "Maitre", walls)
    OldWorld(game, sid)
    game.service.set_teams(sid, "Maitre", walls)
    assert game.row(sid).teams[0]["block"] == "wool:14"
    for block in ("wool:16", "wool:", ":1", "wool:1 x"):
        with pytest.raises(RuleViolationError):
            game.service.set_teams(sid, "Maitre", [replace(TEAMS[0], block=block)])
