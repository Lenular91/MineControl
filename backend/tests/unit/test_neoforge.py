from pathlib import Path

import httpx2
import pytest

from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.neoforge import API_URL, NeoForgeCatalog, parse_build
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

# Shapes copied from the real maven.neoforged.net list (December 2026), trimmed.
VERSIONS = [
    "0.25w14craftmine.3-beta",  # April Fools: ignored
    "21.1.199",
    "21.1.200",
    "21.1.9",
    "21.0.167",
    "21.0.168-beta",
    "21.6.20-beta",  # betas only
    "26.1.0.0-alpha.1+snapshot-1",  # snapshot build: ignored
    "26.3.0.118",
    "26.3.0.119-beta",
    "26.3.0.99",
    "26.1.1.5-beta",
    "1.2.3",  # no Minecraft version: ignored
]


class NeoForge:
    def __init__(self) -> None:
        self.online = True
        self.requests: list[str] = []
        self.document: object = {"isSnapshot": False, "versions": VERSIONS}

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(str(request.url))
        if not self.online:
            raise httpx2.ConnectError("offline", request=request)
        if str(request.url) != API_URL:
            return httpx2.Response(404, text="Not Found")
        return httpx2.Response(200, json=self.document)


@pytest.fixture
def neoforge() -> NeoForge:
    return NeoForge()


@pytest.fixture
def catalog(tmp_path: Path, neoforge: NeoForge) -> NeoForgeCatalog:
    client = build_http_client(transport=httpx2.MockTransport(neoforge))
    return NeoForgeCatalog(RemoteJson(client, JsonCache(tmp_path / "cache")))


@pytest.mark.parametrize(
    ("version", "minecraft", "beta"),
    [
        ("21.1.200", "1.21.1", False),
        ("21.0.167", "1.21", False),
        ("20.2.3-beta", "1.20.2", True),
        ("26.3.0.119", "26.3", False),
        ("26.1.1.5-beta", "26.1.1", True),
    ],
)
def test_build_names_its_minecraft_version(version: str, minecraft: str, beta: bool) -> None:
    build = parse_build(version)

    assert build is not None
    assert (build.minecraft_version, build.beta) == (minecraft, beta)


@pytest.mark.parametrize(
    "version",
    [
        "0.25w14craftmine.3-beta",
        "26.1.0.0-alpha.1+snapshot-1",
        "1.2.3",
        "21.1.200.4",  # old scheme with four parts
        "26.3.0",  # year scheme with three parts
        "21.1.200; calc",
    ],
)
def test_other_shapes_are_ignored(version: str) -> None:
    assert parse_build(version) is None


def test_lines_by_minecraft_version(catalog: NeoForgeCatalog) -> None:
    lines = catalog.versions().lines

    assert set(lines) == {"1.21.1", "1.21", "1.21.6", "26.3", "26.1.1"}
    # Numbers compare as numbers: 200 > 199 > 9.
    assert (lines["1.21.1"].stable, lines["1.21.1"].latest_beta) == ("21.1.200", None)
    assert lines["1.21.1"].builds == 3
    assert (lines["1.21"].stable, lines["1.21"].latest_beta) == ("21.0.167", "21.0.168-beta")
    assert (lines["26.3"].stable, lines["26.3"].latest_beta) == ("26.3.0.118", "26.3.0.119-beta")
    assert (lines["1.21.6"].stable, lines["1.21.6"].latest_beta) == (None, "21.6.20-beta")


def test_line_for_a_version_neoforge_does_not_cover(catalog: NeoForgeCatalog) -> None:
    assert catalog.line("26.3").stable == "26.3.0.118"
    with pytest.raises(NotFoundError) as error:
        catalog.line("1.18")

    assert error.value.code == "neoforge_version_not_found"


@pytest.mark.parametrize("document", [{"versions": "21.1.200"}, ["21.1.200"], {}])
def test_unexpected_list_is_refused(
    catalog: NeoForgeCatalog, neoforge: NeoForge, document: object
) -> None:
    neoforge.document = document

    with pytest.raises(UnavailableError):
        catalog.versions()


def test_offline_with_cache(catalog: NeoForgeCatalog, neoforge: NeoForge) -> None:
    catalog.versions()
    neoforge.online = False

    result = catalog.versions(refresh=True)

    assert "26.3" in result.ids
    assert result.stale
