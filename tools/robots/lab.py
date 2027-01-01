"""A test server under orders: started by MineControl itself, questioned through RCON, watched in its log.

It never touches the servers somebody plays on: the data folder must be given, and the usual ones are refused.
"""

import json
import os
import random
import re
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from itertools import count
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend/src"))
sys.path.insert(0, str(ROOT / "tools/minigames"))
sys.dont_write_bytecode = True

import psutil  # noqa: E402
from jeux.liste import ALL, GAMES  # noqa: E402
from moteur import numeros  # noqa: E402
from player import Robot  # noqa: E402
from protocol import numbers  # noqa: E402

from minecontrol.core.config import default_data_dir  # noqa: E402
from minecontrol.services.rcon import RconClient, RconError  # noqa: E402

ARENAS = {g["id"]: dict(g, number=k, game=g.get("of", g["id"]), rule=g["game"]) for k, g in enumerate(ALL, 1)}
IN = "execute in minijeux:arenes run "
TROUBLE = re.compile(r"ERROR|Exception|Failed to|Couldn't|Unknown (?:function|command)|Incorrect argument|Can't keep up")
QUIET = re.compile(r"WorldEdit|look up profile|MinecraftClientHttp|moved too quickly|moved wrongly|Failed to (?:send|encode|deliver) packet|lost connection|ClosedChannel|Connection reset|ChunkEntitySlices|Mannequin\[")
PLACES = 60  # robots at once
PACK = "world/datapacks/minecontrol-minijeux"
PASSWORD = "robots-of-the-test-server"


class LabError(Exception):
    pass


def free_folder(data: Path) -> None:
    """A folder of tests, never one where somebody keeps their servers."""
    usual = default_data_dir().resolve()
    data = data.resolve()
    near = {usual, usual.with_name(usual.name + "-preview"), Path("/var/lib/minecontrol")}
    if data in near or any(one in data.parents for one in near):
        raise LabError(f"{data} holds real servers. Give the folder of a test profile (MINECONTROL_DATA_DIR).")
    if not (data / "servers").is_dir():
        raise LabError(f"{data} holds no server. See tools/robots/README.md.")


