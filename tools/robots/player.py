"""A robot: a real client of the test server, that clicks, walks, fights and reads like a player.

It knows nothing of the map: what a person would do with their eyes and their legs, a game's sheet (``games.py``) does by
placing the robot through the console, then by sending the real packets of the click, the blow, the jump or the block.
"""

import hashlib
import math
import queue
import socket
import struct
import threading
import time
import uuid
import zlib

from protocol import Reader, block, string, text, varint

KEYS = {"forward": 1, "back": 2, "left": 4, "right": 8, "jump": 16, "sneak": 32, "sprint": 64}
FACES = {0: (0.5, 0, 0.5), 1: (0.5, 1, 0.5), 2: (0.5, 0.5, 0), 3: (0.5, 0.5, 1), 4: (0, 0.5, 0.5), 5: (1, 0.5, 0.5)}


class Robot:
    def __init__(self, name: str, port: int, numbers: dict):
        self.name = name
        self.numbers = numbers
        self.port = port
        self.uuid = uuid.UUID(bytes=hashlib.md5(f"OfflinePlayer:{name}".encode()).digest(), version=3)
        self.events: list[tuple[float, str, object]] = []
        self.entities: dict[int, tuple] = {}
        self.players: dict[bytes, int] = {}
        self.where = [0.0, 0.0, 0.0, 0.0, 0.0]  # x, y, z, yaw, pitch
        self.placed = False
        self.teleports = 0
        self.ground = True
        self.window = None  # id, title, state, slots
        self.health = 20.0
        self.mode = None
        self.camera = None
        self.vehicle = None
        self.unread = 0  # packets it could not read: a sign that the protocol changed
        self.stubborn = False  # True: stays on the death screen
        self.lag = 0.0  # seconds that everything it says takes to arrive, as from a real house
        self._late: queue.Queue[tuple[float, int, bytes]] | None = None
        self.alive = True
        self._state = "login"
        self._limit = -1
        self._sequence = 0
        self._lock = threading.Lock()
        self._start = time.time()
        self._socket = socket.create_connection(("127.0.0.1", port), timeout=30)
        self._raw(0, varint(numbers["protocol"]) + string("127.0.0.1") + struct.pack(">H", port) + varint(2))
        self._raw(0, string(name) + self.uuid.bytes)
        threading.Thread(target=self._listen, daemon=True).start()
        threading.Thread(target=self._tick, daemon=True).start()

    # ------------------------------------------------------------------ the wire
    def _raw(self, number: int, data: bytes = b"") -> None:
        body = varint(number) + data
        if self._limit >= 0:
            small = len(body) < self._limit
            body = varint(0) + body if small else varint(len(body)) + zlib.compress(body)
        with self._lock:
            self._socket.sendall(varint(len(body)) + body)

    def send(self, name: str, data: bytes = b"") -> None:
        number = self.numbers["send"][self._state, name]
        if self.lag and self._late is None:
            self._late = queue.Queue()
            threading.Thread(target=self._deliver, args=(self._late,), daemon=True).start()
        if self._late is not None:
            self._late.put((time.time() + self.lag, number, data))  # always in order
            return
        try:
            self._raw(number, data)
        except OSError:
            self.alive = False

    def _deliver(self, late: queue.Queue) -> None:
        while self.alive:
            when, number, data = late.get()
            time.sleep(max(0.0, when - time.time()))
            try:
                self._raw(number, data)
            except OSError:
                self.alive = False

    def _read(self, n: int) -> bytes:
        found = b""
        while len(found) < n:
            part = self._socket.recv(n - len(found))
            if not part:
                raise EOFError
            found += part
        return found

    def _listen(self) -> None:
        try:
            while True:
                size = shift = 0
                while True:
                    byte = self._read(1)[0]
                    size |= (byte & 127) << shift
                    shift += 7
                    if not byte & 128:
                        break
                data = self._read(size)
                if self._limit >= 0:
                    reader = Reader(data)
                    long = reader.varint()
                    data = zlib.decompress(data[reader.at :]) if long else data[reader.at :]
                reader = Reader(data)
                name = self.numbers["receive"][self._state].get(reader.varint())
                try:
                    self._hear(name, reader)
                except (struct.error, IndexError, UnicodeDecodeError):
                    self.unread += 1
        except (EOFError, OSError):
            self.alive = False
            self.note("gone", "")

    def note(self, kind: str, what) -> None:
        self.events.append((round(time.time() - self._start, 2), kind, what))
        if len(self.events) > 6000:
            del self.events[:3000]

    def said(self, kind: str = "chat") -> list:
        return [what for _, k, what in list(self.events) if k == kind]

    def _hear(self, name: str | None, r: Reader) -> None:
        if self._state == "login":
            if name == "login_compression":
                self._limit = r.varint()
            elif name == "login_finished":
                self.send("login_acknowledged")
                self._state = "configuration"
                view = varint(0) + b"\1\x7f" + varint(1) + b"\0\1" + varint(0)
                self.send("client_information", string("fr_fr") + b"\x05" + view)
            elif name in ("login_disconnect", "hello"):
                self.note("refused", "online mode" if name == "hello" else r.string())
            return
        if name == "keep_alive":
            self.send(name, r.bytes(8))
        elif name == "ping":
            self.send("pong", r.bytes(4))
        elif name == "resource_pack_push":  # accepted, downloaded, loaded: the file itself is not fetched
            who = r.bytes(16)
            for step in (3, 4, 0):
                self.send("resource_pack", who + varint(step))
        elif name == "select_known_packs":
            self.send(name, r.data[r.at :])
        elif name == "finish_configuration":
            self.send(name)
            self._state = "play"
        elif name == "start_configuration":
            self.send("configuration_acknowledged")
            self._state = "configuration"
        elif name == "disconnect":
            self.note("kicked", text(r.nbt()))
        elif self._state == "play":
            self._play(name, r)

    def _play(self, name: str | None, r: Reader) -> None:
        if name in ("login", "respawn"):
            self.send("player_loaded")
            self.entities = {}
            self.note("world", name)
        elif name == "chunk_batch_finished":
            self.send("chunk_batch_received", struct.pack(">f", 20))
        elif name == "player_position":
            number = r.varint()
            values = [r.one("d") for _ in range(6)]
            yaw, pitch = r.one("f"), r.one("f")
            flags = r.one("i")
            here = [values[k] + (self.where[k] if flags >> k & 1 else 0) for k in range(3)]
            self.where = [
                *here,
                yaw + (self.where[3] if flags >> 3 & 1 else 0),
                pitch + (self.where[4] if flags >> 4 & 1 else 0),
            ]
            self.send("accept_teleportation", varint(number))
            self.move()
            self.placed = True
            self.teleports += 1
        elif name == "add_entity":
            number = r.varint()
            who = r.bytes(16)
            kind = self.numbers["entities"].get(r.varint())
            self.entities[number] = (kind, r.one("d"), r.one("d"), r.one("d"))
            self.players[who] = number
        elif name == "remove_entities":
            for _ in range(r.varint()):
                self.entities.pop(r.varint(), None)
        elif name == "open_screen":
            number = r.varint()
            r.varint()
            self.window = [number, text(r.nbt()), 0, b""]
            self.note("window", self.window[1])
        elif name == "container_set_content":
            number, state = r.varint(), r.varint()
            if self.window and self.window[0] == number:
                self.window[2:] = [state, r.data[r.at :]]
        elif name == "container_close":
            self.window = None
        elif name == "system_chat":
            said = text(r.nbt())
            self.note("bar" if r.one("?") else "chat", said)
        elif name == "set_action_bar_text":
            self.note("bar", text(r.nbt()))
        elif name in ("set_title_text", "set_subtitle_text"):
            self.note("title", text(r.nbt()))
        elif name == "set_health":
            self.health = r.one("f")
            if self.health <= 0:
                self.note("died", "")
                if not self.stubborn:
                    self.respawn()
        elif name == "set_camera":
            self.camera = r.varint()
        elif name == "game_event":
            event, value = r.one("B"), r.one("f")
            if event == 3:
                self.mode = ("survival", "creative", "adventure", "spectator")[int(value)]

    def _tick(self) -> None:
        while self.alive:
            time.sleep(0.05)
            if self._state == "play" and self.placed:
                self.send("client_tick_end")

    # ------------------------------------------------------------------ what a player does
    def leave(self) -> None:
        """The connection is cut, as when a game crashes."""
        self.alive = False
        try:
            self._socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self._socket.close()

    def respawn(self) -> None:
        self.send("client_command", varint(0))

    def move(self) -> None:
        self.send("move_player_pos_rot", struct.pack(">dddffB", *self.where, int(self.ground)))

    def go(self, x: float, y: float, z: float, ground: bool = True) -> None:
        """One step: the server refuses what is too far or in a wall."""
        self.where[:3] = [x, y, z]
        self.ground = ground
        self.move()

    def walk(self, x: float, z: float, y: float | None = None, speed: float = 0.2, seconds: float = 8) -> bool:
        start = time.time()
        while time.time() - start < seconds and self.alive:
            far = math.hypot(x - self.where[0], z - self.where[2])
            if far < 0.05:
                return True
            part = min(1, speed / far)
            up = self.where[1] if y is None else self.where[1] + (y - self.where[1]) * part
            self.go(self.where[0] + (x - self.where[0]) * part, up, self.where[2] + (z - self.where[2]) * part)
            time.sleep(0.05)
        return False

    def look(self, x: float, y: float, z: float) -> None:
        dx, dy, dz = x - self.where[0], y - (self.where[1] + 1.62), z - self.where[2]
        self.where[3] = math.degrees(math.atan2(-dx, dz))
        self.where[4] = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        self.move()

    def keys(self, *names: str) -> None:
        self.send("player_input", bytes([sum(KEYS[k] for k in names)]))

    def hold(self, slot: int) -> None:
        self.send("set_carried_item", struct.pack(">h", slot))

    def _next(self) -> bytes:
        self._sequence += 1
        return varint(self._sequence)

    def use(self, hand: int = 0) -> None:
        """A right click in the air. ``release`` lets the button go."""
        self.send("use_item", varint(hand) + self._next() + struct.pack(">ff", *self.where[3:]))

    def release(self) -> None:
        self.send("player_action", varint(5) + struct.pack(">q", 0) + b"\0" + self._next())

    def swing(self) -> None:
        self.send("swing", varint(0))

    def hit(self, entity: int) -> None:
        self.send("attack", varint(entity))
        self.swing()

    def stab(self) -> None:
        """The blow of a blade that reaches further than a sword."""
        self.send("player_action", varint(7) + struct.pack(">q", 0) + b"\0" + self._next())
        self.swing()

    def glide(self) -> None:
        """The jump key in the air, with wings on."""
        self.send("player_command", varint(0) + varint(6) + varint(0))

    def sprint(self, yes: bool = True) -> None:
        self.send("player_command", varint(0) + varint(1 if yes else 2) + varint(0))

    def shoot(self, seconds: float = 0.12) -> None:
        """A right click, held for some time."""
        self.use()
        time.sleep(seconds)
        self.release()
        time.sleep(0.12)

    def aim(self, x: float, y: float, z: float) -> None:
        self.look(x, y, z)
        time.sleep(0.12)

    def click_on(self, entity: int, sneak: bool = False) -> None:
        self.send("interact", varint(entity) + varint(0) + b"\0" + (b"\1" if sneak else b"\0"))

    def place(self, x: int, y: int, z: int, face: int = 1, hand: int = 0) -> None:
        """A right click on the face of a block: 0 below, 1 above, 2 north, 3 south, 4 west, 5 east."""
        spot = struct.pack(">fff", *FACES[face])
        self.send("use_item_on", varint(hand) + block(x, y, z) + varint(face) + spot + b"\0\0" + self._next())
        self.swing()

    def dig(self, x: int, y: int, z: int, seconds: float = 0.3, face: int = 1) -> None:
        self.send("player_action", varint(0) + block(x, y, z) + bytes([face]) + self._next())
        self.swing()
        if seconds:
            time.sleep(seconds)
            self.send("player_action", varint(2) + block(x, y, z) + bytes([face]) + self._next())

    def drop(self, whole: bool = True) -> None:
        self.send("player_action", varint(3 if whole else 4) + struct.pack(">q", 0) + b"\0" + self._next())

    def swap_hands(self) -> None:
        self.send("player_action", varint(6) + struct.pack(">q", 0) + b"\0" + self._next())

    def click(self, slot: int, button: int = 0, mode: int = 0) -> None:
        """In the window that is open, or in one's own bag."""
        number, state = (self.window[0], self.window[2]) if self.window else (0, 0)
        where = struct.pack(">hb", slot, button)
        self.send("container_click", varint(number) + varint(state) + where + varint(mode) + varint(0) + b"\0")

    def close(self) -> None:
        if self.window:
            self.send("container_close", varint(self.window[0]))
            self.window = None

    def command(self, order: str) -> None:
        self.send("chat_command", string(order))

    def wait(self, ready, seconds: float = 10) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            if ready():
                return True
            time.sleep(0.05)
        return bool(ready())

    def sees(self, other: "Robot") -> int | None:
        number = self.players.get(other.uuid.bytes)
        return number if number in self.entities else None
