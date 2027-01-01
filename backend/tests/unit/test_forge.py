from pathlib import Path

import httpx2
import pytest

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.forge import ForgeCatalog, is_supported
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from support.forge import Forge


@pytest.fixture
def forge() -> Forge:
    return Forge()


@pytest.fixture
def catalog(tmp_path: Path, forge: Forge) -> ForgeCatalog:
    client = build_http_client(transport=httpx2.MockTransport(forge))
    return ForgeCatalog(RemoteJson(client, JsonCache(tmp_path / "cache")))


@pytest.mark.parametrize(
    ("minecraft", "supported"),
    [("1.12.2", False), ("1.13", True), ("1.13.2", True), ("1.20.1", True), ("26.1.1", True)],
)
def test_forge_is_installed_from_1_13_on(minecraft: str, supported: bool) -> None:
    assert is_supported(minecraft) is supported


def test_lines_by_minecraft_version(catalog: ForgeCatalog) -> None:
    lines = catalog.versions().lines

    assert set(lines) == {"1.12.2", "1.16.5", "1.20.1", "1.21.4", "26.1.1", "26.3"}
    assert (lines["1.20.1"].recommended, lines["1.20.1"].latest) == ("47.4.28", "47.4.29")
    assert (lines["1.21.4"].recommended, lines["1.21.4"].latest) == ("54.1.22", None)
    assert (lines["26.1.1"].recommended, lines["26.1.1"].latest) == (None, "63.0.2")
    assert not lines["1.12.2"].supported


def test_ids_are_the_versions_minecontrol_installs(catalog: ForgeCatalog) -> None:
    assert catalog.versions().ids == {"1.16.5", "1.20.1", "1.21.4", "26.1.1", "26.3"}


@pytest.mark.parametrize("minecraft", ["1.18", "1.12.2"])
def test_line_for_a_version_forge_is_not_installed_for(
    catalog: ForgeCatalog, minecraft: str
) -> None:
    assert catalog.line("26.3").recommended == "66.1.9"
    with pytest.raises(NotFoundError) as error:
        catalog.line(minecraft)

    assert error.value.code == "forge_version_not_found"


@pytest.mark.parametrize("document", [{"promos": ["47.4.28"]}, ["47.4.28"], {}])
def test_unexpected_promotions_are_refused(
    catalog: ForgeCatalog, forge: Forge, document: object
) -> None:
    forge.document = document

    with pytest.raises(UnavailableError):
        catalog.versions()


def test_offline_with_cache(catalog: ForgeCatalog, forge: Forge) -> None:
    catalog.versions()
    forge.online = False

    result = catalog.versions(refresh=True)

    assert "26.3" in result.ids
    assert result.stale
