"""Read and write NBT, Minecraft's binary format, as plain values and the kinds below."""

import struct
from typing import Any


class Byte(int):
    pass


class Short(int):
    pass


class Long(int):
    pass


class Float(float):
    """On four bytes; a plain float takes eight."""


class Ints(bytes):
    """An array of int, already in big-endian order."""


class Longs(bytes):
    """An array of long, already in big-endian order."""


class Raw(bytes):
    """A compound that is already encoded: the same one is often written many times."""


def _text(value: str) -> bytes:
    data = value.encode()
    return struct.pack(">H", len(data)) + data


def _encode(value: object) -> tuple[int, bytes]:
    """The kind of a value, and its bytes without its name."""
    match value:
        case Byte():
            return 1, struct.pack(">b", value)
        case Short():
            return 2, struct.pack(">h", value)
        case Long():
            return 4, struct.pack(">q", value)
        case int():
            return 3, struct.pack(">i", value)
        case Float():
            return 5, struct.pack(">f", value)
        case float():
            return 6, struct.pack(">d", value)
        case Raw():
            return 10, value
        case Ints():
            return 11, struct.pack(">i", len(value) // 4) + value
        case Longs():
            return 12, struct.pack(">i", len(value) // 8) + value
        case bytes():
            return 7, struct.pack(">i", len(value)) + value
        case str():
            return 8, _text(value)
        case list():
            items = [_encode(item) for item in value]
            kinds = {kind for kind, _ in items} or {0}
            if len(kinds) > 1:
                raise TypeError("An NBT list holds one kind of values.")
            return 9, struct.pack(">bi", *kinds, len(items)) + b"".join(d for _, d in items)
        case dict():
            return 10, compound(value)
    raise TypeError(f"No NBT kind for {type(value).__name__}.")


def compound(fields: dict[str, object]) -> Raw:
    out = bytearray()
    for name, value in fields.items():
        kind, data = _encode(value)
        out += bytes([kind]) + _text(name) + data
    return Raw(out + b"\0")


def root(fields: dict[str, object]) -> bytes:
    """A whole file, before its compression."""
    return b"\x0a\0\0" + compound(fields)


_MAX_DEPTH = 32
_FIXED = {1: ">b", 2: ">h", 3: ">i", 4: ">q", 5: ">f", 6: ">d"}
_CLASSES = {1: Byte, 2: Short, 3: int, 4: Long, 5: Float, 6: float}


class _Reader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.at = 0

    def take(self, size: int) -> bytes:
        if size < 0 or self.at + size > len(self.data):
            raise ValueError("Truncated NBT.")
        self.at += size
        return self.data[self.at - size : self.at]

    def number(self, form: str) -> Any:
        return struct.unpack(form, self.take(struct.calcsize(form)))[0]

    def text(self) -> str:
        return self.take(self.number(">H")).decode()

    def value(self, kind: int, depth: int) -> Any:
        if depth > _MAX_DEPTH:
            raise ValueError("NBT nested too deep.")
        if kind in _FIXED:
            return _CLASSES[kind](self.number(_FIXED[kind]))
        match kind:
            case 7:
                return self.take(self.number(">i"))
            case 8:
                return self.text()
            case 9:
                child, size = self.number(">b"), self.number(">i")
                if child == 0 and size > 0:
                    raise ValueError("Not an NBT list.")
                return [self.value(child, depth + 1) for _ in range(size)]
            case 10:
                fields: dict[str, Any] = {}
                while child := self.number(">b"):
                    name = self.text()
                    fields[name] = self.value(child, depth + 1)
                return fields
            case 11:
                return Ints(self.take(4 * self.number(">i")))
            case 12:
                return Longs(self.take(8 * self.number(">i")))
        raise ValueError("Unknown NBT kind.")


def read(data: bytes) -> dict[str, Any]:
    """A whole file; ``root`` writes it back. ValueError if it is not one."""
    reader = _Reader(data)
    if reader.number(">b") != 10:
        raise ValueError("NBT starts with a compound.")
    reader.text()
    fields: dict[str, Any] = reader.value(10, 0)
    return fields
