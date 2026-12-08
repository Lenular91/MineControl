"""Minimal UPnP IGD client: open a server's port on the box (ADR 0032).

Only what MineControl needs from the Internet Gateway Device protocol:
discovery (SSDP), the public address, and TCP port mappings. The box is only
ever contacted on the local network; its XML is small, without DOCTYPE, and
parsed with the standard library.
"""

import ipaddress
import select
import socket
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree
from xml.sax.saxutils import escape

import httpx2
import psutil

from minecontrol.services.errors import ServiceError

SSDP_ADDRESS = ("239.255.255.250", 1900)
SEARCH_TARGETS = (
    "urn:schemas-upnp-org:device:InternetGatewayDevice:1",
    "urn:schemas-upnp-org:device:InternetGatewayDevice:2",
)
WAN_SERVICES = ("WANIPConnection", "WANPPPConnection")
MAX_XML_BYTES = 64 * 1024
REQUEST_TIMEOUT_SECONDS = 5.0
PORT_ATTEMPTS = 21  # the server's port, then the next 20
LEASE_SECONDS = 3600
# UPnP error codes
NO_SUCH_ENTRY = 714
INVALID_INDEX = 713
CONFLICT = 718
ONLY_PERMANENT_LEASES = 725
_SHARED = ipaddress.ip_network("100.64.0.0/10")  # carrier-grade NAT


class UpnpError(ServiceError):
    pass


class _SoapFaultError(Exception):
    def __init__(self, code: int | None) -> None:
        super().__init__(f"UPnP error {code}")
        self.code = code


@dataclass(frozen=True)
class Gateway:
    control_url: str
    service_type: str
    local_ip: str  # this PC's address on the box's network


@dataclass(frozen=True)
class Mapping:
    external_port: int
    internal_client: str
    internal_port: int
    description: str


def lan_client() -> httpx2.Client:
    """For the box only: no proxy, no redirect, short timeouts."""
    return httpx2.Client(timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=False, trust_env=False)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_xml(data: bytes) -> ElementTree.Element | None:
    if len(data) > MAX_XML_BYTES or b"<!DOCTYPE" in data.upper():
        return None
    try:
        return ElementTree.fromstring(data)  # noqa: S314 - small, DOCTYPE refused above
    except ElementTree.ParseError:
        return None


def _is_lan_address(host: str | None) -> bool:
    try:
        address = ipaddress.ip_address(host or "")
    except ValueError:
        return False
    return (
        address.version == 4
        and address.is_private
        and not address.is_loopback
        and not address.is_link_local
    )


def parse_ssdp(response: bytes) -> str | None:
    """The LOCATION header of an SSDP answer."""
    for line in response.decode("latin-1").split("\r\n")[1:]:
        name, _, value = line.partition(":")
        if name.strip().lower() == "location" and value.strip():
            return value.strip()
    return None


def parse_description(xml: bytes, base_url: str) -> tuple[str, str] | None:
    """(control URL, service type) of the WAN connection service, if any."""
    root = _parse_xml(xml)
    if root is None:
        return None
    for service in root.iter():
        if _local_name(service.tag) != "service":
            continue
        fields = {_local_name(child.tag): (child.text or "").strip() for child in service}
        service_type = fields.get("serviceType", "")
        control = fields.get("controlURL", "")
        if control and any(f":service:{name}:" in service_type for name in WAN_SERVICES):
            return urljoin(base_url, control), service_type
    return None


def _local_ip_towards(host: str) -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect((host, 1900))  # no packet sent: only picks the route
        address: str = probe.getsockname()[0]
        return address


def gateway_from_location(
    location: str, client: httpx2.Client, local_ip: str | None = None
) -> Gateway | None:
    """The box described at ``location``, if it is on the local network and usable."""
    parts = urlsplit(location)
    if parts.scheme != "http" or not _is_lan_address(parts.hostname):
        return None
    try:
        with client.stream("GET", location) as response:
            if response.status_code != 200:
                return None
            data = b""
            for chunk in response.iter_bytes():
                data += chunk
                if len(data) > MAX_XML_BYTES:
                    return None
    except httpx2.HTTPError:
        return None
    found = parse_description(data, location)
    if found is None:
        return None
    control_url, service_type = found
    if not _is_lan_address(urlsplit(control_url).hostname):
        return None
    box = parts.hostname or ""
    return Gateway(control_url, service_type, local_ip or _local_ip_towards(box))


