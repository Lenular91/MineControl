"""The minigames' archive and texture pack: what a change did to them, and how close the archive is to its limits.

    python tools/dev/archive.py diff              those of the last commit against those on the disk
    python tools/dev/archive.py diff main         the one of another commit, or a path to a .zip
    python tools/dev/archive.py diff --show duels/mort     and the lines that changed in what holds these words
    python tools/dev/archive.py size              function lines by folder, biggest functions, texture pack, limits of the tests
"""

import argparse
import collections
import difflib
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = "backend/src/minecontrol/assets/minigames.zip"
LIMIT = 100_000  # function lines, checked by the tests
PACK_MOST, PACK_WARNS = 5_000_000, 4_500_000  # bytes of the texture pack, checked by the build (moteur/archive.py)


def read(source: str, path: str = ARCHIVE) -> bytes:
    """A file of a commit; or, given the path of an archive, that archive."""
    if source.endswith(".zip"):
        return Path(source).read_bytes()
    done = subprocess.run(["git", "show", f"{source}:{path}"], cwd=ROOT, capture_output=True)
    if done.returncode:
        sys.exit(done.stderr.decode("utf-8", "replace"))
    return done.stdout


def members(data: bytes) -> dict[str, bytes]:
    archive = zipfile.ZipFile(io.BytesIO(data))
    return {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}


def short(name: str) -> str:
    return name.split("/function/")[-1]


def told(archive: bytes) -> tuple[str, str]:
    """The path of the texture pack that an archive gives to the players, and its checksum."""
    given = json.loads(zipfile.ZipFile(io.BytesIO(archive)).read("manifest.json"))["properties"]
    return "resource-packs/" + given["resource-pack"].rsplit("/", 1)[1], given["resource-pack-sha1"]


def same_pack(source: str, old: bytes, new: bytes) -> bool:
    """Is the texture pack on the disk the one the archive announces, and that of the source?"""
    path, sha1 = told(new)
    here = (ROOT / path).read_bytes() if (ROOT / path).is_file() else b""
    if hashlib.sha1(here).hexdigest() != sha1:
        print(f"texture pack: {path} is missing or is not the one the archive announces")
        return False
    before = told(old)[0]
    if source.endswith(".zip"):
        print(f"texture pack: {path}, " + ("the same name" if path == before else f"{before} before"))
        return path == before
    if here == read(source, before):
        print("texture pack: identical, byte for byte")
        return True
    print(f"texture pack: changed, {before} before, {path} now")
    return False


def diff(source: str, show: str, most: int) -> int:
    old, new = read(source), (ROOT / ARCHIVE).read_bytes()
    pack = same_pack(source, old, new)
    if old == new:
        print("archive: identical, byte for byte")
        return 0 if pack else 1
    a, b = members(old), members(new)
    gone, come = sorted(a.keys() - b.keys()), sorted(b.keys() - a.keys())
    changed = sorted(n for n in a.keys() & b.keys() if a[n] != b[n])
    print(f"{len(come)} added, {len(gone)} removed, {len(changed)} changed, {len(a.keys() & b.keys()) - len(changed)} the same")
    for what, names in (("+", come), ("-", gone), ("~", changed)):
        folders = collections.Counter(short(n).rsplit("/", 1)[0] for n in names)
        print("\n".join(f"{what} {count:5d} {folder}" for folder, count in folders.most_common(most)))
    for name in [n for n in changed if show and show in n]:
        one, two = (x[name].decode("utf-8", "replace").splitlines() for x in (a, b))
        lines = list(difflib.unified_diff(one, two, "before", "after", lineterm="", n=0))[2:]
        print(f"== {short(name)}\n" + "\n".join(line[:240] for line in lines[:most]))
    return 1


def size(most: int) -> int:
    lines = {n: t.count(b"\n") for n, t in members((ROOT / ARCHIVE).read_bytes()).items() if n.endswith(".mcfunction")}
    folders = collections.Counter()
    for name, count in lines.items():
        folders[short(name).split("/")[0]] += count
    print(f"{sum(lines.values())} lines in {len(lines)} functions, the limit is {LIMIT}")
    print(", ".join(f"{folder} {count}" for folder, count in folders.most_common(most)))
    print("\n".join(f"{count:6d} {short(name)}" for name, count in collections.Counter(lines).most_common(most // 3)))
    with zipfile.ZipFile(ROOT / ARCHIVE) as archive:
        name = json.loads(archive.read("manifest.json"))["properties"]["resource-pack"].rsplit("/", 1)[1]
    weight = (ROOT / "resource-packs" / name).stat().st_size
    print(f"texture pack {name}: {weight / 1e6:.2f} MB, the limit is {PACK_MOST / 1e6:g} MB" + (" WARNING: close to it" if weight >= PACK_WARNS else ""))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["diff", "size"])
    parser.add_argument("source", nargs="?", default="HEAD", help="a commit or a .zip")
    parser.add_argument("--show", default="", help="print the changes of the files whose path holds it")
    parser.add_argument("--most", type=int, default=30)
    args = parser.parse_args()
    return diff(args.source, args.show, args.most) if args.what == "diff" else size(args.most)


if __name__ == "__main__":
    sys.exit(main())
