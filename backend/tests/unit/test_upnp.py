"""Minimal UPnP IGD client (services/upnp.py), against a fake box."""

import re
import socket
from types import SimpleNamespace
from xml.sax.saxutils import escape

import httpx2
import pytest

from minecontrol.services.upnp import (
    MAX_XML_BYTES,
    Gateway,
    Igd,
    UpnpError,
    gateway_from_location,
    lan_addresses,
    parse_description,
    parse_ssdp,
)

SERVICE = "urn:schemas-upnp-org:service:WANIPConnection:1"
CONTROL = "http://192.168.1.1:5000/ctl/IPConn"
LOCAL = "192.168.1.20"

DESCRIPTION = f"""<?xml version="1.0"?>
<root xmlns="urn:schemas-upnp-org:device-1-0">
 <device><deviceType>urn:schemas-upnp-org:device:InternetGatewayDevice:1</deviceType>
  <deviceList><device><deviceList><device>
   <serviceList><service>
    <serviceType>{SERVICE}</serviceType>
    <controlURL>/ctl/IPConn</controlURL>
   </service></serviceList>
  </device></deviceList></device></deviceList>
 </device>
</root>""".encode()


def _envelope(action: str, values: dict[str, object]) -> str:
    body = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in values.items())
    return (
        '<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">'
        f'<s:Body><u:{action}Response xmlns:u="{SERVICE}">{body}</u:{action}Response>'
        "</s:Body></s:Envelope>"
    )


def _fault(code: int) -> httpx2.Response:
    xml = (
        '<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">'
        '<s:Body><s:Fault><detail><UPnPError xmlns="urn:schemas-upnp-org:control-1-0">'
        f"<errorCode>{code}</errorCode><errorDescription>x</errorDescription>"
        "</UPnPError></detail></s:Fault></s:Body></s:Envelope>"
    )
    return httpx2.Response(500, text=xml)


class FakeBox:
    """Port mappings of a box, answering the SOAP actions MineControl uses."""

    def __init__(self, external_ip: str = "86.1.2.3") -> None:
        self.external_ip = external_ip
        self.mappings: dict[int, dict[str, object]] = {}
        self.requests: list[tuple[str, dict[str, str]]] = []
        self.allowed: range | None = None  # ports this line may use (shared IPv4)

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        action = request.headers["SOAPAction"].strip('"').split("#")[1]
        args = dict(re.findall(r"<(New\w+)>([^<]*)</New\w+>", request.content.decode()))
        self.requests.append((action, args))
        if action == "GetExternalIPAddress":
            return httpx2.Response(
                200, text=_envelope(action, {"NewExternalIPAddress": self.external_ip})
            )
        if action == "AddPortMapping":
            port = int(args["NewExternalPort"])
            if self.allowed is not None and port not in self.allowed:
                return _fault(718)  # what a Freebox answers outside its port range
            current = self.mappings.get(port)
            if current and current["NewInternalClient"] != args["NewInternalClient"]:
                return _fault(718)
            self.mappings[port] = args
            return httpx2.Response(200, text=_envelope(action, {}))
        if action == "DeletePortMapping":
            if self.mappings.pop(int(args["NewExternalPort"]), None) is None:
                return _fault(714)
            return httpx2.Response(200, text=_envelope(action, {}))
        if action == "GetSpecificPortMappingEntry":
            found = self.mappings.get(int(args["NewExternalPort"]))
            if found is None:
                return _fault(714)
            return httpx2.Response(
                200,
                text=_envelope(
                    action,
                    {
                        "NewInternalPort": found["NewInternalPort"],
                        "NewInternalClient": found["NewInternalClient"],
                        "NewPortMappingDescription": found["NewPortMappingDescription"],
                    },
                ),
            )
        if action == "GetGenericPortMappingEntry":
            entries = sorted(self.mappings.items())
            index = int(args["NewPortMappingIndex"])
            if index >= len(entries):
                return _fault(713)
            port, found = entries[index]
            return httpx2.Response(
                200,
                text=_envelope(
                    action,
                    {
                        "NewExternalPort": port,
                        "NewProtocol": "TCP",
                        "NewInternalPort": found["NewInternalPort"],
                        "NewInternalClient": found["NewInternalClient"],
                        "NewPortMappingDescription": found["NewPortMappingDescription"],
                    },
                ),
            )
        return _fault(401)

    def igd(self) -> Igd:
        client = httpx2.Client(transport=httpx2.MockTransport(self.handler))
        return Igd(Gateway(CONTROL, SERVICE, LOCAL), client)


