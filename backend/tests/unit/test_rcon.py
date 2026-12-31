"""Questions to a server that leave no line in its console (ADR 0104)."""

import hashlib
import os
import zipfile
from collections.abc import Iterator
from pathlib import Path

import psutil
import pytest
from rcon_server import FakeRcon

from minecontrol.db.models import ServerSoftware
from minecontrol.services.property_editor import read_view
from minecontrol.services.rcon import RconClient, RconError
from minecontrol.services.server_properties import (
    read_entries,
    read_properties,
    update_properties,
)
from minecontrol.services.vitals_setup import (
    RconEndpoint,
    endpoint,
    is_listening,
    rcon_changes,
    stays_local,
)

PAPER = ServerSoftware.PAPER


@pytest.fixture
def server() -> Iterator[FakeRcon]:
    fake = FakeRcon(lambda command: f"§aréponse à {command}")
    yield fake
    fake.close()


def test_one_connection_serves_every_question(server: FakeRcon) -> None:
    client = RconClient(server.port, server.password)
    assert client.ask("tps") == "§aréponse à tps"
    assert client.ask("mspt") == "§aréponse à mspt"
    assert server.connections == 1
    client.close()


def test_a_long_answer_is_whole(server: FakeRcon) -> None:
    long = "é" * 4096 + "à" * 4096 + "fin"
    server.answer = lambda _command: long
    client = RconClient(server.port, server.password)
    assert client.ask("x") == long
    client.close()


def test_a_late_answer_is_not_the_next_ones(server: FakeRcon) -> None:
    client = RconClient(server.port, server.password, timeout=0.2)
    server.delay = 0.5
    with pytest.raises(RconError):
        client.ask("slow")
    server.delay = 0.0
    assert client.ask("fast") == "§aréponse à fast"
    client.close()


def test_a_wrong_password_and_a_closed_port(server: FakeRcon) -> None:
    with pytest.raises(RconError, match="refused"):
        RconClient(server.port, "wrong").ask("tps")
    server.close()
    with pytest.raises(RconError):
        RconClient(1, "x", timeout=0.2).ask("tps")


# ------------------------------------------------------------------ opening it