class Lab:
    def __init__(self, data: Path, server: str, port: int = 8797, memory: int = 2048):
        free_folder(data)
        self.data, self.server, self.api_port, self.memory = data.resolve(), server, port, memory
        self.home = self.data / "servers" / server
        self.log_file = self.home / "logs/latest.log"
        self.app: subprocess.Popen | None = None
        self._rcon = threading.local()
        self._seen = 0
        self.robots: list[Robot] = []
        self._names, self._family = count(1), "R" + "".join(random.choices("abcdefghijkmnpqrstuvwxyz", k=5))

    # ------------------------------------------------------------------ MineControl
    def call(self, method: str, path: str, body=None):
        data = None if body is None else json.dumps(body).encode()
        head = {"Content-Type": "application/json"}
        url = f"http://127.0.0.1:{self.api_port}/api/v1{path}"
        request = urllib.request.Request(url, method=method, data=data, headers=head)
        try:
            with urllib.request.urlopen(request, timeout=120) as answer:
                text = answer.read()
                return answer.status, json.loads(text) if text else None
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")

    @property
    def path(self) -> str:
        return f"/servers/{self.server}"

    def status(self) -> str:
        return self.call("GET", self.path)[1].get("status", "?")

    def open_app(self) -> None:
        kept = {k: v for k, v in os.environ.items() if not k.startswith("MINECONTROL_")}
        env = dict(kept, MINECONTROL_DATA_DIR=str(self.data), MINECONTROL_PORT=str(self.api_port), PYTHONUTF8="1")
        out = (self.data / "robots-app.log").open("wb")
        order = [sys.executable, "-m", "minecontrol"]
        self.app = subprocess.Popen(order, env=env, cwd=ROOT / "backend", stdout=out, stderr=subprocess.STDOUT)
        self.until(self._answers, 40, "MineControl does not answer")

    def _answers(self) -> bool:
        try:
            return self.call("GET", "/health")[0] == 200
        except OSError:
            return False

    def prepare(self) -> None:
        """Robots have no Minecraft account, and only this machine may come in."""
        path = self.home / "server.properties"
        kept = [line for line in path.read_text("utf-8").splitlines() if "=" in line]
        values = dict(line.split("=", 1) for line in kept)
        port = int(values.get("rcon.port") or 25575)
        values |= {
            "online-mode": "false",
            "server-ip": "127.0.0.1",
            "enable-rcon": "true",
            "rcon.ip": "127.0.0.1",
            "rcon.port": str(port),
            "rcon.password": PASSWORD,
            "broadcast-rcon-to-ops": "false",
            "max-players": str(PLACES),
            "pause-when-empty-seconds": "-1",
            "allow-flight": "true",  # a robot that waits in the air does not fall: it would be sent away
        }
        path.write_text("".join(f"{k}={v}\n" for k, v in values.items()), "utf-8", newline="\n")
        self.port, self.rcon_port = int(values["server-port"]), port

    def same_pack(self) -> None:
        """The games of this repository, even when they changed since the last test without a new revision."""
        with zipfile.ZipFile(ROOT / "backend/src/minecontrol/assets/minigames.zip") as bundle:
            head = f"files/{PACK}/data/"
            names = [n for n in bundle.namelist() if n.startswith(head) and not n.endswith("/")]
            files = [(self.home / n.removeprefix("files/"), n) for n in names]
            # one too many counts too: MineControl reads the arenas of a server from its files, and counts no round
            # when one of them has no settings
            there = {path for path in (self.home / PACK / "data").rglob("*") if path.is_file()}
            if there == {path for path, _ in files} and all(path.read_bytes() == bundle.read(n) for path, n in files):
                return
        mark = self.home / PACK / "minecontrol.json"
        if mark.is_file():
            said = json.loads(mark.read_text("utf-8"))
            mark.write_text(json.dumps(said | {"revision": said["revision"] - 1}), "utf-8")

    def start(self, update: bool = True) -> None:
        self.until(lambda: self.status() in ("stopped", "crashed"), 60, "the server is not stopped")
        if update:
            self.same_pack()
            state = self.call("GET", f"{self.path}/minigames")[1]
            if state.get("update_available"):
                code, said = self.call("POST", f"{self.path}/minigames/update")
                if code >= 300:
                    raise LabError(f"update refused: {said}")
        self.call("PATCH", self.path, {"memory_min_mb": 1024, "memory_max_mb": self.memory, "max_players": PLACES})
        self.prepare()
        java = next((self.data / "runtimes").glob("**/bin/java.exe" if os.name == "nt" else "**/bin/java"))
        self.numbers = numbers(self.home, str(java))
        code, said = self.call("POST", f"{self.path}/start", {})
        if code >= 300:
            raise LabError(f"start refused: {said}")
        self.until(self._ready, 180, "the server does not start")
        self._seen = 0
        self.troubles()

    def attach(self) -> None:
        """To a server that another run of this tool keeps open."""
        lines = (self.home / "server.properties").read_text("utf-8").splitlines()
        values = dict(line.split("=", 1) for line in lines if "=" in line)
        if values.get("rcon.password") != PASSWORD:
            raise LabError("this server was not started by the robots")
        self.port, self.rcon_port = int(values["server-port"]), int(values["rcon.port"])
        java = next((self.data / "runtimes").glob("**/bin/java.exe" if os.name == "nt" else "**/bin/java"))
        self.numbers = numbers(self.home, str(java))
        self.troubles()

    def _ready(self) -> bool:
        if self.status() in ("crashed", "error"):
            raise LabError("the server crashed while starting")
        try:
            return self.score(f"#{GAMES[0]['id']}_veille", "mj_n") is not None and self.score("#carte", "mj_n") is not None
        except (RconError, OSError):
            return False

    def stop(self) -> None:
        for robot in self.robots:
            robot.leave()
        self.robots = []
        if self.app is None:
            return
        try:
            self.call("POST", f"{self.path}/stop", {})
            self.until(lambda: self.status() in ("stopped", "crashed"), 90, "the server does not stop")
        finally:
            self.app.terminate()
            self.app.wait(30)
            self.app = None

    def die(self) -> None:
        """Java is killed at once, as when the power goes. Only the test server: the folder was checked."""
        off = {"restart_on_crash": False, "daily_restart_time": None, "start_with_app": False}
        self.call("PUT", f"{self.path}/reliability", off)
        java = self.java()
        java.kill()
        java.wait(20)
        for robot in self.robots:
            robot.leave()
        self.robots, self._rcon = [], threading.local()

    def java(self) -> psutil.Process:
        for process in psutil.process_iter(["name"]):
            if process.info["name"] in ("java.exe", "java"):
                try:
                    if Path(process.cwd()) == self.home:
                        return process
                except psutil.Error:
                    continue
        raise LabError("no Java process")

    def python(self) -> psutil.Process:
        """MineControl itself, whoever opened it."""
        for one in psutil.net_connections("tcp"):
            if one.status == psutil.CONN_LISTEN and one.laddr.port == self.api_port and one.pid:
                return psutil.Process(one.pid)
        raise LabError("MineControl is not open")

    # ------------------------------------------------------------------ the game's console
    def __call__(self, order: str) -> str:
        """One connection for each thread: a scenario never waits for another one."""
        client = getattr(self._rcon, "client", None)
        if client is None:
            client = self._rcon.client = RconClient(self.rcon_port, PASSWORD, timeout=60)
        return client.ask(order)

    def score(self, name: str, objective: str) -> int | None:
        found = re.search(r" has (-?\d+) ", self(f"scoreboard players get {name} {objective}"))
        return int(found[1]) if found else None

    def where(self, robot: Robot) -> int:
        """The number of an arena, 1000 more on its balcony, 0 in the lobby."""
        return self.score(robot.name, "mj_lieu") or 0

    def put(self, name: str, objective: str, value: int) -> None:
        self(f"scoreboard players set {name} {objective} {value}")

    def tags(self, robot: Robot) -> set[str]:
        return set(re.findall(r"\bmj_\w+", self(f"tag {robot.name} list")))

    def many(self, selector: str, where: str = "") -> int:
        found = re.search(r"Count: (\d+)", self(f"{where or IN}execute if entity {selector}"))
        return int(found[1]) if found else 0

    def nbt(self, robot: Robot, path: str = "") -> str:
        return self(f"data get entity {robot.name} {path}").partition("entity data: ")[2]

    def rows(self, robot: Robot, path: str, keys: tuple[str, ...]) -> str:
        """A list, one question for each value: RCON cuts a long answer after a hundred letters."""
        found = re.search(r"Count: (\d+)", self(f"execute if data entity {robot.name} {path}[]"))
        many = range(int(found[1]) if found else 0)
        return "; ".join(" ".join(self.nbt(robot, f"{path}[{k}].{key}") for key in keys) for k in many)

    def holds(self, robot: Robot, item: str) -> int:
        found = re.search(r"(\d+) (?:item|matching)|Found (\d+)", self(f"clear {robot.name} {item} 0"))
        return int(found[1] or found[2]) if found else 0

    def entity(self, robot: Robot, selector: str, where: str = "") -> int | None:
        """The number under which a robot sees something, of the arenas if nothing else is said."""
        found = re.search(r"\[I; ([-\d, ]+)\]", self(f"{where or IN}data get entity {selector} UUID"))
        if found is None:
            return None
        who = struct.pack(">iiii", *map(int, found[1].split(",")))
        robot.wait(lambda: robot.players.get(who) in robot.entities, 4)
        return robot.players.get(who)

    def place_of(self, selector: str) -> tuple[float, float, float] | None:
        found = re.search(r"\[(-?[\d.E-]+)d, (-?[\d.E-]+)d, (-?[\d.E-]+)d\]", self(f"{IN}data get entity {selector} Pos"))
        return (float(found[1]), float(found[2]), float(found[3])) if found else None

    def is_block(self, x: int, y: int, z: int, block: str) -> bool:
        return "passed" in self(f"{IN}execute if block {x} {y} {z} {block}")

    # ------------------------------------------------------------------ the log
    def lines(self) -> list[str]:
        return self.log_file.read_text("utf-8", "replace").splitlines()

    def troubles(self) -> list[str]:
        """What went wrong since the last call."""
        lines = self.lines()
        new, self._seen = lines[self._seen :], len(lines)
        return [line[:240] for line in new if TROUBLE.search(line) and not QUIET.search(line)]

    # ------------------------------------------------------------------ robots
    def robot(self, name: str | None = None) -> Robot:
        """A new player in the lobby. Its name was never seen, unless it is given."""
        name = name or f"{self._family}{next(self._names)}"
        robot = Robot(name, self.port, self.numbers)
        if not robot.wait(lambda: robot.placed or not robot.alive, 30) or not robot.alive:
            raise LabError(f"{name} cannot come in: {robot.events[-3:]}")
        self.robots.append(robot)
        self._mine().append(robot)
        self.until(lambda: "mj_hub" in self.tags(robot), 10, f"{name} is not welcomed in the lobby")
        time.sleep(1.2)
        return robot

    def crowd(self, many: int) -> list[Robot]:
        """Players who come in together."""
        with ThreadPoolExecutor(many) as pool:
            crew = list(pool.map(lambda _: self.robot(), range(many)))
        self._mine().extend(crew)
        return crew

    def _mine(self) -> list[Robot]:
        """The robots that this thread asked for."""
        if not hasattr(self._rcon, "robots"):
            self._rcon.robots = []
        return self._rcon.robots

    def dismiss(self) -> None:
        """This thread is done with its robots."""
        for robot in self._mine():
            robot.leave()
        gone = set(map(id, self._mine()))
        self.robots = [r for r in self.robots if id(r) not in gone]
        self._mine().clear()

    @staticmethod
    def until(ready, seconds: float, what: str, pause: float = 0.1) -> None:
        end = time.time() + seconds
        while time.time() < end:
            if ready():
                return
            time.sleep(pause)
        if not ready():
            raise LabError(f"{what} ({seconds} s)")


