"""Is the Linux package made of the files of this folder, and of nothing else? Run it after scripts/build-linux.cmd.

    backend/.venv/Scripts/python -X utf8 tools/dev/package.py
"""

import json
import re
import subprocess
import sys
import tarfile
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = "backend/src/minecontrol/"


def main() -> int:
    version = re.search(r'^version = "(.+?)"', (ROOT / "backend/pyproject.toml").read_text("utf-8"), re.MULTILINE)[1]
    top = f"MineControl-linux-{version}"
    with tarfile.open(ROOT / f"dist/{top}.tar.gz") as package:
        files = {m.name.removeprefix(top + "/"): package.extractfile(m).read() for m in package if m.isreg()}
        modes = {m.name.removeprefix(top + "/"): m.mode for m in package if m.isreg()}
    inside = next(n for n in files if n.endswith("site-packages/minecontrol/__init__.py")).removesuffix("__init__.py")
    listed = subprocess.run(["git", "ls-files", "-z", SOURCES], cwd=ROOT, capture_output=True).stdout.decode("utf-8")
    sources = [n for n in listed.split("\0") if n]
    plain = lambda data: data.replace(b"\r\n", b"\n")  # noqa: E731
    wrong = [n for n in sources if plain(files.get(inside + n.removeprefix(SOURCES), b"?")) != plain((ROOT / n).read_bytes())]
    built = [p for p in (ROOT / "frontend/dist").rglob("*") if p.is_file()]
    old = [p.name for p in built if files.get("frontend/" + p.relative_to(ROOT / "frontend/dist").as_posix()) != p.read_bytes()]
    manifest = json.loads(zipfile.ZipFile(BytesIO(files[inside + "assets/minigames.zip"])).read("manifest.json"))
    pack = manifest["properties"]["resource-pack"].rsplit("/", 1)[1]
    pushed = subprocess.run(["git", "cat-file", "-e", f"origin/main:resource-packs/{pack}"], cwd=ROOT, capture_output=True)
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True).stdout.decode().strip()
    checks = {
        f"{len(sources)} sources the same": not wrong,
        f"{len(built)} files of the interface the same": built and not old,
        "nothing made for Windows": not [n for n in files if n.endswith((".pyd", ".dll"))],
        "no data, no secret, no plugin": not [n for n in files if re.search(r"\.(db|env|jar|key)$", n)],
        "install.sh can run on Linux": modes["install.sh"] & 0o100 and b"\r" not in files["install.sh"],
        "nothing left to commit": not dirty,
    }
    for what, good in checks.items():
        print("ok " if good else "BAD", what)
    print("\n".join(f"    {n}" for n in (wrong + old)[:10]))
    print(f"minigames revision {manifest['revision']}, texture pack {pack}: " + ("on main" if not pushed.returncode else "NOT on main yet, players cannot download it"))
    return int(not all(checks.values()))


if __name__ == "__main__":
    sys.exit(main())
