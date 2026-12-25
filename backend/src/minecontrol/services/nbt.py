"""Write NBT, Minecraft's binary format: only the kinds of values the shipped map needs."""

import struct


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
