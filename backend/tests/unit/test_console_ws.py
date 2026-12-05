from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.api.console_ws import MAX_BATCH, NOT_FOUND_CLOSE_CODE
from minecontrol.services.console import ConsoleHub, log_tail

MISSING = "0" * 32
# websocket_connect() ignores base_url and sends "Host: testserver": set it explicitly.
LOCAL = {"Host": "127.0.0.1:8000"}


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    app: Any = client.app
    app.state.console = world.manager.console  # what the WebSocket reads
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def _hub(world: World) -> ConsoleHub:
    return world.manager.console


def _connect(world: World, server_id: str, **query: int) -> Any:
    params = "&".join(f"{name}={value}" for name, value in query.items())
    url = f"/ws/servers/{server_id}/console" + (f"?{params}" if params else "")
    return world.client.websocket_connect(url, headers=LOCAL)


def _until_text(ws: WebSocketTestSession, text: str) -> list[dict[str, Any]]:
    """Messages received until one has a line containing ``text``."""
    messages: list[dict[str, Any]] = []
    while True:
        message = ws.receive_json()
        messages.append(message)
        if any(text in line["text"] for line in message["lines"]):
            return messages


def _texts(messages: list[dict[str, Any]]) -> list[str]:
    return [line["text"] for message in messages for line in message["lines"]]


# --------------------------------------------------------------------------- live output


def test_a_running_server_sends_its_output_then_new_lines(world: World) -> None:
    server_id = world.server()
    world.manager.start(server_id)
    until(lambda: any("Done" in line for line in world.manager.output(server_id)))

    with _connect(world, server_id) as ws:
        snapshot = ws.receive_json()
        assert snapshot["type"] == "snapshot" and snapshot["source"] == "memory"
        assert snapshot["run"] == 1 and snapshot["live"]
        assert any("Préparation du monde é ✓" in text for text in _texts([snapshot]))

        world.manager.send_command(server_id, "say <b>salut</b>")
        added = _until_text(ws, "Received: say <b>salut</b>")
        assert all(message["type"] == "lines" for message in added)
        assert "> say <b>salut</b>" in _texts(added)  # sent as text, shown as is
        seqs = [line["seq"] for message in [snapshot, *added] for line in message["lines"]]
        assert seqs == sorted(set(seqs))  # in order, no repeat

        world.manager.stop(server_id)
        while (message := ws.receive_json())["live"]:
            pass
        assert message["run"] == 1  # the stopped run stays on screen


def test_a_reader_resumes_where_it_left_off(world: World) -> None:
    server_id = world.server()
    hub = _hub(world)
    hub.begin(server_id)
    hub.append(server_id, "un")
    with _connect(world, server_id) as ws:
        first = ws.receive_json()
    hub.append(server_id, "deux")
    hub.append(server_id, "trois")

    with _connect(world, server_id, run=first["run"], after=first["after"]) as ws:
        resumed = ws.receive_json()

    assert resumed["type"] == "lines" and _texts([resumed]) == ["deux", "trois"]
    assert resumed["after"] == resumed["lines"][-1]["seq"]


def test_a_reader_of_another_run_gets_a_snapshot(world: World) -> None:
    server_id = world.server()
    hub = _hub(world)
    hub.begin(server_id)
    hub.append(server_id, "ancien")
    hub.end(server_id)
    hub.begin(server_id)
    hub.append(server_id, "nouveau")

    with _connect(world, server_id, run=1, after=1) as ws:
        message = ws.receive_json()

    assert message["type"] == "snapshot" and message["run"] == 2
    assert _texts([message]) == ["nouveau"]


def test_a_new_run_resets_connected_readers(world: World) -> None:
    server_id = world.server()
    hub = _hub(world)
    hub.begin(server_id)
    hub.append(server_id, "avant")
    hub.end(server_id)

    with _connect(world, server_id) as ws:
        assert ws.receive_json()["run"] == 1
        hub.begin(server_id)
        hub.append(server_id, "après")
        messages = _until_text(ws, "après")

    assert messages[-1]["type"] == "snapshot" and messages[-1]["run"] == 2
    assert _texts([messages[-1]]) == ["après"]