def lan_addresses(interfaces: dict[str, list[Any]] | None = None) -> list[str]:
    """This PC's IPv4 addresses on a local network (no VPN, no link-local)."""
    found: list[str] = []
    cards = psutil.net_if_addrs() if interfaces is None else interfaces
    for addresses in cards.values():
        for item in addresses:
            if item.family == socket.AF_INET and _is_lan_address(item.address):
                found.append(item.address)
    return found


def _search(timeout: float) -> list[tuple[str, str]]:
    """(LOCATION, local address) of the boxes answering, asked on each LAN card.

    Windows sends multicast through a single card, often a VPN's (Tailscale,
    Radmin): the search is sent from each local address instead.
    """
    sockets: list[tuple[socket.socket, str]] = []
    found: list[tuple[str, str]] = []
    try:
        for local in lan_addresses():
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            sockets.append((sock, local))
            try:
                sock.bind((local, 0))
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(local))
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
                for target in SEARCH_TARGETS:
                    message = (
                        "M-SEARCH * HTTP/1.1\r\n"
                        f"HOST: {SSDP_ADDRESS[0]}:{SSDP_ADDRESS[1]}\r\n"
                        'MAN: "ssdp:discover"\r\n'
                        "MX: 2\r\n"
                        f"ST: {target}\r\n\r\n"
                    )
                    sock.sendto(message.encode("ascii"), SSDP_ADDRESS)
            except OSError:
                continue  # card down or refusing multicast: the others may answer
        locals_by_socket = dict(sockets)
        deadline = time.monotonic() + timeout
        while sockets and (left := deadline - time.monotonic()) > 0:
            ready, _, _ = select.select([sock for sock, _ in sockets], [], [], min(left, 0.3))
            for sock in ready:
                try:
                    data, _ = sock.recvfrom(4096)
                except OSError:
                    continue
                location = parse_ssdp(data)
                answer = (location, locals_by_socket[sock]) if location else None
                if answer and answer not in found:
                    found.append(answer)
    finally:
        for sock, _ in sockets:
            sock.close()
    return found


def discover(client: httpx2.Client, timeout: float = 2.0) -> Gateway:
    """The box of this network, by SSDP; ``upnp_not_found`` if none answers."""
    try:
        locations = _search(timeout)
    except OSError:
        locations = []
    for location, local_ip in locations:
        gateway = gateway_from_location(location, client, local_ip)
        if gateway is not None:
            return gateway
    raise UpnpError(
        "upnp_not_found",
        "Aucune box compatible UPnP n'a répondu. Activez l'UPnP dans l'interface de votre "
        "box (souvent dans Réseau ou NAT), puis réessayez.",
    )


