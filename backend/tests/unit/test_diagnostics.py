import _winapi
import os
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_plugins import _server
from test_server_create_api import Setup

from minecontrol.db.models import ServerRun, StopReason
from minecontrol.db.types import utc_now
from minecontrol.services.console import ConsoleHub
from minecontrol.services.diagnostics import FindingCode, Severity, analyse

NORMAL_LOG = [
    "[10:00:00] [ServerMain/INFO]: Environment: Environment[...]",
    "[10:00:02] [Server thread/INFO]: Starting minecraft server version 26.3",
    '[10:00:03] [Server thread/INFO]: Done (2.207s)! For help, type "help"',
    "[10:01:03] [Server thread/INFO]: Steve joined the game",
]


# --------------------------------------------------------------------------- rules


def test_a_normal_log_has_no_finding() -> None:
    assert analyse(NORMAL_LOG) == []


@pytest.mark.parametrize(
    ("line", "code", "subjects"),
    [
        (
            'Exception in thread "Server thread" java.lang.OutOfMemoryError: Java heap space',
            FindingCode.OUT_OF_MEMORY,
            ["Java heap space"],
        ),
        ("[Server thread/WARN]: **** FAILED TO BIND TO PORT!", FindingCode.PORT_IN_USE, []),
        (
            "java.lang.UnsupportedClassVersionError: net/minecraft/server/Main has been compiled "
            "by a more recent version of the Java Runtime (class file version 65.0)",
            FindingCode.JAVA_TOO_OLD,
            [],
        ),
        (
            "[Server thread/INFO]: You need to agree to the EULA in order to run the server.",
            FindingCode.EULA_NOT_ACCEPTED,
            [],
        ),
        (
            "net.minecraft.util.DirectoryLock$LockException: /world/session.lock: already locked "
            "(possibly by other Minecraft instance?)",
            FindingCode.WORLD_LOCKED,
            [],
        ),
        (
            "[Server thread/ERROR]: Exception reading ./world/level.dat",
            FindingCode.WORLD_UNREADABLE,
            [],
        ),
        (
            "[Server Watchdog/ERROR]: A single server tick took 60.00 seconds (should be max 0.05)",
            FindingCode.SERVER_FROZEN,
            ["60.00"],
        ),
        (
            "[Server thread/ERROR]: Encountered an unexpected exception",
            FindingCode.SERVER_CRASHED,
            [],
        ),
        (
            "[Worker-Main-3/ERROR]: Couldn't load chunk [12, -4]",
            FindingCode.CHUNK_ERRORS,
            [],
        ),
    ],
)
def test_known_causes(line: str, code: FindingCode, subjects: list[str]) -> None:
    (finding,) = analyse([*NORMAL_LOG, line])

    assert finding.code is code
    assert finding.subjects == subjects
    assert finding.evidence == line
    assert finding.count == 1


def test_plugins_that_fail_and_what_they_lack() -> None:
    findings = analyse(
        [
            "[Server thread/ERROR]: Could not load 'plugins/EssentialsX.jar' in folder 'plugins'",
            "org.bukkit.plugin.UnknownDependencyException: Unknown/missing dependency plugins: "
            "[Vault, LuckPerms]",
            "[Server thread/ERROR]: Error occurred while enabling Foo v1.0 (Is it up to date?)",
            "[Server thread/ERROR]: Could not load 'plugins/EssentialsX.jar' in folder 'plugins'",
        ]
    )

    by_code = {finding.code: finding for finding in findings}
    assert list(by_code) == [FindingCode.PLUGIN_DEPENDENCY_MISSING, FindingCode.PLUGIN_FAILED]
    assert by_code[FindingCode.PLUGIN_DEPENDENCY_MISSING].subjects == ["Vault", "LuckPerms"]
    failed = by_code[FindingCode.PLUGIN_FAILED]
    assert (failed.subjects, failed.count) == (["EssentialsX.jar", "Foo"], 3)
    assert failed.severity is Severity.CRITICAL


def test_an_overloaded_server_reports_its_worst_delay() -> None:
    (finding,) = analyse(
        [
            "[Server thread/WARN]: Can't keep up! Is the server overloaded? Running 2000ms or 40 "
            "ticks behind",
            "[Server thread/WARN]: Can't keep up! Is the server overloaded? Running 5012ms or 100 "
            "ticks behind",
        ]
    )

    assert (finding.code, finding.severity) == (FindingCode.OVERLOADED, Severity.WARNING)
    assert (finding.count, finding.subjects) == (2, ["5012"])


