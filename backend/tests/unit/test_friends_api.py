"""Open to friends: the API (ADR 0032)."""

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from test_processes import World, until, world  # noqa: F401 - fixture
from test_remote_api import _enable, _login, local, tailscale  # noqa: F401 - fixtures

from minecontrol.api.v1.friends import get_allow_port
from minecontrol.services.firewall import FirewallError
from minecontrol.services.friends import FriendsAccess, whitelist_enabled
from minecontrol.services.upnp import Gateway, Mapping

UNKNOWN = "0" * 32


class Box:
    def __init__(self) -> None:
        self.gateway = Gateway("http://192.168.1.1/ctl", "urn:x:service:WANIPConnection:1", "1.2")
        self.table: dict[int, Mapping] = {}

    def external_ip(self) -> str:
        return "86.1.2.3"

    def open_port(self, internal_port: int, description: str) -> int:
        self.table[internal_port] = Mapping(internal_port, "1.2", internal_port, description)
        return internal_port

    def delete(self, external_port: int) -> None:
        self.table.pop(external_port, None)

    def mappings(self) -> list[Mapping]:
        return list(self.table.values())


def _friends(target: World) -> tuple[FriendsAccess, Box]:
    app: Any = target.client.app
    box = Box()
    friends = FriendsAccess(
        target.setup.database,
        lambda: box,
        whitelist=lambda sid: whitelist_enabled(app.state.layout, sid),
        run=lambda action: action(),
    )
    target.manager.start_listeners.append(friends.on_start)
    target.manager.exit_listeners.append(friends.on_exit)
    app.state.friends = friends
    return friends, box


def test_option_follows_the_server(world: World) -> None:  # noqa: F811
    _, box = _friends(world)
    server_id = world.server()
    url = f"/api/v1/servers/{server_id}/friends"

    assert world.client.get(url).json() == {
        "open_to_friends": False,
        "allow_public": False,
        "whitelist_enabled": False,
        "whitelist_empty": None,
        "state": "closed",
        "address": None,
        "external_port": None,
        "error_code": None,
        "error_message": None,
    }
    blocked = world.client.put(url, json={"open": True})
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "whitelist_required"
    assert box.table == {}
    turned_on = world.client.put(url, json={"open": True, "allow_public": True})
    assert turned_on.status_code == 200
    assert turned_on.json()["state"] == "closed"  # stopped: opened at its start
    assert world.client.get(f"/api/v1/servers/{server_id}").json()["open_to_friends"] is True

    world.manager.start(server_id)
    opened = world.client.get(url).json()
    assert (opened["state"], opened["address"]) == ("open", "86.1.2.3")

    turned_off = world.client.put(url, json={"open": False}).json()
    assert (turned_off["open_to_friends"], turned_off["state"]) == (False, "closed")
    assert box.table == {}
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)


def test_unknown_server(world: World) -> None:  # noqa: F811
    _friends(world)
    url = f"/api/v1/servers/{UNKNOWN}/friends"

    assert world.client.get(url).status_code == 404
    assert world.client.put(url, json={"open": True}).status_code == 404
    assert world.client.post(f"{url}/firewall").status_code == 404
    assert world.client.put(url, json={"open": "yes", "x": 1}).status_code == 422


def _firewall(client: TestClient, run: Callable[[str, int], None]) -> None:
    app: Any = client.app
    app.dependency_overrides[get_allow_port] = lambda: run


def test_firewall_rule(world: World) -> None:  # noqa: F811
    calls: list[tuple[str, int]] = []
    _firewall(world.client, lambda name, port: calls.append((name, port)))
    server_id = world.server()

    response = world.client.post(f"/api/v1/servers/{server_id}/friends/firewall")

    assert response.status_code == 204
    assert calls == [("Survie", 25565)]


def test_firewall_refused_by_the_user(world: World) -> None:  # noqa: F811
    def refuse(name: str, port: int) -> None:
        raise FirewallError("firewall_cancelled", "Autorisation refusée dans Windows.")

    _firewall(world.client, refuse)
    server_id = world.server()

    response = world.client.post(f"/api/v1/servers/{server_id}/friends/firewall")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "firewall_cancelled"


def test_firewall_is_local_only(local: TestClient) -> None:  # noqa: F811
    calls: list[tuple[str, int]] = []
    _firewall(local, lambda name, port: calls.append((name, port)))
    remote = _enable(local)
    _login(remote)

    response = remote.post(f"/api/v1/servers/{UNKNOWN}/friends/firewall")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "remote_local_only"
    assert calls == []


def test_private_port_closes_if_whitelist_disappears(world: World) -> None:  # noqa: F811
    friends, box = _friends(world)
    sid = world.server()
    props = world.folder(sid) / "server.properties"
    props.write_text("white-list=true\n", encoding="ascii")
    url = f"/api/v1/servers/{sid}/friends"
    assert world.client.put(url, json={"open": True}).status_code == 200
    friends.on_start(sid)
    assert box.table
    props.write_text("white-list=false\n", encoding="ascii")
    friends.check_access()
    assert box.table == {}
    assert friends.status(sid).error_code == "whitelist_required"
    friends.on_start(sid)
    assert box.table == {}


def test_friends_checks_only_an_enabled_and_readable_whitelist(world: World) -> None:  # noqa: F811
    _friends(world)
    sid = world.server()
    folder = world.folder(sid)
    url = f"/api/v1/servers/{sid}/friends"
    (folder / "server.properties").write_text("white-list=true\n", encoding="ascii")
    assert world.client.get(url).json()["whitelist_empty"] is True
    (folder / "white-list.txt").write_text("# players\nSteve\n", encoding="ascii")
    assert world.client.get(url).json()["whitelist_empty"] is False
    current = folder / "whitelist.json"
    current.write_text("[]", encoding="ascii")
    assert world.client.put(url, json={"open": True}).json()["whitelist_empty"] is True
    current.write_text('[{"name":"Alex"}]', encoding="ascii")
    body = world.client.get(url).json()
    assert body["whitelist_empty"] is False
    assert "Alex" not in str(body)
    current.write_text("not JSON", encoding="ascii")
    assert world.client.get(url).json()["whitelist_empty"] is None


def test_private_play_then_close_and_disable_whitelist(world: World) -> None:  # noqa: F811
    _, box = _friends(world)
    sid = world.server()
    world.manager.start(sid)
    until(lambda: any("Done" in line for line in world.manager.output(sid)))
    friends = f"/api/v1/servers/{sid}/friends"
    actions = f"/api/v1/servers/{sid}/players/actions"

    assert world.client.post(actions, json={"action": "whitelist_on"}).json()["applied"]
    assert world.client.get(friends).json()["whitelist_empty"] is True
    for change, empty in [("whitelist_add", False), ("whitelist_remove", True)]:
        result = world.client.post(actions, json={"action": change, "target": "Alex"})
        assert result.json()["applied"]
        assert world.client.get(friends).json()["whitelist_empty"] is empty

    assert world.client.put(friends, json={"open": True}).json()["state"] == "open"
    assert box.table
    disable = {"action": "whitelist_off"}
    denied = world.client.post(actions, json=disable)
    assert denied.status_code == 409 and denied.json()["error"]["code"] == "close_port_first"
    assert world.client.put(friends, json={"open": False}).json()["state"] == "closed"
    assert not box.table
    assert world.client.post(actions, json=disable).json()["applied"]
    assert world.client.get(friends).json()["whitelist_enabled"] is False
    refused = world.client.put(friends, json={"open": True})
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "whitelist_required"
    assert not box.table
