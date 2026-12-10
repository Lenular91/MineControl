"""Reading and checking .mrpack files (services/modpacks.py)."""

import json
import stat
import zipfile
from pathlib import Path
from typing import Any

import pytest

from minecontrol.db.models import ServerSoftware
from minecontrol.services import modpacks
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.modpacks import read_modpack, safe_target

SHA1 = "a" * 40
SHA512 = "b" * 128


def _file(path: str = "mods/lithium.jar", **changes: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "path": path,
        "hashes": {"sha1": SHA1, "sha512": SHA512},
        "env": {"client": "required", "server": "required"},
        "downloads": ["https://cdn.modrinth.com/data/gvQqBUqZ/versions/x/lithium.jar"],
        "fileSize": 1024,
    }
    entry.update(changes)
    return entry


def _index(**changes: Any) -> dict[str, Any]:
    index: dict[str, Any] = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.4.0",
        "name": "Cosy Pack",
        "summary": "A small pack.",
        "files": [_file()],
        "dependencies": {"minecraft": "1.21.4", "fabric-loader": "0.16.10"},
    }
    index.update(changes)
    return index


def _pack(
    tmp_path: Path,
    index: dict[str, Any] | None = None,
    entries: dict[str, bytes] | None = None,
) -> Path:
    path = tmp_path / "pack.mrpack"
    with zipfile.ZipFile(path, "w") as archive:
        if index is not None:
            archive.writestr(modpacks.INDEX_FILE, json.dumps(index))
        for name, data in (entries or {}).items():
            archive.writestr(name, data)
    return path


def _code(path: Path) -> str:
    with pytest.raises(RuleViolationError) as caught:
        read_modpack(path)
    return caught.value.code


def test_reads_a_fabric_pack(tmp_path: Path) -> None:
    pack = read_modpack(
        _pack(
            tmp_path,
            _index(),
            {"overrides/config/lithium.properties": b"a=1", "overrides/config/": b""},
        )
    )
    assert (pack.name, pack.version, pack.summary) == ("Cosy Pack", "1.4.0", "A small pack.")
    assert (pack.minecraft, pack.software, pack.loader_version) == (
        "1.21.4",
        ServerSoftware.FABRIC,
        "0.16.10",
    )
    assert [file.path for file in pack.files] == ["mods/lithium.jar"]
    assert pack.files[0].sha512 == SHA512
    assert pack.download_bytes == 1024
    assert dict(pack.overrides) == {
        "config/lithium.properties": "overrides/config/lithium.properties"
    }
    assert (pack.client_only, pack.protected) == (0, ())


def test_hashes_are_lowercased(tmp_path: Path) -> None:
    file = _file(hashes={"SHA1": SHA1.upper(), "sha512": SHA512.upper(), "md5": "x"})
    pack = read_modpack(_pack(tmp_path, _index(files=[file])))
    assert (pack.files[0].sha1, pack.files[0].sha512) == (SHA1, SHA512)


@pytest.mark.parametrize(
    "hashes", [{"sha1": SHA1}, {"sha512": SHA512}, {"sha1": "zz", "sha512": SHA512}]
)
def test_both_hashes_are_required(tmp_path: Path, hashes: dict[str, str]) -> None:
    assert _code(_pack(tmp_path, _index(files=[_file(hashes=hashes)]))) == "modpack_invalid"


def test_client_only_files_are_skipped(tmp_path: Path) -> None:
    files = [
        _file(),
        _file("mods/minimap.jar", env={"client": "required", "server": "unsupported"}),
        _file("mods/no-env.jar", env=None),
    ]
    pack = read_modpack(_pack(tmp_path, _index(files=files)))
    assert [file.path for file in pack.files] == ["mods/lithium.jar", "mods/no-env.jar"]
    assert pack.client_only == 1


