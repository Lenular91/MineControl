"""The words of Minecraft's protocol, as far as a robot needs them.

The numbers of the packets change with each version. They are never written here: the test server's own jar gives them
(``numbers``), so the robots follow a new version of Minecraft by themselves as long as the shape of a packet stays.
"""

import json
import struct
import subprocess
import zipfile
from pathlib import Path

REPORTS = "robots-reports"


def numbers(server: Path, java: str) -> dict:
    """The packets and the registries of the version this server runs, asked once to Mojang's jar."""
    out = server / REPORTS
    version = json.loads(zipfile.ZipFile(server / "server.jar").read("version.json"))
    done = out / "version"
    if not done.is_file() or done.read_text() != version["id"]:
        jar = next((server / "cache").glob(f"mojang_{version['id']}.jar"))
        order = [java, "-DbundlerMainClass=net.minecraft.data.Main", "-jar", str(jar.resolve())]
        out.mkdir(exist_ok=True)
        subprocess.run([*order, "--reports", "--output", str(out.resolve())], cwd=out, check=True, capture_output=True)
        done.write_text(version["id"])
    packets = json.loads((out / "reports/packets.json").read_text("utf-8"))
    registries = json.loads((out / "reports/registries.json").read_text("utf-8"))
    entries = registries["minecraft:entity_type"]["entries"]
    return {
        "protocol": version["protocol_version"],
        "send": {
            (state, name[10:]): one["protocol_id"]
            for state, sides in packets.items()
            for name, one in sides.get("serverbound", {}).items()
        },
        "receive": {
            state: {one["protocol_id"]: name[10:] for name, one in sides.get("clientbound", {}).items()}
            for state, sides in packets.items()
        },
        "entities": {one["protocol_id"]: name[10:] for name, one in entries.items()},
    }


def varint(n: int) -> bytes:
    n &= 0xFFFFFFFF
    out = b""
    while True:
        byte = n & 127
        n >>= 7
        if not n:
            return out + bytes([byte])
        out += bytes([byte | 128])


def string(text: str) -> bytes:
    data = text.encode()
    return varint(len(data)) + data


def block(x: int, y: int, z: int) -> bytes:
    place = ((x & 0x3FFFFFF) << 38) | ((z & 0x3FFFFFF) << 12) | (y & 0xFFF)
    return struct.pack(">Q", place)


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.at = 0

    def bytes(self, n: int) -> bytes:
        found = self.data[self.at : self.at + n]
        self.at += n
        return found

    def one(self, kind: str):
        return struct.unpack(">" + kind, self.bytes(struct.calcsize(">" + kind)))[0]

    def varint(self) -> int:
        found = shift = 0
        while True:
            byte = self.bytes(1)[0]
            found |= (byte & 127) << shift
            shift += 7
            if not byte & 128:
                return found - (1 << 32) if found >> 31 else found

    def string(self) -> str:
        return self.bytes(self.varint()).decode()

    def nbt(self, kind: int | None = None):
        if kind is None:
            kind = self.one("B")
        if kind == 0:
            return None
        if kind in (1, 2, 3, 4, 5, 6):
            return self.one(" bhiqfd"[kind])
        if kind == 7:
            return self.bytes(self.one("i"))
        if kind == 8:
            return self.bytes(self.one("H")).decode("utf8", "replace")
        if kind == 9:
            inner = self.one("B")
            return [self.nbt(inner) for _ in range(self.one("i"))]
        if kind == 10:
            found = {}
            while inner := self.one("B"):
                name = self.bytes(self.one("H")).decode()
                found[name] = self.nbt(inner)
            return found
        many = self.one("i")
        return struct.unpack(f">{many}{'iq'[kind - 11]}", self.bytes(many * (4 if kind == 11 else 8)))

    def file(self) -> dict:
        """The whole of a file, or of a chunk: its first name says nothing."""
        self.at += 1
        self.bytes(self.one("H"))
        return self.nbt(10)


def text(component) -> str:
    """What a player would read."""
    if component is None:
        return ""
    if isinstance(component, list):
        return "".join(map(text, component))
    if isinstance(component, dict):
        said = component.get("text", component.get("translate", component.get("keybind", component.get("", ""))))
        return text(said) + text(component.get("extra", []))
    return str(component)