def test_parse_ssdp_location() -> None:
    response = (
        b"HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=120\r\n"
        b"location: http://192.168.1.1:5000/rootDesc.xml\r\nST: x\r\n\r\n"
    )
    assert parse_ssdp(response) == "http://192.168.1.1:5000/rootDesc.xml"
    assert parse_ssdp(b"HTTP/1.1 200 OK\r\n\r\n") is None


def test_parse_description_finds_wan_ip_connection() -> None:
    found = parse_description(DESCRIPTION, "http://192.168.1.1:5000/rootDesc.xml")
    assert found == (CONTROL, SERVICE)


def test_parse_description_finds_wan_ppp_connection() -> None:
    ppp = DESCRIPTION.replace(b"WANIPConnection", b"WANPPPConnection")
    found = parse_description(ppp, "http://192.168.1.1:5000/rootDesc.xml")
    assert found == (CONTROL, SERVICE.replace("WANIP", "WANPPP"))


def test_parse_description_without_wan_service() -> None:
    assert parse_description(b"<root><device/></root>", "http://192.168.1.1/") is None


def test_external_ip() -> None:
    assert FakeBox().igd().external_ip() == "86.1.2.3"


@pytest.mark.parametrize("address", ["100.72.1.2", "192.168.1.1", "10.0.0.1", "", "nonsense"])
def test_private_or_shared_external_ip_is_refused(address: str) -> None:
    with pytest.raises(UpnpError) as raised:
        FakeBox(address).igd().external_ip()
    assert raised.value.code == "upnp_no_public_address"


def test_add_sends_the_right_soap() -> None:
    box = FakeBox()
    box.igd().add(25565, 25565, "MineControl abcdef12", 3600)
    action, args = box.requests[-1]
    assert action == "AddPortMapping"
    assert args == {
        "NewRemoteHost": "",
        "NewExternalPort": "25565",
        "NewProtocol": "TCP",
        "NewInternalPort": "25565",
        "NewInternalClient": LOCAL,
        "NewEnabled": "1",
        "NewPortMappingDescription": "MineControl abcdef12",
        "NewLeaseDuration": "3600",
    }


def test_open_port_takes_the_server_port_when_free() -> None:
    box = FakeBox()
    assert box.igd().open_port(25565, "MineControl abcdef12") == 25565
    assert 25565 in box.mappings


def test_taken_port_moves_to_the_next() -> None:
    box = FakeBox()
    box.mappings[25565] = {
        "NewInternalClient": "192.168.1.50",
        "NewInternalPort": "25565",
        "NewPortMappingDescription": "other PC",
    }
    assert box.igd().open_port(25565, "MineControl abcdef12") == 25566
    assert box.mappings[25566]["NewInternalPort"] == "25565"
    assert box.mappings[25565]["NewInternalClient"] == "192.168.1.50"  # untouched


def test_own_mapping_is_reused() -> None:
    box = FakeBox()
    igd = box.igd()
    first = igd.open_port(25565, "MineControl abcdef12")
    assert igd.open_port(25565, "MineControl abcdef12") == first
    assert len(box.mappings) == 1


def test_no_free_port() -> None:
    box = FakeBox()
    for port in range(25565, 25586):
        box.mappings[port] = {
            "NewInternalClient": "192.168.1.50",
            "NewInternalPort": str(port),
            "NewPortMappingDescription": "other",
        }
    with pytest.raises(UpnpError) as raised:
        box.igd().open_port(25565, "MineControl abcdef12")
    assert raised.value.code == "upnp_port_unavailable"