def test_server_overrides_win_and_client_overrides_are_ignored(tmp_path: Path) -> None:
    entries = {
        "overrides/config/a.toml": b"both",
        "server-overrides/config/A.toml": b"server",
        "client-overrides/options.txt": b"client",
        "overrides/server.properties": b"motd=Hi",
    }
    pack = read_modpack(_pack(tmp_path, _index(), entries))
    assert dict(pack.overrides) == {
        "config/A.toml": "server-overrides/config/A.toml",
        "server.properties": "overrides/server.properties",
    }


@pytest.mark.parametrize(
    ("dependencies", "code"),
    [
        ({"minecraft": "1.12.2", "forge": "14.23.5.2860"}, "modpack_loader_unsupported"),
        ({"minecraft": "1.20.5-rc1", "forge": "50.0.0"}, "modpack_loader_unsupported"),
        ({"minecraft": "1.21.1", "quilt-loader": "0.26.0"}, "modpack_loader_unsupported"),
        ({"minecraft": "1.21.1"}, "modpack_loader_unsupported"),
        ({"minecraft": "1.21.1", "neoforge": "21.1.1", "forge": "52.0.1"}, "modpack_invalid"),
        ({"minecraft": "1.21.1", "neoforge": "21.1 1"}, "modpack_invalid"),
        ({"minecraft": "1.20.1", "forge": "../47.2.0"}, "modpack_invalid"),
        ({"fabric-loader": "0.16.10"}, "modpack_invalid"),
        ({"minecraft": "../1.21", "fabric-loader": "0.16.10"}, "modpack_invalid"),
        ({"minecraft": "1.21.4", "fabric-loader": "0.16 10"}, "modpack_invalid"),
    ],
)
def test_loader_and_versions(tmp_path: Path, dependencies: dict[str, str], code: str) -> None:
    assert _code(_pack(tmp_path, _index(dependencies=dependencies))) == code


@pytest.mark.parametrize(
    ("dependencies", "software", "loader"),
    [
        ({"minecraft": "1.21.1", "neoforge": "21.1.77"}, ServerSoftware.NEOFORGE, "21.1.77"),
        ({"minecraft": "1.20.1", "forge": "47.3.0"}, ServerSoftware.FORGE, "47.3.0"),
        ({"minecraft": "1.16.5", "forge": "36.2.34"}, ServerSoftware.FORGE, "36.2.34"),
        ({"minecraft": "26.3", "forge": "66.1.9"}, ServerSoftware.FORGE, "66.1.9"),
    ],
)
def test_reads_neoforge_and_forge_packs(
    tmp_path: Path, dependencies: dict[str, str], software: ServerSoftware, loader: str
) -> None:
    pack = read_modpack(_pack(tmp_path, _index(dependencies=dependencies)))
    assert (pack.minecraft, pack.software, pack.loader_version) == (
        dependencies["minecraft"],
        software,
        loader,
    )


def test_the_refused_loader_is_named(tmp_path: Path) -> None:
    deps = {"minecraft": "1.21.1", "quilt-loader": "0.26.0"}
    with pytest.raises(RuleViolationError, match="Quilt"):
        read_modpack(_pack(tmp_path, _index(dependencies=deps)))


def test_forge_before_1_13_is_named(tmp_path: Path) -> None:
    deps = {"minecraft": "1.12.2", "forge": "14.23.5.2860"}
    with pytest.raises(RuleViolationError, match=r"1\.13"):
        read_modpack(_pack(tmp_path, _index(dependencies=deps)))


def test_unknown_dependencies_are_tolerated(tmp_path: Path) -> None:
    deps = {"minecraft": "1.21.4", "fabric-loader": "0.16.10", "something-new": "1"}
    assert read_modpack(_pack(tmp_path, _index(dependencies=deps))).loader_version == "0.16.10"


