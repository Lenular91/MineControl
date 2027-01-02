"""What one build writes: its temporary folder, and the lists that its steps complete one after the other."""

from pathlib import Path

from jeux.liste import ALL
from moteur.commun import NS
from rendu import pieces


class Site:
    def __init__(self, folder: Path, jars: Path, versions: dict[str, int]):
        self.folder, self.jars = folder, jars
        self.MAP, self.REVISION = versions["MAP"], versions["REVISION"]
        self.COURSE, self.WELLS_MAP = versions["COURSE"], versions["WELLS_MAP"]
        self.pack = folder / "world/datapacks/minecontrol-minijeux"
        self.fn = self.pack / f"data/{NS}/function"
        self.menus = folder / "plugins/zMenu"
        self.settings = {}  # the files of the plugins as they ship them: only our changes are stored
        # Drawn by « atelier.py »
        self.hub, self.spots = {}, {}  # the blocks of the lobby, and where its games stand
        self.laid_hub = None  # the structures of the lobby
        self.maps = {}  # what is known of each arena: see Map (atelier.py)
        self.pieces = {}  # the structures of each drawing
        self.parts, self.stats = [], {}  # the slices of all the drawings, in order; how many commands in each
        # What the data pack does, in the order of the steps that say it
        self.tick, self.sec = [], []  # at each tick, each second
        self.charge = []  # when the data pack is loaded
        self.deco = []  # when the signs of the lobby are put again
        self.sleep = []  # the end of « charge »
        self.duel_sec = []
        self.arena_tick = {
            g["id"]: [] for g in ALL
        }  # what only runs for the arenas that are awake (veille.py)
        self.arena_sec = {}
        self.own_sec = {}  # the second of the games that have rules of their own
        self.signs = {g["id"]: [] for g in ALL}  # what stands in each arena: put when it wakes up (veille.py)
        # The bars and the windows
        self.duel_bar = {}
        self.orders = {}  # what the players of a game may type: name -> command of zMenu
        self.windows = {}  # those a game draws itself: a function that takes the way to write a title
        self.sheets = {}  # every window has a background of its own (fenetres.py), sent with the pack
        self.letters = pieces.Font()  # those made of pieces share one font (pieces.py)
        self.lobby = None  # what the services shared by the games receive (services.py)
        self.profiles, self.played = [], {}

    def structure(self, name: str) -> Path:
        """The file of a structure, in a folder that exists."""
        file = self.pack / f"data/{NS}/structure/{name}.nbt"
        file.parent.mkdir(parents=True, exist_ok=True)
        return file