class Arena:
    """One arena, and what its scores say."""

    def __init__(self, lab: Lab, ident: str):
        self.lab, self.id = lab, ident
        self.sheet = ARENAS[ident]
        self.game: str = self.sheet["game"]
        self.number: int = self.sheet["number"]
        self.x: int = self.sheet["x"]
        self.word: str = self.sheet["arena"].lower()  # /<word> join

    def __repr__(self) -> str:
        return self.id

    def get(self, key: str) -> int | None:
        return self.lab.score(f"#{self.id}_{key}", "mj_n")

    def put(self, key: str, value: int) -> None:
        self.lab.put(f"#{self.id}_{key}", "mj_n", value)

    @property
    def phase(self) -> int:
        """0 open, 1 countdown, 2 a game, 3 its end."""
        return self.get("p") or 0

    @property
    def asleep(self) -> bool:
        return not self.get("veille")

    def here(self, robot: Robot) -> bool:
        return self.lab.where(robot) == self.number

    def watches(self, robot: Robot) -> bool:
        return self.lab.where(robot) == self.number + numeros.BALCONY

    def tp(self, robot: Robot, x: float, y: float, z: float, yaw: float = 0, pitch: float = 0, air: bool = False) -> None:
        """x from the middle of the arena, as the maps are drawn. ``air``: it does not stand on anything there."""
        robot.ground = not air
        before = robot.teleports
        self.lab(f"{IN}tp {robot.name} {self.x + x:.2f} {y:.2f} {z:.2f} {yaw} {pitch}")
        robot.wait(lambda: robot.teleports > before, 3)
        robot.move()
        time.sleep(0.06)

    def ask(self, robot: Robot) -> None:
        """A click on the arena in the window of its game."""
        self.lab(f'execute as {robot.name} at @s run function minijeux:veille/entre {{i:"{self.id}"}}')

    def enter(self, robots: list[Robot], seconds: float = 20) -> float:
        """By the way of a click on the window: an arena that sleeps wakes up. Returns how long it took.

        An arena that has just closed may refuse once: a player clicks again, and so do they.
        """
        start, asked = time.time(), 0.0
        while outside := [r for r in robots if not self.here(r)]:
            if time.time() - start > seconds:
                raise LabError(f"{self.id}: nobody comes in ({seconds} s), phase {self.phase}, awake {self.get('veille')}")
            if time.time() - asked > 4:
                asked = time.time()
                for robot in outside:
                    self.ask(robot)
            time.sleep(0.05)
        return time.time() - start

    def begin(self, robots: list[Robot], quick: bool = True, seconds: float = 45) -> None:
        """The countdown, or an operator who shortens it."""
        if quick:
            self.lab.until(lambda: self.phase >= 1, 8, f"{self.id}: no countdown")
            time.sleep(0.5)
            self.lab(f"op {robots[0].name}")
            time.sleep(0.2)
            robots[0].command(f"{self.word} advance")
            time.sleep(0.5)
            self.lab(f"deop {robots[0].name}")
        self.lab.until(lambda: self.phase == 2, seconds, f"{self.id}: the game does not start")
        time.sleep(0.4)
        for robot in robots:
            robot.move()