@pytest.mark.parametrize(
    "url",
    [
        "http://cdn.modrinth.com/data/x.jar",
        "https://evil.example/x.jar",
        "https://cdn.modrinth.com.evil.example/x.jar",
        "https://user@cdn.modrinth.com/x.jar",
        "https://cdn.modrinth.com:8443/x.jar",
        "file:///C:/x.jar",
    ],
)
def test_untrusted_downloads_are_refused(tmp_path: Path, url: str) -> None:
    index = _index(files=[_file(downloads=[url])])
    assert _code(_pack(tmp_path, index)) == "modpack_untrusted_host"


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/o/r/releases/download/v1/a.jar",
        "https://raw.githubusercontent.com/o/r/main/a.jar",
        "https://gitlab.com/o/r/-/raw/main/a.jar",
        "https://CDN.modrinth.com/data/a.jar",
    ],
)
def test_the_format_hosts_are_allowed(tmp_path: Path, url: str) -> None:
    pack = read_modpack(_pack(tmp_path, _index(files=[_file(downloads=[url])])))
    assert pack.files[0].urls == (url,)


def test_redirects_may_reach_github_storage() -> None:
    assert "release-assets.githubusercontent.com" in modpacks.DOWNLOAD_HOSTS
    assert modpacks.PACK_HOSTS <= modpacks.DOWNLOAD_HOSTS


@pytest.mark.parametrize(
    "path",
    [
        "../evil.jar",
        "mods/../../evil.jar",
        "/etc/evil",
        "\\evil.jar",
        "C:/evil.jar",
        "C:evil.jar",
        "mods//a.jar",
        "mods/CON.jar",
        "mods/a.jar:stream",
        "mods/a.jar.",
        "",
    ],
)
def test_unsafe_paths_are_refused(path: str) -> None:
    with pytest.raises(RuleViolationError) as caught:
        safe_target(path)
    assert caught.value.code == "modpack_unsafe_path"


def test_backslashes_are_normalised() -> None:
    assert safe_target("config\\mod\\a.toml") == "config/mod/a.toml"


def test_an_unsafe_download_path_refuses_the_pack(tmp_path: Path) -> None:
    assert _code(_pack(tmp_path, _index(files=[_file("../x.jar")]))) == "modpack_unsafe_path"


def test_an_unsafe_override_refuses_the_pack(tmp_path: Path) -> None:
    path = _pack(tmp_path, _index(), {"overrides/../../evil.txt": b"x"})
    assert _code(path) == "modpack_unsafe_path"


@pytest.mark.parametrize(
    "target",
    [
        "eula.txt",
        "EULA.txt",
        "server.jar",
        "minecraft-server.jar",
        "fabric-server-launcher.properties",
        "run.bat",
        "RUN.sh",
        "user_jvm_args.txt",
        "forge-1.16.5-36.2.34.jar",
        "forge-1.20.1-47.3.0-shim.jar",
        "neoforge-21.1.77-shim.jar",
        "minecraft_server.1.16.5.jar",
        "libraries/net/x.jar",
        ".fabric/remapped/x.jar",
        "mods/.minecontrol-upload",
    ],
)
def test_minecontrol_files_are_never_written(tmp_path: Path, target: str) -> None:
    entries = {f"overrides/{target}": b"x", f"server-overrides/{target}": b"x"}
    files = [_file(), _file(target)]
    pack = read_modpack(_pack(tmp_path, _index(files=files), entries))
    assert [file.path for file in pack.files] == ["mods/lithium.jar"]
    assert dict(pack.overrides) == {}
    assert pack.protected == (target,)


@pytest.mark.parametrize("target", ["mods/forge-config-api.jar", "config/run.bat"])
def test_loader_names_elsewhere_are_written(tmp_path: Path, target: str) -> None:
    pack = read_modpack(_pack(tmp_path, _index(files=[_file(target)])))
    assert ([file.path for file in pack.files], pack.protected) == ([target], ())


def test_a_file_listed_twice_is_refused(tmp_path: Path) -> None:
    index = _index(files=[_file("mods/a.jar"), _file("MODS/A.jar")])
    assert _code(_pack(tmp_path, index)) == "modpack_invalid"


def test_symlinks_are_refused(tmp_path: Path) -> None:
    path = tmp_path / "pack.mrpack"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(modpacks.INDEX_FILE, json.dumps(_index()))
        link = zipfile.ZipInfo("overrides/config")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(link, "C:/Windows")
    assert _code(path) == "modpack_unsafe_path"