def test_large_output_is_sent_in_batches(world: World) -> None:
    server_id = world.server()
    hub = _hub(world)
    hub.begin(server_id)
    for index in range(MAX_BATCH * 2 + 10):
        hub.append(server_id, f"ligne {index}")

    with _connect(world, server_id) as ws:
        messages = [ws.receive_json() for _ in range(3)]

    assert [message["type"] for message in messages] == ["snapshot", "lines", "lines"]
    assert [len(message["lines"]) for message in messages] == [MAX_BATCH, MAX_BATCH, 10]
    assert messages[0]["after"] == messages[0]["lines"][-1]["seq"]  # resumable mid-way
    assert _texts(messages) == [f"ligne {index}" for index in range(MAX_BATCH * 2 + 10)]


def test_deleting_the_server_forgets_its_output(world: World) -> None:
    server_id = world.server()
    hub = _hub(world)
    hub.begin(server_id)
    hub.append(server_id, "adieu")
    hub.end(server_id)

    with _connect(world, server_id) as ws:
        assert _texts([ws.receive_json()]) == ["adieu"]
        response = world.client.delete(f"/api/v1/servers/{server_id}", params={"confirm": "Survie"})
        assert response.status_code == 204
        cleared = ws.receive_json()

    assert cleared["type"] == "snapshot" and cleared["source"] == "none"
    assert cleared["lines"] == [] and hub.lines(server_id) == []


# --------------------------------------------------------------------------- earlier runs


def test_a_server_not_run_since_startup_shows_its_last_log(world: World) -> None:
    server_id = world.server()
    logs = world.folder(server_id) / "logs"
    logs.mkdir()
    (logs / "latest.log").write_bytes(
        b"[12:00:00] [Server thread/INFO]: \x1b[32mDone\x1b[0m (3.2s)!\r\n"
        b"[12:05:00] [Server thread/INFO]: Stopping the server \xc3\xa9\r\n"
    )

    with _connect(world, server_id) as ws:
        message = ws.receive_json()

    assert message["type"] == "snapshot" and message["source"] == "log_file"
    assert message["run"] == 0 and not message["live"]
    assert _texts([message]) == [
        "[12:00:00] [Server thread/INFO]: Done (3.2s)!",
        "[12:05:00] [Server thread/INFO]: Stopping the server é",
    ]


def test_a_new_server_has_nothing_to_show_until_it_starts(world: World) -> None:
    server_id = world.server()

    with _connect(world, server_id) as ws:
        empty = ws.receive_json()
        world.manager.start(server_id)
        messages = _until_text(ws, "Done")

    assert empty["type"] == "snapshot" and empty["source"] == "none" and empty["lines"] == []
    assert messages[0]["type"] == "snapshot" and messages[0]["source"] == "memory"


def test_log_tail_reads_only_the_end_of_the_file(tmp_path: Path) -> None:
    path = tmp_path / "latest.log"
    path.write_text("".join(f"ligne {index}\n" for index in range(1000)), encoding="utf-8")

    assert log_tail(path, max_lines=3) == ["ligne 997", "ligne 998", "ligne 999"]
    tail = log_tail(path, max_bytes=100)
    assert tail[-1] == "ligne 999" and all(line.startswith("ligne ") for line in tail)
    assert len(tail) < 100 // len("ligne 999")  # the cut first line is dropped


def test_log_tail_of_an_old_windows_log_and_of_no_file(tmp_path: Path) -> None:
    path = tmp_path / "latest.log"
    path.write_bytes("Préparation\tdu monde".encode("cp1252"))

    assert log_tail(path) == ["Préparation    du monde"]
    assert log_tail(tmp_path / "absent.log") == []


# --------------------------------------------------------------------------- refusals


@pytest.mark.parametrize("server_id", [MISSING, "pas-un-id"])
def test_unknown_server(world: World, server_id: str) -> None:
    with _connect(world, server_id) as ws:
        message = ws.receive_json()
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()

    assert message["type"] == "error" and message["code"] == "server_not_found"
    assert closed.value.code == NOT_FOUND_CLOSE_CODE


def test_a_foreign_page_cannot_read_the_console(world: World) -> None:
    server_id = world.server()

    with (
        pytest.raises(WebSocketDisconnect) as refused,
        world.client.websocket_connect(
            f"/ws/servers/{server_id}/console",
            headers={**LOCAL, "Origin": "http://evil.example"},
        ),
    ):
        pass

    assert refused.value.code == 1008
