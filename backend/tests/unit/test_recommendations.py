from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_plugins import _server
from test_server_create_api import Setup

from minecontrol.db.models import JvmProfile
from minecontrol.services.console import ConsoleHub
from minecontrol.services.diagnostics import Finding, FindingCode, Severity
from minecontrol.services.recommendations import (
    Facts,
    Reason,
    RecommendationCode,
    Target,
    recommend,
)
from minecontrol.services.tps import TpsReading, TpsReadings

GOOD = Facts(
    jvm_profile=JvmProfile.OPTIMIZED,
    memory_min_mb=1024,
    memory_max_mb=4096,
    system_memory_mb=16384,
    properties={"view-distance": "10", "simulation-distance": "10"},
    findings=[],
    tps=None,
)


def _finding(code: FindingCode) -> Finding:
    return Finding(code, Severity.WARNING, 1, "line")


def _tps(value: float) -> TpsReading:
    return TpsReading(value, 20.0, None, None, "tps", datetime(2026, 12, 6, tzinfo=UTC))


def _codes(facts: Facts) -> list[tuple[RecommendationCode, Reason]]:
    return [(item.code, item.reason) for item in recommend(facts)]


def test_a_well_set_server_has_nothing_to_change() -> None:
    assert recommend(GOOD) == []


def test_standard_java_options() -> None:
    (item,) = recommend(replace(GOOD, jvm_profile=JvmProfile.STANDARD))

    assert (item.code, item.target) == (RecommendationCode.JVM_OPTIMIZED, Target.SERVER)
    assert item.changes == {"jvm_profile": "optimized"}


def test_more_memory_after_running_out() -> None:
    facts = replace(GOOD, findings=[_finding(FindingCode.OUT_OF_MEMORY)])

    (item,) = recommend(facts)

    assert (item.code, item.reason) == (RecommendationCode.MEMORY_MORE, Reason.OUT_OF_MEMORY)
    assert item.changes == {"memory_max_mb": 6144}
    assert item.current == {"memory_min_mb": 1024, "memory_max_mb": 4096}


def test_more_memory_never_beyond_the_machine() -> None:
    small = replace(GOOD, memory_max_mb=1024, system_memory_mb=2048)
    starved = replace(small, findings=[_finding(FindingCode.OUT_OF_MEMORY)])
    full = replace(GOOD, memory_max_mb=12288, findings=[_finding(FindingCode.OUT_OF_MEMORY)])

    (item,) = recommend(starved)

    assert item.changes == {"memory_max_mb": 1536}  # 3/4 of 2 Go
    assert recommend(full) == []  # already all it may have


def test_less_than_two_gigabytes() -> None:
    (item,) = recommend(replace(GOOD, memory_min_mb=512, memory_max_mb=1024))

    assert (item.reason, item.changes) == (Reason.BELOW_MINIMUM, {"memory_max_mb": 2048})


def test_less_memory_than_the_machine_has() -> None:
    (item,) = recommend(replace(GOOD, memory_min_mb=14336, memory_max_mb=15360))

    assert (item.code, item.reason) == (RecommendationCode.MEMORY_LESS, Reason.ABOVE_MACHINE)
    assert item.changes == {"memory_max_mb": 12288, "memory_min_mb": 12288}


@pytest.mark.parametrize(
    "facts",
    [
        replace(GOOD, findings=[_finding(FindingCode.OVERLOADED)]),
        replace(GOOD, findings=[_finding(FindingCode.SERVER_FROZEN)]),
        replace(GOOD, tps=_tps(15.2)),
    ],
)
def test_a_lagging_server_sees_less_far(facts: Facts) -> None:
    items = recommend(facts)

    assert [item.code for item in items] == [
        RecommendationCode.VIEW_DISTANCE,
        RecommendationCode.SIMULATION_DISTANCE,
    ]
    assert items[0].changes == {"view-distance": "8"}
    assert items[1].changes == {"simulation-distance": "6"}
    assert {item.target for item in items} == {Target.PROPERTIES}


def test_distances_are_only_lowered() -> None:
    facts = replace(
        GOOD,
        tps=_tps(12),
        properties={"view-distance": "6", "simulation-distance": "4"},
    )

    assert recommend(facts) == []
    assert recommend(replace(GOOD, tps=_tps(19.5))) == []


def test_simulation_beyond_view_is_wasted() -> None:
    facts = replace(GOOD, properties={"view-distance": "6", "simulation-distance": "12"})

    assert _codes(facts) == [(RecommendationCode.SIMULATION_DISTANCE, Reason.SIMULATION_ABOVE_VIEW)]
    assert recommend(facts)[0].changes == {"simulation-distance": "6"}


def test_unwritten_or_odd_settings_are_left_alone() -> None:
    lagging = replace(GOOD, tps=_tps(10))

    assert recommend(replace(lagging, properties={})) == []
    assert recommend(replace(lagging, properties={"view-distance": "far"})) == []


# --------------------------------------------------------------------------- API


def test_the_api_reads_the_server_its_settings_and_its_last_run(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    Setup(client, tmp_path, monkeypatch)
    app: Any = client.app
    server_id: str = _server(client, "vanilla")["id"]
    client.patch(f"/api/v1/servers/{server_id}", json={"jvm_profile": "standard"})
    folder: Path = app.state.layout.server_dir(server_id)
    (folder / "server.properties").write_text(
        "view-distance=12\nsimulation-distance=10\n", encoding="ascii"
    )
    hub: ConsoleHub = app.state.console
    hub.begin(server_id)
    hub.append(
        server_id,
        "[Server thread/WARN]: Can't keep up! Is the server overloaded? "
        "Running 5000ms or 100 ticks behind",
    )
    hub.end(server_id)

    body = client.get(f"/api/v1/servers/{server_id}/recommendations").json()

    assert body["lagging"] is True
    assert [item["code"] for item in body["items"]] == [
        "jvm_optimized",
        "view_distance",
        "simulation_distance",
    ]
    assert body["items"][1] == {
        "code": "view_distance",
        "reason": "lagging",
        "target": "properties",
        "changes": {"view-distance": "8"},
        "current": {"view-distance": "12"},
    }
    readings: TpsReadings = app.state.tps
    assert readings.last(server_id) is None


def test_an_unknown_server(client: TestClient) -> None:
    response = client.get(f"/api/v1/servers/{'0' * 32}/recommendations")

    assert response.status_code == 404