def test_free_port_refused_by_the_box() -> None:
    """Shared IPv4 (Free): free ports outside the line's range are refused with 718."""
    box = FakeBox()
    box.allowed = range(40000, 50000)

    with pytest.raises(UpnpError) as raised:
        box.igd().open_port(25565, "MineControl abcdef12")

    assert raised.value.code == "upnp_port_refused"
    assert "IP fullstack" in raised.value.message


def test_refused_and_taken_ports_mean_taken() -> None:
    box = FakeBox()
    box.allowed = range(25565, 25566)
    box.mappings[25565] = {
        "NewInternalClient": "192.168.1.50",
        "NewInternalPort": "25565",
        "NewPortMappingDescription": "Console",
    }

    with pytest.raises(UpnpError) as raised:
        box.igd().open_port(25565, "MineControl abcdef12")

    assert raised.value.code == "upnp_port_unavailable"


def test_delete_and_list() -> None:
    box = FakeBox()
    igd = box.igd()
    igd.add(25565, 25565, "MineControl aaaaaaaa", 3600)
    igd.add(25570, 25570, "MineControl bbbbbbbb", 3600)
    assert [(m.external_port, m.description) for m in igd.mappings()] == [
        (25565, "MineControl aaaaaaaa"),
        (25570, "MineControl bbbbbbbb"),
    ]
    igd.delete(25565)
    igd.delete(25565)  # already gone: no error
    assert list(box.mappings) == [25570]


def test_box_errors_become_upnp_failed() -> None:
    igd = Igd(
        Gateway(CONTROL, SERVICE, LOCAL),
        httpx2.Client(transport=httpx2.MockTransport(lambda request: _fault(501))),
    )
    with pytest.raises(UpnpError) as raised:
        igd.add(25565, 25565, "MineControl x", 3600)
    assert raised.value.code == "upnp_failed"


def test_igd_outside_lan_is_ignored() -> None:
    client = httpx2.Client(
        transport=httpx2.MockTransport(lambda request: httpx2.Response(200, content=DESCRIPTION))
    )
    assert gateway_from_location("http://8.8.8.8/rootDesc.xml", client) is None
    assert gateway_from_location("file:///C:/x.xml", client) is None


def test_huge_description_is_refused() -> None:
    huge = DESCRIPTION + b" " * MAX_XML_BYTES
    client = httpx2.Client(
        transport=httpx2.MockTransport(lambda request: httpx2.Response(200, content=huge))
    )
    assert gateway_from_location("http://192.168.1.1:5000/rootDesc.xml", client) is None


def test_gateway_from_location_in_lan() -> None:
    client = httpx2.Client(
        transport=httpx2.MockTransport(lambda request: httpx2.Response(200, content=DESCRIPTION))
    )
    gateway = gateway_from_location("http://192.168.1.1:5000/rootDesc.xml", client, local_ip=LOCAL)
    assert gateway == Gateway(CONTROL, SERVICE, LOCAL)


def test_search_uses_each_lan_interface_only() -> None:
    """Windows sends multicast through one card, often a VPN's: each LAN card is asked."""
    ipv4, ipv6 = socket.AF_INET, socket.AF_INET6
    interfaces = {
        "Tailscale": [_address(ipv4, "169.254.83.107"), _address(ipv4, "100.72.1.2")],
        "Ethernet": [_address(ipv6, "fe80::1"), _address(ipv4, "192.168.1.172")],
        "Radmin VPN": [_address(ipv4, "26.117.89.112")],
        "Wi-Fi": [_address(ipv4, "10.0.0.5")],
        "Loopback": [_address(ipv4, "127.0.0.1")],
    }

    assert lan_addresses(interfaces) == ["192.168.1.172", "10.0.0.5"]


def _address(family: socket.AddressFamily, address: str) -> SimpleNamespace:
    return SimpleNamespace(family=family, address=address)
