import hashlib
import json
import zipfile
from collections.abc import Callable
from pathlib import Path

import httpx2

from minecontrol.services.catalog import AssetIndex
from minecontrol.services.player_stats import CUSTOM, KILLED_BY, MINED, USED
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from minecontrol.services.stat_names import StatNames

FRENCH = {
    "block.minecraft.stone": "Pierre",
    "item.minecraft.stick": "Bâton",
    "entity.minecraft.creeper": "Creeper",
    "stat.minecraft.jump": "Sauts",
}


def _sha1(data: bytes) -> str:
    return hashlib.sha1(data, usedforsecurity=False).hexdigest()


class Mojang:
    def __init__(self, lang: bytes | None = None, online: bool = True) -> None:
        self.lang = lang if lang is not None else json.dumps(FRENCH).encode()
        self.online = online
        self.lang_hash = _sha1(self.lang)
        objects = {"minecraft/lang/fr_fr.json": {"hash": self.lang_hash, "size": len(self.lang)}}
        self.index = json.dumps({"objects": objects}).encode()
        self.urls: list[str] = []

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        self.urls.append(str(request.url))
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        if request.url.host == "piston-meta.mojang.com":
            return httpx2.Response(200, content=self.index)
        return httpx2.Response(200, content=self.lang)

    def names(self, tmp: Path) -> StatNames:
        client = build_http_client(httpx2.MockTransport(self.handler))
        remote = RemoteJson(client, JsonCache(tmp / "cache"))
        index = AssetIndex(
            "https://piston-meta.mojang.com/v1/packages/i/27.json", _sha1(self.index)
        )
        return StatNames(remote, lambda version_id: index, run=lambda action: action())


def _label(names: StatNames, server: Path) -> Callable[[str, str], tuple[str, bool]]:
    assert names.names(server, "26.3") is None  # loading (run synchronously here)
    translations = names.names(server, "26.3")
    assert translations is not None
    return translations.label


def test_french_names_from_the_official_file(tmp_path: Path) -> None:
    mojang = Mojang()
    label = _label(mojang.names(tmp_path), tmp_path / "server")

    assert label(MINED, "minecraft:stone") == ("Pierre", True)
    assert label(KILLED_BY, "minecraft:creeper") == ("Creeper", True)
    assert (
        f"https://resources.download.minecraft.net/{mojang.lang_hash[:2]}/{mojang.lang_hash}"
        in (mojang.urls)
    )


def test_item_fallback_after_block(tmp_path: Path) -> None:
    label = _label(Mojang().names(tmp_path), tmp_path / "server")

    assert label(USED, "minecraft:stick") == ("Bâton", True)
    assert label(MINED, "minecraft:stick") == ("Bâton", True)


def test_custom_stat_name(tmp_path: Path) -> None:
    label = _label(Mojang().names(tmp_path), tmp_path / "server")

    assert label(CUSTOM, "minecraft:jump") == ("Sauts", True)


def test_mod_names_from_its_jar(tmp_path: Path) -> None:
    server = tmp_path / "server"
    (server / "mods").mkdir(parents=True)
    with zipfile.ZipFile(server / "mods" / "create.jar", "w") as jar:
        jar.writestr(
            "assets/create/lang/en_us.json", json.dumps({"block.create.cogwheel": "Cogwheel"})
        )
        jar.writestr(
            "assets/create/lang/fr_fr.json", json.dumps({"block.create.cogwheel": "Roue dentée"})
        )
    with zipfile.ZipFile(server / "mods" / "other.jar", "w") as jar:
        jar.writestr("assets/other/lang/en_us.json", json.dumps({"item.other.gem": "Gem"}))
    (server / "mods" / "broken.jar").write_bytes(b"not a zip")

    label = _label(Mojang().names(tmp_path), server)

    assert label(MINED, "create:cogwheel") == ("Roue dentée", True)
    assert label(USED, "other:gem") == ("Gem", True)


def test_offline_falls_back_to_readable_ids(tmp_path: Path) -> None:
    label = _label(Mojang(online=False).names(tmp_path), tmp_path / "server")

    assert label(MINED, "minecraft:deepslate_diamond_ore") == ("Deepslate diamond ore", False)


def test_wrong_sha1_is_refused(tmp_path: Path) -> None:
    mojang = Mojang()
    mojang.lang = json.dumps({"block.minecraft.stone": "Piège"}).encode()  # not what the index says

    label = _label(mojang.names(tmp_path), tmp_path / "server")

    assert label(MINED, "minecraft:stone") == ("Stone", False)
