"""Players' statistics: the API (ADR 0033)."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine
from test_processes import World, world  # noqa: F401 - fixture

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.services.stat_history import Period, StatHistory
from minecontrol.services.stat_names import Translations
from minecontrol.services.stats_report import NoStatsReason, StatsReport

ALEX = "0f4c8a2e-1b2c-4d5e-8f90-123456789abc"
BOB = "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d"


class Names:
    def __init__(self, ready: bool = True) -> None:
        self.ready = ready

    def names(self, server_dir: Path, version_id: str) -> Translations | None:
        if not self.ready:
            return None
        return Translations({"block.minecraft.stone": "Pierre", "stat.minecraft.jump": "Sauts"})


def _stats(folder: Path, uuid: str, ticks: int, mined: int, deaths: int = 0) -> None:
    stats = folder / "world" / "stats"
    stats.mkdir(parents=True, exist_ok=True)
    document = {
        "stats": {
            "minecraft:mined": {"minecraft:stone": mined},
            "minecraft:custom": {
                "minecraft:play_time": ticks,
                "minecraft:deaths": deaths,
                "minecraft:jump": 3,
                "minecraft:walk_one_cm": 250,
            },
        }
    }
    (stats / f"{uuid}.json").write_text(json.dumps(document), encoding="utf-8")


def _setup(target: World, ready: bool = True) -> str:
    app: Any = target.client.app
    app.state.stat_names = Names(ready)
    server_id = target.server()
    folder = target.folder(server_id)
    _stats(folder, ALEX, 72000, 10, deaths=2)
    _stats(folder, BOB, 36000, 0, deaths=5)
    (folder / "usercache.json").write_text(
        json.dumps([{"name": "Alex", "uuid": ALEX}, {"name": "Bob", "uuid": BOB}]),
        encoding="utf-8",
    )
    return server_id


def test_server_stats_records_and_ranking(world: World) -> None:  # noqa: F811
    server_id = _setup(world)

    body = world.client.get(f"/api/v1/servers/{server_id}/stats").json()

    assert (body["period"], body["reason"], body["names_ready"], body["skipped"]) == (
        "total",
        None,
        True,
        0,
    )
    assert [player["name"] for player in body["players"]] == ["Alex", "Bob"]
    assert body["totals"]["play_ticks"] == 108000
    records = {record["kind"]: record["player_name"] for record in body["records"]}
    assert records == {
        "play_time": "Alex",
        "deaths": "Bob",
        "blocks_mined": "Alex",
        "distance": "Alex",
    }  # nobody killed a mob nor mined diamonds: no record at zero


def test_week_without_history_counts_from_now(world: World) -> None:  # noqa: F811
    server_id = _setup(world)

    body = world.client.get(f"/api/v1/servers/{server_id}/stats?period=week").json()

    assert body["history_since"] is not None
    assert body["totals"]["play_ticks"] == 0
    assert body["records"] == []


def test_player_sheet(world: World) -> None:  # noqa: F811
    server_id = _setup(world)

    body = world.client.get(f"/api/v1/servers/{server_id}/stats/players/{ALEX}").json()

    assert (body["name"], body["names_ready"]) == ("Alex", True)
    categories = {category["category"]: category["items"] for category in body["categories"]}
    assert categories["minecraft:mined"] == [
        {
            "id": "minecraft:stone",
            "label": "Pierre",
            "translated": True,
            "value": 10,
            "unit": "count",
        }
    ]
    custom = {item["id"]: (item["label"], item["unit"]) for item in categories["minecraft:custom"]}
    assert custom["minecraft:jump"] == ("Sauts", "count")
    assert custom["minecraft:play_time"] == ("Play time", "ticks")
    assert custom["minecraft:walk_one_cm"][1] == "cm"


def test_names_still_loading(world: World) -> None:  # noqa: F811
    server_id = _setup(world, ready=False)

    body = world.client.get(f"/api/v1/servers/{server_id}/stats/players/{ALEX}").json()

    assert body["names_ready"] is False
    [stone] = next(c["items"] for c in body["categories"] if c["category"] == "minecraft:mined")
    assert (stone["label"], stone["translated"]) == ("Stone", False)


def test_errors(world: World) -> None:  # noqa: F811
    server_id = _setup(world)
    unknown = "0" * 32
    other = "11111111-2222-4333-8444-555555555555"

    assert world.client.get(f"/api/v1/servers/{unknown}/stats").status_code == 404
    response = world.client.get(f"/api/v1/servers/{server_id}/stats/players/{other}")
    assert (response.status_code, response.json()["error"]["code"]) == (404, "player_not_found")
    assert world.client.get(f"/api/v1/servers/{server_id}/stats/players/../x").status_code in (
        404,
        422,
    )
    assert world.client.get(f"/api/v1/servers/{server_id}/stats/players/ALEX").status_code == 422
    assert world.client.get(f"/api/v1/servers/{server_id}/stats?period=year").status_code == 422


def test_no_stats_reason(world: World, engine: Engine, tmp_path: Path) -> None:  # noqa: F811
    app: Any = world.client.app
    app.state.stat_names = Names()
    server_id = world.server()

    body = world.client.get(f"/api/v1/servers/{server_id}/stats").json()
    assert (body["reason"], body["players"], body["records"]) == ("no_players", [], [])

    report = StatsReport(
        StatHistory(Database(engine, expected_revision="0015"), DataLayout(tmp_path)),
        now=datetime(2026, 12, 8, tzinfo=UTC),
    )
    old = report.server(server_id, tmp_path, Period.TOTAL, datetime(2013, 9, 19, tzinfo=UTC))
    assert old.reason is NoStatsReason.VERSION_TOO_OLD
