import pytest
from fastapi.testclient import TestClient
from test_server_create_api import Setup, _create, _wait
from test_server_create_api import setup as setup  # fixtures

from minecontrol.services.errors import RuleViolationError
from minecontrol.services.server_properties import read_properties
from minecontrol.services.servers import MAX_MOTD_LENGTH, clean_motd

TWO_LINES = "§6§lMon Serveur\n§aSurvie"


def _code(value: str) -> str:
    with pytest.raises(RuleViolationError) as caught:
        clean_motd(value)
    return caught.value.code


def test_motd_two_lines_written(client: TestClient, setup: Setup) -> None:
    server_id = _create(client, motd=TWO_LINES).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"

    path = setup.servers_dir / server_id / "server.properties"
    raw = path.read_text(encoding="ascii")

    assert "motd=\\u00A76\\u00A7lMon Serveur\\n\\u00A7aSurvie" in raw
    assert read_properties(path)["motd"] == TWO_LINES
    assert client.get(f"/api/v1/servers/{server_id}").json()["motd"] == TWO_LINES


def test_motd_three_lines() -> None:
    assert _code("a\nb\nc") == "invalid_motd"


def test_motd_three_lines_api(client: TestClient, setup: Setup) -> None:
    response = _create(client, motd="a\nb\nc")

    assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid_motd")


def test_motd_crlf_normalized() -> None:
    assert clean_motd("Salut\r\nSurvie") == "Salut\nSurvie"
    assert clean_motd("Salut\rSurvie") == "Salut\nSurvie"


def test_motd_256() -> None:
    assert MAX_MOTD_LENGTH == 256
    assert clean_motd("m" * 256) == "m" * 256
    assert _code("m" * 257) == "invalid_motd"


def test_motd_leading_spaces_kept() -> None:
    assert clean_motd("     Centré  \n   Bas ") == "     Centré\n   Bas"


def test_motd_tab_refused() -> None:
    assert _code("Salut\tSurvie") == "invalid_motd"


def test_motd_empty_allowed() -> None:
    assert clean_motd("") == ""