@pytest.mark.parametrize(
    "changes",
    [
        {"formatVersion": 2},
        {"game": "terraria"},
        {"name": "  "},
        {"name": "x" * 201},
        {"versionId": ""},
        {"files": "nope"},
        {"dependencies": None},
    ],
)
def test_invalid_indexes_are_refused(tmp_path: Path, changes: dict[str, Any]) -> None:
    assert _code(_pack(tmp_path, _index(**changes))) == "modpack_invalid"


def test_a_missing_index_is_refused(tmp_path: Path) -> None:
    assert _code(_pack(tmp_path, None, {"overrides/a.txt": b"x"})) == "modpack_invalid"


def test_a_broken_index_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "pack.mrpack"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(modpacks.INDEX_FILE, b"\xff{not json")
    assert _code(path) == "modpack_invalid"


def test_a_file_that_is_not_a_zip_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "pack.mrpack"
    path.write_bytes(b"not a zip at all")
    assert _code(path) == "modpack_invalid"


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    assert _code(tmp_path / "absent.mrpack") == "modpack_invalid"


def test_large_downloads_are_refused(tmp_path: Path) -> None:
    big = _file(fileSize=modpacks.MAX_FILE_BYTES + 1)
    assert _code(_pack(tmp_path, _index(files=[big]))) == "modpack_too_large"


def test_downloads_are_bounded_in_total(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(modpacks, "MAX_DOWNLOAD_BYTES", 1500)
    files = [_file("mods/a.jar"), _file("mods/b.jar")]
    assert _code(_pack(tmp_path, _index(files=files))) == "modpack_too_large"


def test_overrides_are_bounded_in_total(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(modpacks, "MAX_OVERRIDE_BYTES", 10)
    entries = {"overrides/a.txt": b"123456", "overrides/b.txt": b"123456"}
    assert _code(_pack(tmp_path, _index(), entries)) == "modpack_too_large"


def test_a_replaced_override_counts_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(modpacks, "MAX_OVERRIDE_BYTES", 10)
    entries = {"overrides/a.txt": b"123456", "server-overrides/a.txt": b"123456"}
    pack = read_modpack(_pack(tmp_path, _index(), entries))
    assert dict(pack.overrides) == {"a.txt": "server-overrides/a.txt"}


def test_zip_entries_are_bounded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(modpacks, "MAX_ENTRIES", 2)
    entries = {"overrides/a.txt": b"1", "overrides/b.txt": b"2"}
    assert _code(_pack(tmp_path, _index(), entries)) == "modpack_too_large"


def test_the_archive_size_is_bounded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(modpacks, "MAX_ARCHIVE_BYTES", 10)
    assert _code(_pack(tmp_path, _index())) == "modpack_too_large"


# ------------------------------------------------------------- players' files


def test_players_files(tmp_path: Path) -> None:
    files = [
        _file("mods/minimap.jar", env={"client": "required", "server": "unsupported"}),
        _file("mods/lithium.jar", env={"client": "unsupported", "server": "required"}),
        _file("mods/both.jar"),
    ]
    entries = {
        "overrides/config/a.toml": b"both",
        "client-overrides/config/A.toml": b"client",
        "overrides/mods/extra.jar": b"jar",
        "server-overrides/config/b.toml": b"server",
    }

    pack = modpacks.players_files(_pack(tmp_path, _index(files=files), entries))

    assert [file.path for file in pack.files] == ["mods/minimap.jar"]
    assert dict(pack.overrides) == {"config/A.toml": "client-overrides/config/A.toml"}


def test_players_files_refuse_unsafe_paths(tmp_path: Path) -> None:
    entries = {"client-overrides/../evil.txt": b"x"}
    with pytest.raises(RuleViolationError) as caught:
        modpacks.players_files(_pack(tmp_path, _index(), entries))
    assert caught.value.code == "modpack_unsafe_path"