def _inner(path: Path, *, knows: bool, mark: str = "") -> str:
    """The server that Paper writes at its first start. Returns its fingerprint."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        name = "net/minecraft/server/dedicated/DedicatedServerProperties.class"
        archive.writestr(name, b"\xca\xfe rcon.ip" if knows else b"\xca\xfe rcon.port")
        archive.writestr("mark", mark)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _launcher(folder: Path, version: str, digest: str) -> None:
    """``server.jar``, which tells the one server it runs."""
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(folder / "server.jar", "w") as archive:
        line = f"{digest}\t{version}\t{version}/paper-{version}.jar\n"
        archive.writestr("META-INF/versions.list", line)


def _paper(folder: Path, *, knows: bool = True, version: str = "26.1.2") -> Path:
    digest = _inner(folder / f"versions/{version}/paper-{version}.jar", knows=knows)
    _launcher(folder, version, digest)
    return folder


def _apply(folder: Path, software: ServerSoftware = PAPER, *, wanted: bool = True) -> None:
    changes, removed = rcon_changes(folder, software, 41234, wanted=wanted)
    update_properties(folder, changes, remove=removed)


def test_it_is_only_opened_where_it_stays_on_this_machine(tmp_path: Path) -> None:
    new = tmp_path / "new"  # never started: nobody can tell yet
    new.mkdir()
    assert not stays_local(new)
    assert rcon_changes(new, PAPER, 41234, wanted=True) == ({}, set())
    old = _paper(tmp_path / "old", knows=False)
    assert rcon_changes(old, PAPER, 41234, wanted=True) == ({}, set())
    known = _paper(tmp_path / "known")
    assert rcon_changes(known, ServerSoftware.FABRIC, 41234, wanted=True) == ({}, set())

    _apply(known)
    values = read_properties(known / "server.properties")
    assert (values["enable-rcon"], values["rcon.ip"]) == ("true", "127.0.0.1")
    assert values["broadcast-rcon-to-ops"] == "false"
    first = endpoint(known)
    assert first is not None and first.ours and len(first.password) > 40
    _apply(known)
    second = endpoint(known)
    assert second is not None and second.password != first.password  # another at each start


def test_only_the_version_that_runs_counts(tmp_path: Path) -> None:
    """A change of version leaves the older servers in ``versions`` and ``cache``."""
    folder = _paper(tmp_path, version="1.20.4")
    _inner(folder / "cache/patched_1.16.5.jar", knows=True)
    assert stays_local(folder)
    # Back to a version that does not know it: the newer one, still there, says nothing
    _paper(folder, knows=False, version="1.12.2")
    assert not stays_local(folder)
    assert rcon_changes(folder, PAPER, 41234, wanted=True) == ({}, set())
    # Changed, and not started yet: its server is not written, so nobody can tell
    _launcher(folder, "26.1.2", "0" * 64)
    assert not stays_local(folder)
    # And back to the first one, whose server is still there
    digest = hashlib.sha256((folder / "versions/1.20.4/paper-1.20.4.jar").read_bytes())
    _launcher(folder, "1.20.4", digest.hexdigest())
    assert stays_local(folder)


def test_a_change_of_version_closes_the_one_left_open(tmp_path: Path) -> None:
    folder = _paper(tmp_path)
    _apply(folder)
    assert endpoint(folder) is not None
    _paper(folder, knows=False, version="1.12.2")
    _apply(folder)
    assert endpoint(folder) is None
    assert "rcon.ip" not in read_properties(folder / "server.properties")


def test_another_build_of_the_same_version_is_not_the_one_that_runs(tmp_path: Path) -> None:
    folder = _paper(tmp_path)
    _inner(folder / "versions/26.1.2/paper-26.1.2.jar", knows=True, mark="older build")
    assert not stays_local(folder)


@pytest.mark.parametrize(
    "line",
    [
        "",
        "not a list",
        "{digest}\t1\t../outside.jar",
        "{digest}\t1\t/outside.jar",
        "{digest}\t1\tC:/outside.jar",
        "{digest}\t1\ta.jar\n{digest}\t2\tb.jar",
    ],
)
def test_a_launcher_that_is_not_understood_opens_nothing(tmp_path: Path, line: str) -> None:
    folder = tmp_path / "server"
    digest = _inner(tmp_path / "server/outside.jar", knows=True)
    for name in ("a.jar", "b.jar"):
        _inner(folder / "versions" / name, knows=True)
    with zipfile.ZipFile(folder / "server.jar", "w") as archive:
        archive.writestr("META-INF/versions.list", line.format(digest=digest))
    assert not stays_local(folder)
    (folder / "server.jar").write_bytes(b"not a jar")
    assert not stays_local(folder)


def test_an_older_paper_names_its_server_another_way(tmp_path: Path) -> None:
    """Up to 1.17.1: ``patch.properties``, and ``cache/patched_<version>.jar``."""
    digest = _inner(tmp_path / "cache/patched_1.16.5.jar", knows=True)
    _inner(tmp_path / "cache/patched_1.12.2.jar", knows=False)

    def launcher(version: str, fingerprint: str) -> None:
        with zipfile.ZipFile(tmp_path / "server.jar", "w") as archive:
            text = f"#x\npatch=paperMC.patch\npatchedHash={fingerprint}\nversion={version}\n"
            archive.writestr("patch.properties", text)

    launcher("1.16.5", digest.upper())
    assert stays_local(tmp_path)
    launcher("1.12.2", digest.upper())  # not the server it announces
    assert not stays_local(tmp_path)
    launcher("../cache/patched_1.16.5", digest.upper())
    assert not stays_local(tmp_path)
    launcher("1.16.5", digest.upper())
    (tmp_path / "paperclip.properties").write_text("version=1.12.2")  # may run another one
    assert not stays_local(tmp_path)


def test_it_is_closed_again(tmp_path: Path) -> None:
    folder = _paper(tmp_path)
    _apply(folder)
    _apply(folder, wanted=False)
    values = read_properties(folder / "server.properties")
    assert (values["enable-rcon"], values["rcon.password"]) == ("false", "")
    assert "rcon.ip" not in values
    assert endpoint(folder) is None


def test_the_users_own_is_never_touched(tmp_path: Path) -> None:
    folder = _paper(tmp_path)
    own = {"enable-rcon": "true", "rcon.port": "25575", "rcon.password": "mine"}
    update_properties(folder, own)
    for wanted in (True, False):
        assert rcon_changes(folder, PAPER, 41234, wanted=wanted) == ({}, set())
    assert endpoint(folder) == RconEndpoint(25575, "mine", ours=False)


def test_the_settings_page_does_not_show_ours(tmp_path: Path) -> None:
    folder = _paper(tmp_path)
    _apply(folder)
    view = read_view(read_entries(folder / "server.properties"), exists=True)
    shown = {entry.key: (entry.value, entry.has_value) for entry in view.entries}
    assert shown["enable-rcon"] == ("false", True)
    assert shown["rcon.password"] == (None, False)
    assert "rcon.ip" not in shown


def test_the_password_only_goes_to_the_server_itself(server: FakeRcon) -> None:
    mine = psutil.Process(os.getpid())
    assert is_listening(mine, RconEndpoint(server.port, "x", ours=True))
    assert not is_listening(mine, RconEndpoint(server.port + 1, "x", ours=True))
    parent = mine.parent()
    if parent is not None:
        assert not is_listening(parent, RconEndpoint(server.port, "x", ours=True))
