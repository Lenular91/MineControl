"""The installer of the mini PC (installer/linux/install.sh), run with a false systemd.

What an update must never do: leave the machine without a program that works (ADR 0103).
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

LINUX = Path(__file__).resolve().parents[3] / "installer" / "linux"
DASH = shutil.which("dash")  # the ``sh`` of Debian
SHELL = DASH or shutil.which("sh")
SH = "dash" if DASH else "sh"
pytestmark = pytest.mark.skipif(SHELL is None, reason="needs a Unix shell")

# ``systemctl``: the service answers if the program put in place says so.
_SYSTEMCTL = """#!/bin/sh
echo "$*" >> "$ROOT/calls"
if [ -e "$ROOT/cut" ] && [ "$*" = "$(cat "$ROOT/cut")" ]; then
    rm "$ROOT/cut"
    kill -s HUP "$PPID"  # the SSH connection is lost
fi
if [ -e "$ROOT/refused" ] && [ "$*" = "$(cat "$ROOT/refused")" ]; then
    rm "$ROOT/refused"
    exit 1
fi
case $* in
    "is-active --quiet minecontrol") [ -e "$ROOT/active" ] ;;
    "show -p ActiveState -p MainPID minecontrol")
        if [ -e "$ROOT/state" ]; then cat "$ROOT/state"
        elif [ -e "$ROOT/active" ]; then printf 'MainPID=42\\nActiveState=active\\n'
        else printf 'MainPID=0\\nActiveState=inactive\\n'; fi ;;
    "stop minecontrol")
        [ ! -e "$ROOT/opt/minecontrol/refuses-to-stop" ] || exit 1
        [ ! -e "$ROOT/opt/minecontrol/never-stops" ] || exit 0
        rm -f "$ROOT/active" "$ROOT/state" ;;
    "restart minecontrol")
        rm -f "$ROOT/active"
        [ -d "$ROOT/opt/minecontrol" ] && [ ! -e "$ROOT/opt/minecontrol/no-start" ] || exit 1
        : > "$ROOT/active"
        if [ -e "$ROOT/opt/minecontrol/migrates" ]; then
            echo newer > "$ROOT/data/database/minecontrol.db"
        fi ;;
esac
"""
# The program's Python: it loads, and the health page answers when it is a good one.
_PYTHON = """#!/bin/sh
case $* in
    *urlopen*) [ -e "$ROOT/active" ] && [ ! -e "$(dirname "$0")/../../broken" ] ;;
