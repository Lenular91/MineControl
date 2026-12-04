"""SPIKE (throwaway): download a Temurin JRE and the latest vanilla server, checksums verified.

Usage: python fetch.py <work_dir>
"""

import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

UA = {"User-Agent": "MineControl-spike/0.0"}


def get_json(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def download(url: str, target: Path, algo: str, expected: str) -> None:
    if target.exists() and hashlib.new(algo, target.read_bytes()).hexdigest() == expected:
        print(f"  cached {target.name}")
        return
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        data = r.read()
    actual = hashlib.new(algo, data).hexdigest()
    if actual != expected:
        raise SystemExit(f"{algo} mismatch for {url}: {actual} != {expected}")
    target.write_bytes(data)
    print(f"  {target.name}: {len(data) / 1e6:.1f} MB, {algo} OK")


def main() -> None:
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=True)

    manifest = get_json("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
    release = manifest["latest"]["release"]
    entry = next(v for v in manifest["versions"] if v["id"] == release)
    version = get_json(entry["url"])
    java_major = version["javaVersion"]["majorVersion"]
    server = version["downloads"]["server"]
    print(f"Minecraft {release}: requires Java {java_major}")
    download(server["url"], work / "server.jar", "sha1", server["sha1"])

    assets = get_json(
        f"https://api.adoptium.net/v3/assets/latest/{java_major}/hotspot"
        "?os=windows&architecture=x64&image_type=jre&vendor=eclipse"
    )
    package = assets[0]["binary"]["package"]
    print(f"Temurin JRE {assets[0]['version']['openjdk_version']}")
    archive = work / package["name"]
    download(package["link"], archive, "sha256", package["checksum"])
    runtime = work / "runtime"
    if not runtime.exists():
        with zipfile.ZipFile(archive) as z:
            z.extractall(runtime)
    java = next(runtime.glob("*/bin/java.exe"))
    (work / "info.json").write_text(
        json.dumps({"minecraft": release, "java_major": java_major, "java": str(java)}, indent=2)
    )
    print(f"java: {java}")


if __name__ == "__main__":
    main()
