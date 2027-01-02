"""Draws a window of the menus as the game would: title, letters, keys of the language, items. To see one without starting a server.

    PY tools/dev/fenetre.py <archive.zip> <client.jar> <out.png> --window mj_bedwars --args w1=0 w2=3 f=1 [--scale 2] [--no-pack]

The pack is the one that the archive names, read in resource-packs/. Only what our windows use of MiniMessage is understood.
"""

import argparse
import io
import json
import re
import zipfile
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]


class Screen:
    def __init__(self, files, jar, scale):
        """files(path) -> bytes, or None."""
        self.files, self.jar, self.scale = files, jar, scale
        self.glyphs, self.lang = {}, json.loads(files("assets/minijeux/lang/en_us.json") or "{}")

    def font(self, name):
        if name not in self.glyphs:
            space, path = name.split(":")
            out = self.glyphs[name] = {}
            for one in json.loads(self.files(f"assets/{space}/font/{path}.json") or '{"providers": []}')["providers"]:
                if one["type"] == "space":
                    out |= {c: (None, w, 0, 0) for c, w in one["advances"].items()}
                elif one["type"] == "bitmap":
                    im = Image.open(io.BytesIO(self.files("assets/minijeux/textures/" + one["file"].split(":")[1]))).convert("RGBA")
                    w, h = im.width // len(one["chars"][0]), im.height // len(one["chars"])
                    by = one["height"] / h
                    for r, row in enumerate(one["chars"]):
                        for c, char in enumerate(row):
                            part = im.crop((c * w, r * h, c * w + w, r * h + h))
                            if char != "\0" and (shown := part.getchannel("A").getbbox()):
                                out.setdefault(char, (part, int(0.5 + shown[2] * by) + 1, by, one["ascent"]))
        return self.glyphs[name]

    def title(self, im, text, x0, y0):
        """MiniMessage: <font:..>, colours, <lang_or:key:''>."""
        font, colours, x = None, [(255, 255, 255)], 8
        typed = r"<lang_or:([^:]+):'':'<font:([^>]+)>([^<]*)</font>'/>"  # a text of the player, given to a key
        text = re.sub(typed, lambda m: self.lang.get(m[1], "").replace("%1$s", f"<font:{m[2]}>{m[3]}<font:minijeux:hanami>"), text)
        for bit in re.findall(r"<[^<>]*>|[^<>]+", text):
            if bit.startswith("<font:"):
                font = bit[6:-1]
                continue
            if bit == "</font>":
                font = None
                continue
            if found := re.fullmatch(r"<#([0-9a-f]{6})>", bit):
                colours.append(tuple(int(found[1][k : k + 2], 16) for k in (0, 2, 4)))
                continue
            if bit == "<white>":
                colours.append((255, 255, 255))
                continue
            if found := re.fullmatch(r"<lang_or:([^:]+):'(.*)'/>", bit):
                bit = self.lang.get(found[1], found[2])
            elif bit.startswith("<"):
                continue
            for c in bit:
                if font is None:
                    x += 6  # the letters of the game are not drawn
                    continue
                if c not in self.font(font):
                    continue
                part, far, by, ascent = self.font(font)[c]
                if part:
                    size = [max(1, round(side * by * self.scale)) for side in part.size]
                    shown = part.resize(size, Image.NEAREST)
                    r, g, b, a = shown.split()
                    shown = Image.merge("RGBA", [band.point(lambda v, k=k: v * k // 255) for band, k in zip((r, g, b), colours[-1])] + [a])
                    im.alpha_composite(shown, (round((x0 + x) * self.scale), round((y0 + 13 - ascent) * self.scale)))
                x += far

    def hidden(self, name, number):
        """Does the pack make an item vanish when it has this number? Read as the game does: the last threshold it reaches."""
        model = json.loads(self.files(f"assets/minecraft/items/{name}.json") or '{"model": {}}')["model"]
        reached = [one["model"] for one in model.get("entries", []) if number >= one["threshold"]]
        return bool(reached) and reached[-1]["type"] == "minecraft:empty"

    def item(self, im, name, x, y, ours):
        for kind in ("item", "block"):
            for end in ("", "_side", "_front", "_00", "_top"):
                path = f"assets/minecraft/textures/{kind}/{name}{end}.png"
                if path in self.jar.NameToInfo:
                    art = Image.open(io.BytesIO(self.jar.read(path))).convert("RGBA")
                    art = art.crop((0, 0, art.width, art.width))
                    size = 13 if ours else 16
                    art = art.resize((size * self.scale,) * 2, Image.NEAREST)
                    im.alpha_composite(art, (round((x + (3 if ours else 0)) * self.scale), (y + (2 if ours else 0)) * self.scale))
                    return


def filled(text, args):
    return re.sub(r"%zmenu_argument_(\w+)%", lambda m: str(args.get(m[1], m[0])), str(text))


def draw(window, args, files, jar, scale, ours=True):
    screen = Screen(files, jar, scale)
    rows = window["size"] // 9
    w, h = 176, 114 + 18 * rows
    im = Image.new("RGBA", ((w + 24) * scale, (h + 24) * scale), (70, 92, 84, 255))
    im.paste((198, 198, 198, 255), (12 * scale, 12 * scale, (12 + w) * scale, (12 + h) * scale))
    screen.title(im, filled(window["name"], args), 12, 12)
    seen = lambda it: all(
        (filled(r["placeholder"], args) == str(r["value"])) == (not r["action"].startswith("DIFFERENT"))
        for r in it.get("view-requirement", {}).get("requirements", [])
    )
    for it in window["items"].values():
        item = it["item"]
        name = filled(item.get("material", "PLAYER_HEAD"), args).lower()
        if not seen(it) or (ours and screen.hidden(name, item.get("model-id", 0))):
            continue
        for slot in it.get("slots", [it.get("slot")]):
            at = int(slot)
            screen.item(im, name, 12 + 8 + 18 * (at % 9), 12 + 18 + 18 * (at // 9), ours and "model-id" in item)
    return im


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("archive", type=Path)
    p.add_argument("jar", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--window", required=True)
    p.add_argument("--args", nargs="*", default=[])
    p.add_argument("--scale", type=int, default=2)
    p.add_argument("--no-pack", action="store_true")
    a = p.parse_args()
    with zipfile.ZipFile(a.archive) as z, zipfile.ZipFile(a.jar) as jar:
        pack = json.loads(z.read("manifest.json"))["properties"]["resource-pack"].rsplit("/", 1)[1]
        name = next(n for n in z.namelist() if n.endswith(f"/{a.window}.yml"))
        with zipfile.ZipFile(ROOT / "resource-packs" / pack) as shown:
            files = lambda path: shown.read(path) if not a.no_pack and path in shown.NameToInfo else None
            draw(yaml.safe_load(z.read(name)), dict(one.split("=", 1) for one in a.args), files, jar, a.scale, not a.no_pack).save(a.out)