esac
"""
_STUBS = {
    "systemctl": _SYSTEMCTL,
    "id": '#!/bin/sh\n[ "$1" != -u ] || echo 0\n',
    "uname": "#!/bin/sh\necho x86_64\n",
    "chown": "#!/bin/sh\n",
    "sleep": "#!/bin/sh\n",
    "sync": "#!/bin/sh\n",
    "hostname": "#!/bin/sh\necho 192.0.2.1\n",
}


class Machine:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.opt = root / "opt"
        self.database = root / "data" / "database" / "minecontrol.db"
        self.unit = root / "minecontrol.service"
        self.bin = root / "bin"
        for folder in (self.opt, self.database.parent, self.bin):
            folder.mkdir(parents=True)
        for name, text in _STUBS.items():
            self._script(self.bin / name, text)

    @staticmethod
    def _script(path: Path, text: str) -> None:
        path.write_bytes(text.encode())
        path.chmod(0o755)

    def _moved(self, text: str) -> str:
        """The script's own paths, moved into the test's folder."""
        root = self.root.as_posix()
        text = text.replace(
            "/etc/systemd/system/minecontrol.service", f"{root}/minecontrol.service"
        )
        return re.sub(r"(?<![\w/])/opt/", f"{root}/opt/", text).replace(
            "/var/lib/minecontrol", f"{root}/data"
        )

    def program(self, folder: Path, version: str, *marks: str) -> None:
        (folder / "python" / "bin").mkdir(parents=True)
        self._script(folder / "python" / "bin" / "python3", _PYTHON)
        (folder / "version").write_text(version)
        for mark in marks:
            (folder / mark).touch()

    def installed(self, version: str, *marks: str) -> None:
        self.program(self.opt / "minecontrol", version, *marks)
        self.unit.write_text(f"unit {version}")
        self.database.write_text(f"played with {version}")
        (self.root / "active").touch()

    def package(self, version: str, *marks: str) -> Path:
        """As the archive, except what a test needs to tell the versions apart."""
        folder = self.root / f"package-{version}"
        self.program(folder, version, *marks)
        (folder / "frontend").mkdir()
        (folder / "minecontrol.service").write_text(f"unit {version}")
        text = self._moved((LINUX / "install.sh").read_text(encoding="utf-8"))
        extra = " ".join(f'"$HERE/{name}"' for name in ("version", *marks))
        text = text.replace('"$HERE/frontend" ', f'"$HERE/frontend" {extra} ')
        self._script(folder / "install.sh", text)
        return folder

    def run(self, command: str) -> tuple[int, str]:
        assert SHELL is not None
        root = self.root.as_posix()
        # The path of a Windows folder has a colon: ``cd`` gives it the shell's own form
        start = f'cd "{root}/bin" && PATH="$(pwd):$PATH" && export PATH && cd "{root}" && '
        done = subprocess.run(  # noqa: S603
            [SHELL, "-c", f'ROOT="{root}"; export ROOT; {start}{command}'],
            input=b"o\n",  # no Windows line ending
            capture_output=True,
            timeout=100,
            check=False,
        )
        return done.returncode, (done.stdout + done.stderr).decode()

    def install(self, version: str, *marks: str) -> tuple[int, str]:
        folder = self.package(version, *marks)
        return self.run(f'{SH} "{folder.as_posix()}/install.sh"')

    def version(self) -> str:
        return (self.opt / "minecontrol" / "version").read_text()

    def left(self) -> list[str]:
        return sorted(path.name for path in self.opt.iterdir())


@pytest.fixture
def machine(tmp_path: Path) -> Machine:
    return Machine(tmp_path / "machine")


def test_a_first_install(machine: Machine) -> None:
    code, said = machine.install("1")
    assert code == 0, said
    assert (machine.version(), machine.left()) == ("1", ["minecontrol"])
    assert machine.unit.read_text() == "unit 1"


def test_an_update(machine: Machine) -> None:
    machine.installed("1")
    code, said = machine.install("2", "migrates")
    assert code == 0, said
    assert (machine.version(), machine.left()) == ("2", ["minecontrol"])
    assert machine.database.read_text() == "newer\n"  # the older one is not put back


def test_a_version_that_does_not_answer_is_taken_back(machine: Machine) -> None:
    machine.installed("1")
    (machine.database.parent / "minecontrol.db-wal").write_text("last round")
    code, said = machine.install("2", "migrates", "broken")
    assert code == 1
    assert "La version d'avant est de nouveau en marche" in said
    assert (machine.version(), machine.unit.read_text()) == ("1", "unit 1")
    assert machine.database.read_text() == "played with 1"
    assert (machine.database.parent / "minecontrol.db-wal").read_text() == "last round"
    assert (machine.root / "active").exists()
    assert machine.left() == ["minecontrol"]
    # What the newer one wrote is never thrown away
    (aside,) = machine.database.parent.glob("refused-*")
    assert (aside / "minecontrol.db").read_text() == "newer\n"


def _is_back(machine: Machine) -> None:
    """The older version runs again, with its database and its service."""
    assert (machine.version(), machine.unit.read_text()) == ("1", "unit 1")
    assert machine.database.read_text() == "played with 1"
    assert (machine.database.parent / "minecontrol.db-wal").read_text() == "last round"
    assert (machine.root / "active").exists()
    assert machine.left() == ["minecontrol"]


@pytest.fixture
def older(machine: Machine) -> Machine:
    machine.installed("1")
    (machine.database.parent / "minecontrol.db-wal").write_text("last round")
    return machine


def test_a_version_that_systemd_cannot_start_is_taken_back(older: Machine) -> None:
    """``systemctl restart`` fails at once: nothing ever answers."""
    code, said = older.install("2", "no-start")
    assert code == 1
    assert "La version d'avant est de nouveau en marche" in said
    _is_back(older)


@pytest.mark.parametrize(
    "call", ["daemon-reload", "enable --quiet minecontrol", "restart minecontrol"]
)
def test_any_refusal_of_systemd_takes_the_version_back(older: Machine, call: str) -> None:
    (older.root / "refused").write_text(call)
    code, said = older.install("2")
    assert code == 1
    assert "La version d'avant est de nouveau en marche" in said
    _is_back(older)


@pytest.mark.parametrize(
    "call",
    [
        "stop minecontrol",
        "daemon-reload",
        "enable --quiet minecontrol",
        "restart minecontrol",
    ],
)
def test_a_lost_connection_takes_the_version_back(older: Machine, call: str) -> None:
    (older.root / "cut").write_text(call)
    assert older.install("2", "migrates")[0] == 1
    assert not (older.root / "cut").exists()
    _is_back(older)


def test_a_move_that_fails_takes_the_version_back(older: Machine) -> None:
    folder = older.package("2")
    mark, new = older.root / "moved", f"{older.opt.as_posix()}/minecontrol.new"
    older._script(
        older.bin / "mv",
        f'''#!/bin/sh
if [ "$1" = "{new}" ] && [ ! -e "{mark.as_posix()}" ]; then : > "{mark.as_posix()}"; exit 1; fi
exec /usr/bin/mv "$@"
''',
    )
    assert older.run(f'{SH} "{folder.as_posix()}/install.sh"')[0] == 1
    _is_back(older)


def test_when_the_older_one_does_not_start_either_it_is_said(older: Machine) -> None:
    (older.opt / "minecontrol" / "no-start").touch()
    code, said = older.install("2", "no-start")
    assert code == 1
    assert "la version d'avant ne répond pas non plus" in said
    assert (older.version(), older.database.read_text()) == ("1", "played with 1")
    assert older.unit.read_text() == "unit 1"


def test_no_room_to_put_the_database_back_loses_nothing(older: Machine) -> None:
    folder = older.package("2", "migrates", "broken")
    older._script(
        older.bin / "cp",
        """#!/bin/sh
