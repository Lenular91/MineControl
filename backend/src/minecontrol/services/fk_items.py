"""Item catalogue and icons read from the user's own Minecraft client.

Nothing from Mojang ships with MineControl: names and textures come from the
client JAR (and its asset index for translations) already installed on this PC.
The paths are built here from fixed roots; no path ever comes from the API.
"""

from __future__ import annotations

import io
import json
import logging
import os
import re
import threading
import zipfile
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from PIL import Image, ImageChops, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict

logger = logging.getLogger(__name__)

Category = Literal[
    "construction", "outils", "combat", "nourriture", "ressources", "redstone", "divers"
]

ITEM_ID = re.compile(r"[a-z0-9_]{1,64}")
VERSION = re.compile(r"(?=.{1,32}$)[0-9][0-9a-z\-]*(?:\.[0-9a-z\-]+)*")
_INDEX = re.compile(r"(?!.*\.\.)[0-9a-z.\-]{1,32}")
_MODELS = "assets/minecraft/models/"
_TEXTURES = "assets/minecraft/textures/"
_MAX_JSON = 256 * 1024
_MAX_LANG = 8 * 1024 * 1024
_MAX_PNG = 256 * 1024
_ICON = 32


class ItemInfo(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    name: str
    category: Category
    stack: int


def default_roots() -> list[Path]:
    appdata = os.environ.get("APPDATA")
    return [Path(appdata)] if appdata else []


def find_client(version: str, roots: Sequence[Path]) -> Path | None:
    """The client JAR for ``version``: a Modrinth instance first, then the
    official launcher. ``1.21.1`` never matches ``1.21.11``."""
    if not VERSION.fullmatch(version):
        return None
    for root in roots:
        modrinth = root / "ModrinthApp" / "meta" / "versions"
        if modrinth.is_dir():
            for folder in sorted(modrinth.iterdir()):
                if folder.name == version or folder.name.startswith(version + "-"):
                    jar = folder / f"{folder.name}.jar"
                    if jar.is_file():
                        return jar
        vanilla = root / ".minecraft" / "versions" / version / f"{version}.jar"
        if vanilla.is_file():
            return vanilla
    return None


# ------------------------------------------------------------------ categories

_FOOD = {
    "apple", "golden_apple", "enchanted_golden_apple", "bread", "beef", "porkchop", "chicken",
    "mutton", "rabbit", "cod", "salmon", "tropical_fish", "pufferfish", "carrot",
    "golden_carrot", "potato", "baked_potato", "poisonous_potato", "beetroot", "beetroot_soup",
    "mushroom_stew", "rabbit_stew", "suspicious_stew", "cookie", "cake", "pumpkin_pie",
    "melon_slice", "glistering_melon_slice", "glow_berries", "sweet_berries", "dried_kelp",
    "honey_bottle", "chorus_fruit", "rotten_flesh", "spider_eye", "milk_bucket", "potion",
    "splash_potion", "lingering_potion",
}  # fmt: skip
_COMBAT_END = ("_sword", "_helmet", "_chestplate", "_leggings", "_boots", "_horse_armor")
_COMBAT = {
    "bow", "crossbow", "trident", "arrow", "spectral_arrow", "tipped_arrow", "shield",
    "totem_of_undying", "mace", "turtle_helmet", "wolf_armor", "end_crystal", "wind_charge",
}  # fmt: skip
_TOOL_END = ("_pickaxe", "_axe", "_shovel", "_hoe", "_bucket", "_boat", "_raft", "_on_a_stick")
_TOOLS = {
    "shears", "flint_and_steel", "fishing_rod", "bucket", "compass", "recovery_compass",
    "clock", "spyglass", "lead", "name_tag", "brush", "saddle", "elytra", "bundle", "map",
    "filled_map", "fire_charge", "ender_eye", "firework_rocket", "goat_horn",
}  # fmt: skip
_REDSTONE = {
    "redstone", "redstone_block", "redstone_torch", "redstone_lamp", "repeater", "comparator",
    "piston", "sticky_piston", "observer", "hopper", "dropper", "dispenser", "lever",
    "tripwire_hook", "daylight_detector", "target", "tnt", "note_block", "lectern",
    "sculk_sensor", "calibrated_sculk_sensor", "crafter", "trapped_chest", "lightning_rod",
    "slime_block", "honey_block", "minecart", "chest_minecart", "hopper_minecart",
    "tnt_minecart", "furnace_minecart", "command_block_minecart",
}  # fmt: skip
_REDSTONE_END = ("_button", "_pressure_plate", "rail")
_RESOURCE_END = ("_ingot", "_nugget", "_dye", "_seeds", "_shard", "_scrap", "_dust")
_RESOURCES = {
    "diamond", "emerald", "coal", "charcoal", "lapis_lazuli", "quartz", "amethyst_shard",
    "stick", "string", "feather", "leather", "bone", "bone_meal", "gunpowder", "slime_ball",
    "blaze_rod", "blaze_powder", "ender_pearl", "ghast_tear", "flint", "paper", "book",
    "wheat", "sugar", "sugar_cane", "egg", "clay_ball", "brick", "nether_brick",
    "prismarine_crystals", "experience_bottle", "magma_cream", "nether_star", "phantom_membrane",
    "rabbit_hide", "rabbit_foot", "scute", "armadillo_scute", "honeycomb", "ink_sac",
    "glow_ink_sac", "nether_wart", "cocoa_beans", "breeze_rod", "heavy_core", "echo_shard",
}  # fmt: skip

_ONE_END = (
    *_COMBAT_END,
    *("_pickaxe", "_axe", "_shovel", "_hoe", "_boat", "_raft", "_on_a_stick", "_bed"),
    *("shulker_box", "_banner_pattern", "_stew", "_soup"),
)
_ONE = {
    "bow", "crossbow", "trident", "shield", "totem_of_undying", "mace", "elytra", "saddle",
    "fishing_rod", "flint_and_steel", "shears", "brush", "spyglass", "cake", "bundle",
    "potion", "splash_potion", "lingering_potion", "enchanted_book", "written_book",
    "writable_book", "goat_horn", "wolf_armor", "debug_stick", "knowledge_book",
    "turtle_helmet", "minecart", "chest_minecart", "hopper_minecart", "tnt_minecart",
    "furnace_minecart", "command_block_minecart", "suspicious_stew",
}  # fmt: skip
_SIXTEEN = {"ender_pearl", "snowball", "egg", "honey_bottle", "bucket", "armor_stand"}
_SIXTEEN_END = ("_sign", "_banner")


def category(item: str, block: bool) -> Category:
    if item in _FOOD:
        return "nourriture"
    if item in _REDSTONE or item.endswith(_REDSTONE_END):
        return "redstone"
    if item in _COMBAT or item.endswith(_COMBAT_END):
        return "combat"
    if item in _TOOLS or (item.endswith(_TOOL_END) and item != "milk_bucket"):
        return "outils"
    if item in _RESOURCES or item.endswith(_RESOURCE_END) or item.startswith("raw_"):
        return "construction" if block else "ressources"
    return "construction" if block else "divers"


def stack(item: str) -> int:
    if item in _ONE or item.endswith(_ONE_END) or item.startswith("music_disc_"):
        return 1
    if item.endswith("_bucket"):
        return 1
    if item in _SIXTEEN or item.endswith(_SIXTEEN_END):
        return 16
    return 64


# --------------------------------------------------------------------- reading


def _read(jar: zipfile.ZipFile, name: str, limit: int) -> bytes | None:
    try:
        info = jar.getinfo(name)
    except KeyError:
        return None
    if info.file_size > limit:
        return None
    with jar.open(info) as handle:
        return handle.read(limit + 1)[:limit]


def _json(data: bytes | None) -> Any:
    if data is None:
        return None
    try:
        return json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def _french(jar_path: Path) -> dict[str, str]:
    """``fr_fr.json`` through the asset index named by the version's JSON."""
    meta = _json(_small(jar_path.with_suffix(".json"), _MAX_JSON * 16))
    index_id = meta.get("assetIndex", {}).get("id") if isinstance(meta, dict) else None
    if not isinstance(index_id, str) or not _INDEX.fullmatch(index_id):
        return {}
    assets = jar_path.parent.parent.parent / "assets"
    index = _json(_small(assets / "indexes" / f"{index_id}.json", _MAX_LANG))
    try:
        digest = index["objects"]["minecraft/lang/fr_fr.json"]["hash"]
    except (KeyError, TypeError):
        return {}
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{40}", digest):
        return {}
    lang = _json(_small(assets / "objects" / digest[:2] / digest, _MAX_LANG))
    return lang if isinstance(lang, dict) else {}


def _small(path: Path, limit: int) -> bytes | None:
    try:
        if path.stat().st_size > limit:
            return None
        return path.read_bytes()
    except OSError:
        return None


@dataclass
class _Client:
    jar: Path
    items: list[ItemInfo]


class Catalog:
    """Item lists (4 versions) and rendered icons (2048) kept in memory."""

    def __init__(self, roots: Sequence[Path] | None = None) -> None:
        self.roots = list(default_roots() if roots is None else roots)
        self._lock = threading.Lock()
        self._clients: OrderedDict[str, _Client] = OrderedDict()
        self._icons: OrderedDict[tuple[str, str], bytes | None] = OrderedDict()

    def _client(self, version: str) -> _Client | None:
        with self._lock:
            if version in self._clients:
                self._clients.move_to_end(version)
                return self._clients[version]
        client = self._load(version)
        if client is None:
            return None  # not cached: the client may be installed later
        with self._lock:
            self._clients[version] = client
            while len(self._clients) > 4:
                self._clients.popitem(last=False)
        return client

    def _load(self, version: str) -> _Client | None:
        jar_path = find_client(version, self.roots)
        if jar_path is None:
            return None
        try:
            with zipfile.ZipFile(jar_path) as jar:
                english = _json(_read(jar, "assets/minecraft/lang/en_us.json", _MAX_LANG))
                ids = sorted(
                    name[len(_MODELS + "item/") : -5]
                    for name in jar.namelist()
                    if name.startswith(_MODELS + "item/") and name.endswith(".json")
                )
        except (OSError, zipfile.BadZipFile):
            logger.warning("Minecraft client %s could not be read", jar_path)
            return None
        english = english if isinstance(english, dict) else {}
        french = _french(jar_path)
        items = []
        for item in ids:
            if not ITEM_ID.fullmatch(item) or item == "air":
                continue
            keys = (f"item.minecraft.{item}", f"block.minecraft.{item}")
            if english and not any(key in english for key in keys):
                continue
            name = next(
                (
                    lang[key]
                    for lang in (french, english)
                    for key in keys
                    if isinstance(lang.get(key), str)
                ),
                item,
            )
            block = keys[1] in english or keys[1] in french
            items.append(
                ItemInfo(id=item, name=name, category=category(item, block), stack=stack(item))
            )
        return _Client(jar_path, items)

    def items(self, version: str) -> list[ItemInfo]:
        client = self._client(version)
        return [] if client is None else list(client.items)

    def icon(self, version: str, item: str) -> bytes | None:
        if not ITEM_ID.fullmatch(item):
            return None
        client = self._client(version)
        if client is None:
            return None
        key = (version, item)
        with self._lock:
            if key in self._icons:
                self._icons.move_to_end(key)
                return self._icons[key]
        try:
            with zipfile.ZipFile(client.jar) as jar:
                icon = _render(jar, item)
        except (OSError, zipfile.BadZipFile):
            icon = None
        with self._lock:
            self._icons[key] = icon
            while len(self._icons) > 2048:
                self._icons.popitem(last=False)
        return icon


# --------------------------------------------------------------------- drawing


def _model(jar: zipfile.ZipFile, item: str) -> tuple[dict[str, str], bool]:
    """The merged textures of an item model and whether it draws a block."""
    textures: dict[str, str] = {}
    name: str | None = f"item/{item}"
    block = False
    for _ in range(10):
        if name is None:
            break
        name = name.removeprefix("minecraft:")
        if name in ("item/generated", "item/handheld") or name.startswith("builtin/"):
            break
        if name.startswith("block/"):
            block = True
        model = _json(_read(jar, f"{_MODELS}{name}.json", _MAX_JSON))
        if not isinstance(model, dict):
            break
        for key, value in (model.get("textures") or {}).items():
            if isinstance(key, str) and isinstance(value, str):
                textures.setdefault(key, value)
        parent = model.get("parent")
        name = parent if isinstance(parent, str) else None
    return textures, block


def _texture(
    jar: zipfile.ZipFile, textures: dict[str, str], keys: Sequence[str]
) -> Image.Image | None:
    for key in keys:
        value = textures.get(key)
        for _ in range(5):
            if value is None or not value.startswith("#"):
                break
            value = textures.get(value[1:])
        if value is None:
            continue
        path = value.removeprefix("minecraft:")
        if not re.fullmatch(r"(?:block|item)/[a-z0-9_/]{1,64}", path) or ".." in path:
            continue
        data = _read(jar, f"{_TEXTURES}{path}.png", _MAX_PNG)
        if data is None:
            continue
        try:
            image = Image.open(io.BytesIO(data)).convert("RGBA")
        except (UnidentifiedImageError, OSError):
            continue
        side = image.width
        if side < 1 or side > 512:
            continue
        image = image.crop((0, 0, side, side)).resize((16, 16), Image.Resampling.NEAREST)
        return _tint(path, image)
    return None


_GREEN = (124, 189, 107, 255)
_TINTED = re.compile(
    r"block/(?:grass_block_top|short_grass|tall_grass_(?:top|bottom)|fern|large_fern_(?:top|bottom)"
    r"|vine|lily_pad|(?:oak|spruce|birch|jungle|acacia|dark_oak|mangrove)_leaves)"
)


def _tint(path: str, image: Image.Image) -> Image.Image:
    if not _TINTED.fullmatch(path):
        return image
    return ImageChops.multiply(image, Image.new("RGBA", image.size, _GREEN))


def _shade(image: Image.Image, factor: float) -> Image.Image:
    shaded = Image.new("RGBA", image.size, (int(255 * factor),) * 3 + (255,))
    return ImageChops.multiply(image, shaded)


def _cube(top: Image.Image, left: Image.Image, right: Image.Image) -> Image.Image:
    """A 32 px isometric cube like the inventory shows, from three 16 px faces."""
    out = Image.new("RGBA", (_ICON, _ICON), (0, 0, 0, 0))
    nearest = Image.Resampling.NEAREST
    affine = Image.Transform.AFFINE
    faces = (
        (_shade(left, 0.8), (1, 0, 0, -0.5, 1, -8)),
        (_shade(right, 0.6), (1, 0, -16, 0.5, 1, -24)),
        (top, (0.5, 1, -8, -0.5, 1, 8)),
    )
    for face, matrix in faces:
        layer = face.transform((_ICON, _ICON), affine, matrix, resample=nearest)
        out.alpha_composite(layer)
    return out


def _render(jar: zipfile.ZipFile, item: str) -> bytes | None:
    textures, block = _model(jar, item)
    image: Image.Image | None
    if block and "layer0" not in textures:
        top = _texture(jar, textures, ("top", "end", "up", "all", "texture", "side", "particle"))
        left = _texture(
            jar, textures, ("front", "south", "side", "all", "texture", "north", "particle")
        )
        right = _texture(jar, textures, ("side", "east", "west", "all", "texture", "particle"))
        image = _cube(top, left or top, right or left or top) if top else None
    else:
        flat = _texture(jar, textures, ("layer0", "particle"))
        overlay = _texture(jar, textures, ("layer1",))
        if flat is not None and overlay is not None:
            flat.alpha_composite(overlay)
        image = flat.resize((_ICON, _ICON), Image.Resampling.NEAREST) if flat else None
    if image is None:
        return None
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()
