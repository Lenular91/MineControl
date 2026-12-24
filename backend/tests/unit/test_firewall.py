import pytest

from minecontrol.services.errors import UnavailableError
from minecontrol.services.firewall import ERROR_CANCELLED, FirewallError, allow_port


def test_netsh_gets_fixed_arguments() -> None:
    calls: list[tuple[str, str]] = []

    def run(executable: str, arguments: str) -> int:
        calls.append((executable, arguments))
        return 0

    allow_port('Survie "& del *', 25566, run)

    assert calls == [
        (
            "netsh",
            'advfirewall firewall add rule name="MineControl - Survie & del *" dir=in '
            "action=allow protocol=TCP localport=25566 profile=private",
        )
    ]


def test_refused_in_windows() -> None:
    with pytest.raises(FirewallError) as error:
        allow_port("Survie", 25565, lambda executable, arguments: ERROR_CANCELLED)

    assert error.value.code == "firewall_cancelled"


def test_netsh_failure() -> None:
    with pytest.raises(UnavailableError) as error:
        allow_port("Survie", 25565, lambda executable, arguments: 1)

    assert error.value.code == "firewall_failed"


def test_port_out_of_range() -> None:
    with pytest.raises(ValueError, match="Invalid port"):
        allow_port("Survie", 70000, lambda executable, arguments: 0)


def test_linux_keeps_its_firewall_as_it_is(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("minecontrol.services.firewall.WINDOWS", False)
    with pytest.raises(UnavailableError) as error:
        allow_port("Survie", 25565)

    assert error.value.code == "firewall_not_managed"