case $* in *minecontrol.saved/minecontrol.db*) exit 1 ;; esac
exec /usr/bin/cp "$@"
""",
    )
    code, said = older.run(f'{SH} "{folder.as_posix()}/install.sh"')
    assert code == 1
    (saved,) = older.opt.glob("minecontrol.saved-*")
    assert saved.name in said
    assert (saved / "minecontrol.db").read_text() == "played with 1"
    assert older.database.read_text() == "newer\n"
    assert older.version() == "1"
    # The older program must not write in the newer one's database
    assert not (older.root / "active").exists()


@pytest.mark.parametrize("mark", ["refuses-to-stop", "never-stops"])
def test_the_database_of_a_running_service_is_never_touched(older: Machine, mark: str) -> None:
    """The newer version does not answer, and does not stop either: it may still be writing."""
    code, said = older.install("2", "migrates", "broken", mark)
    assert code == 1
    assert "ne s'arrête pas" in said
    assert "de nouveau en marche" not in said
    assert older.database.read_text() == "newer\n"
    assert (older.database.parent / "minecontrol.db-wal").read_text() == "last round"
    assert not list(older.database.parent.glob("refused-*"))
    # Nothing else moved: everything needed to go back is still there
    assert (older.version(), older.unit.read_text()) == ("2", "unit 2")
    saved = older.opt / "minecontrol.saved"
    assert (saved / "minecontrol.db").read_text() == "played with 1"
    assert (older.opt / "minecontrol.old" / "version").read_text() == "1"

    # Once it is stopped, the installer goes on from there
    (older.opt / "minecontrol" / mark).unlink()
    code, said = older.install("3", "broken")
    assert (code, "de nouveau en marche" in said) == (1, True), said
    _is_back(older)


@pytest.mark.parametrize("mark", ["refuses-to-stop", "never-stops"])
def test_an_update_does_not_begin_before_the_service_is_stopped(
    machine: Machine, mark: str
) -> None:
    machine.installed("1", mark)
    assert machine.install("2", "migrates")[0] == 1
    assert (machine.version(), machine.left()) == ("1", ["minecontrol"])
    assert (machine.unit.read_text(), machine.database.read_text()) == ("unit 1", "played with 1")
    assert (machine.root / "active").exists()


@pytest.mark.parametrize(
    "state",
    [
        "MainPID=42\nActiveState=deactivating\n",
        "MainPID=0\nActiveState=activating\n",
        "MainPID=42\nActiveState=failed\n",
        "",  # systemd does not answer
    ],
)
def test_a_service_between_two_states_is_not_stopped(machine: Machine, state: str) -> None:
    machine.installed("1")
    (machine.root / "active").unlink()
    (machine.root / "state").write_bytes(state.encode())
    code, said = machine.install("2")
    assert code == 0, said
    calls = (machine.root / "calls").read_text().splitlines()
    assert calls.index("stop minecontrol") < calls.index("daemon-reload")


def test_a_first_install_that_systemd_cannot_start_stays(machine: Machine) -> None:
    code, said = machine.install("1", "no-start")
    assert code == 1
    assert "ne répond pas" in said
    assert machine.version() == "1"


def test_a_first_install_that_does_not_answer_stays(machine: Machine) -> None:
    code, said = machine.install("1", "broken")
    assert code == 1
    assert "ne répond pas" in said
    assert machine.version() == "1"  # its journal tells why


def test_an_update_cut_before_the_check(machine: Machine) -> None:
    """The power went once the newer program was in place, and it does not work. Installing
    another one that does not either still ends with the one that did."""
    machine.installed("1")
    saved = machine.opt / "minecontrol.saved"
    (machine.opt / "minecontrol").rename(machine.opt / "minecontrol.old")
    machine.program(machine.opt / "minecontrol", "2", "broken")
    saved.mkdir()
    (saved / "minecontrol.service").write_text("unit 1")
    (saved / "minecontrol.db").write_text("played with 1")
    machine.unit.write_text("unit 2")
    machine.database.write_text("newer")
    (machine.root / "active").unlink()

    code, said = machine.install("3", "broken")
    assert code == 1, said
    assert "de nouveau en marche" in said, said
    assert (machine.version(), machine.unit.read_text()) == ("1", "unit 1")
    assert machine.database.read_text() == "played with 1"


def test_an_older_leftover_is_not_the_version_to_go_back_to(machine: Machine) -> None:
    """The program in place answers: it is the good one, whatever else is there."""
    machine.installed("2")
    machine.program(machine.opt / "minecontrol.old", "1")
    assert machine.install("3", "broken")[0] == 1
    assert (machine.version(), machine.database.read_text()) == ("2", "played with 2")


def test_the_service_repairs_a_cut_between_two_moves(machine: Machine) -> None:
    unit = machine._moved((LINUX / "minecontrol.service").read_text(encoding="utf-8"))
    found = re.search(r"^ExecStartPre=\+/bin/sh -c '(.+)'$", unit, re.M)
    assert found is not None
    command = f"sh -c '{found.group(1)}'"
    machine.program(machine.opt / "minecontrol.old", "1")
    assert machine.run(command)[0] == 0
    assert (machine.version(), machine.left()) == ("1", ["minecontrol"])
    machine.program(machine.opt / "minecontrol.old", "0")  # nothing to repair: nothing moves
    assert machine.run(command)[0] == 0
    assert machine.version() == "1"


def test_nothing_changes_without_a_yes(machine: Machine) -> None:
    machine.installed("1")
    folder = machine.package("2")
    code, _ = machine.run(f'echo n | {SH} "{folder.as_posix()}/install.sh"')
    assert code == 0
    assert (machine.version(), machine.left()) == ("1", ["minecontrol"])
    assert (machine.root / "active").exists()


def test_a_full_disk_leaves_minecontrol_running(machine: Machine) -> None:
    machine.installed("1")
    folder = machine.package("2")
    machine._script(machine.bin / "install", "#!/bin/sh\nexit 1\n")
    assert machine.run(f'{SH} "{folder.as_posix()}/install.sh"')[0] == 1
    assert (machine.version(), machine.unit.read_text()) == ("1", "unit 1")
    assert (machine.root / "active").exists()