def test_findings_follow_the_rules_order() -> None:
    findings = analyse(
        [
            "Can't keep up! Is the server overloaded? Running 2000ms or 40 ticks behind",
            "java.lang.OutOfMemoryError: Java heap space",
        ]
    )

    assert [finding.code for finding in findings] == [
        FindingCode.OUT_OF_MEMORY,
        FindingCode.OVERLOADED,
    ]


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def server_id(client: TestClient, setup: Setup) -> str:
    created: str = _server(client, "vanilla")["id"]
    return created


def _diagnose(client: TestClient, server_id: str) -> dict[str, Any]:
    response = client.get(f"/api/v1/servers/{server_id}/diagnostics")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def _add_run(setup: Setup, server_id: str, *, minutes_ago: int = 5) -> None:
    started = utc_now() - timedelta(minutes=minutes_ago)
    with setup.database.session() as session:
        session.add(
            ServerRun(
                server_id=server_id,
                started_at=started,
                stopped_at=started + timedelta(minutes=1),
                pid=4242,
                process_created_at=started.timestamp(),
                exit_code=1,
                stop_reason=StopReason.CRASHED,
            )
        )
        session.commit()


def _crash_report(setup: Setup, server_id: str, name: str, *, age_minutes: int) -> Path:
    folder = setup.servers_dir / server_id / "crash-reports"
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_text(
        "---- Minecraft Crash Report ----\n// Oops.\n\n"
        "Time: 2026-12-05 10:00:00\nDescription: Exception in server tick loop\n\n"
        "java.lang.OutOfMemoryError: Java heap space\n",
        encoding="utf-8",
    )
    stamp = (utc_now() - timedelta(minutes=age_minutes)).timestamp()
    os.utime(path, (stamp, stamp))
    return path


def test_a_server_never_started(client: TestClient, server_id: str) -> None:
    body = _diagnose(client, server_id)

    assert (body["run"], body["source"], body["findings"]) == (None, "none", [])
    assert body["crash_report"] is None


def test_the_last_run_in_memory(client: TestClient, setup: Setup, server_id: str) -> None:
    app: Any = client.app
    hub: ConsoleHub = app.state.console
    hub.begin(server_id)
    hub.append(server_id, "[Server thread/WARN]: **** FAILED TO BIND TO PORT!")
    hub.end(server_id)
    _add_run(setup, server_id)

    body = _diagnose(client, server_id)

    assert body["source"] == "memory"
    assert body["run"]["stop_reason"] == "crashed"
    assert [finding["code"] for finding in body["findings"]] == ["port_in_use"]


def test_the_log_file_and_the_crash_report_of_this_run(
    client: TestClient, setup: Setup, server_id: str
) -> None:
    logs = setup.servers_dir / server_id / "logs"
    logs.mkdir(exist_ok=True)
    (logs / "latest.log").write_text("\n".join(NORMAL_LOG) + "\n", encoding="utf-8")
    _add_run(setup, server_id, minutes_ago=10)
    _crash_report(setup, server_id, "crash-old.txt", age_minutes=60)  # an earlier run
    _crash_report(setup, server_id, "crash-new.txt", age_minutes=8)

    body = _diagnose(client, server_id)

    assert body["source"] == "log_file"
    assert body["crash_report"] == "crash-reports/crash-new.txt"
    assert body["crash_description"] == "Exception in server tick loop"
    assert [finding["code"] for finding in body["findings"]] == ["out_of_memory", "server_crashed"]


def test_an_older_crash_report_is_not_this_run(
    client: TestClient, setup: Setup, server_id: str
) -> None:
    _add_run(setup, server_id, minutes_ago=10)
    _crash_report(setup, server_id, "crash-old.txt", age_minutes=60)

    body = _diagnose(client, server_id)

    assert (body["crash_report"], body["findings"]) == (None, [])


def test_links_are_not_followed(
    client: TestClient, setup: Setup, server_id: str, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "crash-x.txt").write_text("java.lang.OutOfMemoryError: Java heap space\n")
    _winapi.CreateJunction(str(outside), str(setup.servers_dir / server_id / "crash-reports"))
    _add_run(setup, server_id)

    body = _diagnose(client, server_id)

    assert (body["crash_report"], body["findings"]) == (None, [])


def test_an_unknown_server(client: TestClient) -> None:
    response = client.get(f"/api/v1/servers/{'0' * 32}/diagnostics")

    assert response.status_code == 404
