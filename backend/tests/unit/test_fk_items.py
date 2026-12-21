"""Item catalogue and icons read from a (synthetic) local Minecraft client."""

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from minecontrol.services.fk_items import Catalog, ItemInfo, find_client

MODELS = "assets/minecraft/models/"


def _png(color: tuple[int, int, int, int]) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (16, 16), color).save(out, "PNG")
    return out.getvalue()


def _jar(path: Path, *, english: bool = True) -> None:
    files: dict[str, bytes | str] = {
        MODELS + "item/golden_apple.json": json.dumps(
            {
                "parent": "minecraft:item/generated",
                "textures": {"layer0": "minecraft:item/golden_apple"},
            }
        ),
        MODELS + "item/oak_planks.json": json.dumps({"parent": "minecraft:block/oak_planks"}),
        MODELS + "block/oak_planks.json": json.dumps(
            {
                "parent": "minecraft:block/cube_all",
                "textures": {"all": "minecraft:block/oak_planks"},
            }
        ),
        MODELS + "block/cube_all.json": json.dumps(
            {"parent": "block/cube", "textures": {"particle": "#all"}}
        ),
        MODELS + "item/diamond_sword.json": json.dumps(
            {
                "parent": "minecraft:item/handheld",
                "textures": {"layer0": "minecraft:item/diamond_sword"},
            }
        ),
        MODELS + "item/ender_pearl.json": json.dumps(
            {
                "parent": "minecraft:item/generated",
                "textures": {"layer0": "minecraft:item/ender_pearl"},
            }
        ),
        MODELS + "item/bow_pulling_0.json": json.dumps({"parent": "minecraft:item/bow"}),
        "assets/minecraft/textures/item/golden_apple.png": _png((250, 200, 40, 255)),
        "assets/minecraft/textures/block/oak_planks.png": _png((160, 120, 70, 255)),
    }
    if english:
        files["assets/minecraft/lang/en_us.json"] = json.dumps(
            {
                "item.minecraft.golden_apple": "Golden Apple",
                "block.minecraft.oak_planks": "Oak Planks",
                "item.minecraft.diamond_sword": "Diamond Sword",
                "item.minecraft.ender_pearl": "Ender Pearl",
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as jar:
        for name, data in files.items():
            jar.writestr(name, data)


def _client(root: Path, *, french: bool = True, english: bool = True) -> Path:
    meta = root / "ModrinthApp" / "meta"
    jar = meta / "versions" / "1.21.1-0.20.1" / "1.21.1-0.20.1.jar"
    _jar(jar, english=english)
    (jar.parent / "1.21.1-0.20.1.json").write_text(
        json.dumps({"assetIndex": {"id": "17"}}), encoding="utf-8"
    )
    if french:
        lang = json.dumps({"item.minecraft.golden_apple": "Pomme dorée"}).encode()
        digest = hashlib.sha1(lang).hexdigest()  # noqa: S324 - Mojang's asset naming
        objects = meta / "assets" / "objects" / digest[:2]
        objects.mkdir(parents=True)
        (objects / digest).write_bytes(lang)
        index = meta / "assets" / "indexes" / "17.json"
        index.parent.mkdir(parents=True)
        index.write_text(
            json.dumps({"objects": {"minecraft/lang/fr_fr.json": {"hash": digest}}}),
            encoding="utf-8",
        )
    return jar


def test_find_client_prefers_the_exact_version(tmp_path: Path) -> None:
    jar = _client(tmp_path)
    _jar(tmp_path / "ModrinthApp" / "meta" / "versions" / "1.21.11" / "1.21.11.jar")
    assert find_client("1.21.1", [tmp_path]) == jar
    assert find_client("1.20.4", [tmp_path]) is None
    vanilla = tmp_path / "other" / ".minecraft" / "versions" / "1.20.4" / "1.20.4.jar"
    _jar(vanilla)
    assert find_client("1.20.4", [tmp_path, tmp_path / "other"]) == vanilla


def test_items_with_categories_stacks_and_french_names(tmp_path: Path) -> None:
    _client(tmp_path)
    items = {item.id: item for item in Catalog([tmp_path]).items("1.21.1")}
    assert items["golden_apple"] == ItemInfo(
        id="golden_apple", name="Pomme dorée", category="nourriture", stack=64
    )
    assert items["oak_planks"].category == "construction"
    assert items["oak_planks"].name == "Oak Planks"
    assert items["diamond_sword"].stack == 1
    assert items["diamond_sword"].category == "combat"
    assert items["ender_pearl"].stack == 16
    assert "bow_pulling_0" not in items  # a model without a name is no item


def test_names_fall_back_to_english_then_the_id(tmp_path: Path) -> None:
    _client(tmp_path, french=False)
    names = {item.id: item.name for item in Catalog([tmp_path]).items("1.21.1")}
    assert names["golden_apple"] == "Golden Apple"
    other = tmp_path / "bare"
    _client(other, french=False, english=False)
    names = {item.id: item.name for item in Catalog([other]).items("1.21.1")}
    assert names["golden_apple"] == "golden_apple"


def test_icons(tmp_path: Path) -> None:
    _client(tmp_path)
    catalog = Catalog([tmp_path])
    flat = catalog.icon("1.21.1", "golden_apple")
    block = catalog.icon("1.21.1", "oak_planks")
    assert flat is not None and flat.startswith(b"\x89PNG")
    assert block is not None and block.startswith(b"\x89PNG")
    assert Image.open(io.BytesIO(block)).size == (32, 32)
    assert catalog.icon("1.21.1", "nothing") is None
    assert catalog.icon("1.21.1", "../x") is None
    assert catalog.icon("9.9", "golden_apple") is None


def test_no_client_gives_an_empty_catalogue(tmp_path: Path) -> None:
    assert Catalog([tmp_path]).items("1.21.1") == []


@pytest.fixture
def items_client(client: TestClient, tmp_path: Path) -> TestClient:
    _client(tmp_path)
    app = client.app
    app.state.fk_items = Catalog([tmp_path])  # type: ignore[attr-defined]
    return client


def test_item_routes(items_client: TestClient) -> None:
    listed = items_client.get("/api/v1/fk/items", params={"version": "1.21.1"})
    assert listed.status_code == 200
    assert {"id": "golden_apple", "name": "Pomme dorée", "category": "nourriture", "stack": 64} in (
        listed.json()
    )
    icon = items_client.get("/api/v1/fk/items/1.21.1/golden_apple.png")
    assert icon.status_code == 200
    assert icon.headers["content-type"] == "image/png"
    assert icon.headers["cache-control"] == "private, max-age=3600"
    assert items_client.get("/api/v1/fk/items/1.21.1/nothing.png").status_code == 404
    assert items_client.get("/api/v1/fk/items", params={"version": "../x"}).status_code == 422
    assert items_client.get("/api/v1/fk/items/1.21.1/Bad-Id.png").status_code in (404, 422)


def test_a_client_installed_later_is_found(tmp_path: Path) -> None:
    catalog = Catalog([tmp_path])
    assert catalog.items("1.21.1") == []
    _client(tmp_path)
    assert any(item.id == "golden_apple" for item in catalog.items("1.21.1"))


def test_versions_are_plain_names(tmp_path: Path) -> None:
    assert find_client("..", [tmp_path]) is None
    assert find_client("1..2", [tmp_path]) is None


def test_item_route_refuses_dot_versions(items_client: TestClient) -> None:
    assert items_client.get("/api/v1/fk/items", params={"version": ".."}).status_code == 422
    assert items_client.get("/api/v1/fk/items/../golden_apple.png").status_code in (404, 422)