class Igd:
    def __init__(self, gateway: Gateway, client: httpx2.Client) -> None:
        self.gateway = gateway
        self.client = client

    def _call(self, action: str, **arguments: object) -> dict[str, str]:
        service = self.gateway.service_type
        body = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in arguments.items())
        envelope = (
            '<?xml version="1.0"?>'
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
            f'<s:Body><u:{action} xmlns:u="{service}">{body}</u:{action}></s:Body>'
            "</s:Envelope>"
        )
        try:
            response = self.client.post(
                self.gateway.control_url,
                content=envelope.encode("utf-8"),
                headers={
                    "Content-Type": 'text/xml; charset="utf-8"',
                    "SOAPAction": f'"{service}#{action}"',
                },
            )
        except httpx2.HTTPError as exc:
            raise UpnpError("upnp_failed", "La box ne répond plus.") from exc
        root = _parse_xml(response.content)
        if response.status_code != 200:
            code = None
            if root is not None:
                for element in root.iter():
                    if _local_name(element.tag) == "errorCode" and (element.text or "").isdigit():
                        code = int(element.text or "0")
            raise _SoapFaultError(code)
        if root is None:
            raise UpnpError("upnp_failed", "La box a envoyé une réponse illisible.")
        return {
            _local_name(element.tag): (element.text or "").strip()
            for element in root.iter()
            if _local_name(element.tag).startswith("New")
        }

    def _failed(self, fault: _SoapFaultError) -> UpnpError:
        return UpnpError("upnp_failed", f"La box a refusé (erreur UPnP {fault.code}).")

    def external_ip(self) -> str:
        try:
            address = self._call("GetExternalIPAddress").get("NewExternalIPAddress", "")
        except _SoapFaultError as fault:
            raise self._failed(fault) from None
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError:
            parsed = None
        if parsed is None or parsed.is_private or parsed in _SHARED or not parsed.is_global:
            raise UpnpError(
                "upnp_no_public_address",
                "Votre connexion n'a pas d'adresse publique (connexion partagée, 4G/5G…) : "
                "vos amis ne peuvent pas vous rejoindre directement.",
            )
        return address

    def mapping_owner(self, external_port: int) -> Mapping | None:
        try:
            found = self._call(
                "GetSpecificPortMappingEntry",
                NewRemoteHost="",
                NewExternalPort=external_port,
                NewProtocol="TCP",
            )
        except _SoapFaultError as fault:
            if fault.code in (NO_SUCH_ENTRY, None):
                return None
            raise self._failed(fault) from None
        return Mapping(
            external_port,
            found.get("NewInternalClient", ""),
            int(found.get("NewInternalPort") or 0),
            found.get("NewPortMappingDescription", ""),
        )

    def add(self, external_port: int, internal_port: int, description: str, lease: int) -> None:
        arguments = {
            "NewRemoteHost": "",
            "NewExternalPort": external_port,
            "NewProtocol": "TCP",
            "NewInternalPort": internal_port,
            "NewInternalClient": self.gateway.local_ip,
            "NewEnabled": 1,
            "NewPortMappingDescription": description,
            "NewLeaseDuration": lease,
        }
        try:
            self._call("AddPortMapping", **arguments)
        except _SoapFaultError as fault:
            if fault.code == ONLY_PERMANENT_LEASES and lease:
                self.add(external_port, internal_port, description, 0)
                return
            if fault.code == CONFLICT:
                raise
            raise self._failed(fault) from None

    def delete(self, external_port: int) -> None:
        try:
            self._call(
                "DeletePortMapping",
                NewRemoteHost="",
                NewExternalPort=external_port,
                NewProtocol="TCP",
            )
        except _SoapFaultError as fault:
            if fault.code != NO_SUCH_ENTRY:
                raise self._failed(fault) from None

    def mappings(self) -> list[Mapping]:
        found: list[Mapping] = []
        for index in range(256):
            try:
                entry = self._call("GetGenericPortMappingEntry", NewPortMappingIndex=index)
            except _SoapFaultError as fault:
                if fault.code in (INVALID_INDEX, NO_SUCH_ENTRY, None):
                    break
                raise self._failed(fault) from None
            if entry.get("NewProtocol", "TCP").upper() != "TCP":
                continue
            found.append(
                Mapping(
                    int(entry.get("NewExternalPort") or 0),
                    entry.get("NewInternalClient", ""),
                    int(entry.get("NewInternalPort") or 0),
                    entry.get("NewPortMappingDescription", ""),
                )
            )
        return found

    def open_port(self, internal_port: int, description: str) -> int:
        """Map the first usable external port from ``internal_port`` on; returns it."""
        taken = False  # by another device: the next ports are worth trying
        for external in range(internal_port, min(internal_port + PORT_ATTEMPTS, 65536)):
            owner = self.mapping_owner(external)
            if owner is not None and not (
                owner.internal_client == self.gateway.local_ip
                and owner.internal_port == internal_port
            ):
                taken = True
                continue  # another device, or another of this PC's ports
            try:
                self.add(external, internal_port, description, LEASE_SECONDS)
            except _SoapFaultError:
                continue  # taken in the meantime, or refused (see below)
            return external
        if not taken:
            # Free ports refused one after another: the box only allows some
            # ports, as a Freebox does on a shared IPv4 (a range per line).
            raise UpnpError(
                "upnp_port_refused",
                "La box refuse d'ouvrir ces ports alors qu'ils sont libres. Chez Free, "
                "une adresse IPv4 partagée n'autorise qu'une plage de ports : demandez "
                "une « IP fullstack » (gratuite) dans votre espace abonné, puis "
                "redémarrez la box.",
            )
        raise UpnpError(
            "upnp_port_unavailable",
            "Les ports proches de celui du serveur sont déjà utilisés sur la box.",
        )
