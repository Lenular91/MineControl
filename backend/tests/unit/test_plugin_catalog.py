import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_plugins import _code, _server
from test_server_create_api import Setup

from minecontrol.db.models import PluginSource
from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.plugin_catalog import (
    CatalogProject,
    PluginCatalog,
    PluginCategory,
    PluginSort,
    SourceResult,
    VersionChannel,
    merge,
    merge_key,
)
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

SHA512 = "ab" * 64
SHA256 = "cd" * 32


def _modrinth_version(**overrides: Any) -> dict[str, Any]:
    version: dict[str, Any] = {
        "id": "v1aaaaaa",
        "project_id": "LuckPrms",
        "name": "LuckPerms 5.5",
        "version_number": "5.5.0",
        "version_type": "release",
        "status": "listed",
        "date_published": "2026-11-01T10:00:00Z",
        "files": [
            {
                "url": "https://cdn.modrinth.com/data/LuckPrms/versions/v1/LuckPerms-5.5.0.jar",
                "filename": "LuckPerms-5.5.0.jar",
                "primary": True,
                "size": 1234,
                "hashes": {"sha512": SHA512.upper(), "sha1": "00" * 20},
            }
        ],
        "dependencies": [
            {"project_id": "VaultApi", "dependency_type": "required"},
            {"project_id": "Optional", "dependency_type": "optional"},
        ],
    }
    version.update(overrides)
    return version


def _hangar_version(**overrides: Any) -> dict[str, Any]:
    version: dict[str, Any] = {
        "name": "2.11.6",
        "createdAt": "2026-10-01T10:00:00Z",
        "channel": {"name": "Release"},
        "downloads": {
            "PAPER": {
                "fileInfo": {
                    "name": "PlaceholderAPI-2.11.6.jar",
                    "sizeBytes": 999,
                    "sha256Hash": SHA256,
                },
                "externalUrl": None,
                "downloadUrl": "https://hangarcdn.papermc.io/plugins/HelpChat/PlaceholderAPI/versions/2.11.6/PAPER/PlaceholderAPI-2.11.6.jar",
            }
        },
        "pluginDependencies": {
            "PAPER": [
                {"name": "Vault", "required": True, "projectId": None},
                {"name": "Extra", "required": False},
            ]
        },
    }
    version.update(overrides)
    return version


class PluginSources:
    """Modrinth and Hangar behind one fake transport; documents by path."""

    def __init__(self) -> None:
        self.documents: dict[str, Any] = {
            "/v2/search": {
                "hits": [
                    {
                        "project_id": "LuckPrms",
                        "slug": "luckperms",
                        "title": "LuckPerms",
                        "description": "A permissions plugin",
                        "author": "Luck",
                        "downloads": 5000,
                        "icon_url": "https://cdn.modrinth.com/icon.png",
                        "date_modified": "2026-11-01T10:00:00Z",
                        "categories": ["paper", "spigot", "management", "utility"],
                    },
                    {"project_id": "bad id!", "title": "Ignored"},
                ],
                "total_hits": 41,
            },
            "/v2/project/LuckPrms/version": [
                _modrinth_version(),
                _modrinth_version(
                    id="v2bbbbbb",
                    version_number="5.6.0-beta",
                    version_type="beta",
                    date_published="2026-11-20T10:00:00Z",
                    dependencies=[],
                ),
                _modrinth_version(id="v0hidden", status="draft"),
            ],
            "/v2/projects": [{"id": "VaultApi", "title": "Vault"}],
            "/api/v1/projects": {
                "pagination": {"count": 3},
                "result": [
                    {
                        "name": "PlaceholderAPI",
                        "namespace": {"owner": "HelpChat", "slug": "PlaceholderAPI"},
                        "description": "Placeholders",
                        "stats": {"downloads": 900},
                        "avatarUrl": "https://hangarcdn.papermc.io/avatars/p.webp",
                        "lastUpdated": "2026-10-01T10:00:00Z",
                        "category": "chat",
                    }
                ],
            },
            "/api/v1/projects/PlaceholderAPI/versions": {
                "result": [
                    _hangar_version(),
                    _hangar_version(
                        name="3.0.0",
                        createdAt="2026-11-01T10:00:00Z",
                        channel={"name": "Snapshot"},
                        downloads={
                            "PAPER": {
                                "fileInfo": None,
                                "externalUrl": "https://github.com/example/releases",
                                "downloadUrl": None,
                            }
                        },
                        pluginDependencies={},
                    ),
                    _hangar_version(name="velocity-only", downloads={"VELOCITY": {}}),
                ]
            },
        }
        self.down: set[str] = set()
        self.requests: list[httpx2.URL] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request.url)
        if request.url.host in self.down:
            raise httpx2.ConnectError("down", request=request)
        document = self.documents.get(request.url.path)
        if document is None:
            return httpx2.Response(404)
        return httpx2.Response(200, content=json.dumps(document).encode())

    def params(self, path: str) -> dict[str, str]:
        url = next(url for url in self.requests if url.path == path)
        return dict(url.params)

    def param_list(self, path: str, name: str) -> list[str]:
        url = next(url for url in self.requests if url.path == path)
        return url.params.get_list(name)


@pytest.fixture
def fake() -> PluginSources:
    return PluginSources()


@pytest.fixture
def catalog(fake: PluginSources, tmp_path: Path) -> PluginCatalog:
    http = build_http_client(transport=httpx2.MockTransport(fake))
    return PluginCatalog(RemoteJson(http, JsonCache(tmp_path / "cache")))


# --------------------------------------------------------------------------- search


def test_search_both_sources(catalog: PluginCatalog, fake: PluginSources) -> None:
    modrinth, hangar = catalog.search(
        "  perms ", "26.3", sources=[PluginSource.MODRINTH, PluginSource.HANGAR], offset=20
    )

    assert (modrinth.total, modrinth.error_code) == (41, None)
    assert [project.project_id for project in modrinth.projects] == ["LuckPrms"]  # bad id dropped
    assert modrinth.projects[0].page_url == "https://modrinth.com/plugin/luckperms"
    facets = json.loads(fake.params("/v2/search")["facets"])
    assert ["versions:26.3"] in facets
    assert ["project_type:plugin"] in facets
    assert fake.params("/v2/search")["query"] == "perms"
    assert fake.params("/v2/search")["offset"] == "20"

    assert hangar.total == 3
    assert hangar.projects[0].project_id == "PlaceholderAPI"
    assert hangar.projects[0].author == "HelpChat"
    assert hangar.projects[0].page_url == "https://hangar.papermc.io/HelpChat/PlaceholderAPI"
    assert fake.params("/api/v1/projects")["platform"] == "PAPER"
    assert fake.params("/api/v1/projects")["version"] == "26.3"


def test_an_empty_query_lists_the_most_downloaded(
    catalog: PluginCatalog, fake: PluginSources
) -> None:
    catalog.search("", "26.3", sources=list(PluginSource))

    assert fake.params("/v2/search")["index"] == "downloads"
    assert fake.params("/api/v1/projects")["sort"] == "-downloads"  # "downloads" is ascending
    assert "query" not in fake.params("/api/v1/projects")


def test_a_query_is_sorted_by_relevance(catalog: PluginCatalog, fake: PluginSources) -> None:
    catalog.search("perms", "26.3", sources=list(PluginSource))

    assert fake.params("/v2/search")["index"] == "relevance"
    assert "sort" not in fake.params("/api/v1/projects")  # Hangar's own order for a query


@pytest.mark.parametrize(
    ("sort", "modrinth", "hangar"),
    [
        (PluginSort.DOWNLOADS, "downloads", "-downloads"),
        (PluginSort.UPDATED, "updated", "-updated"),
        (PluginSort.NEWEST, "newest", "-newest"),
    ],
)
def test_the_chosen_order_reaches_both_sources(
    catalog: PluginCatalog, fake: PluginSources, sort: PluginSort, modrinth: str, hangar: str
) -> None:
    catalog.search("perms", "26.3", sources=list(PluginSource), sort=sort)

    assert fake.params("/v2/search")["index"] == modrinth
    assert fake.params("/api/v1/projects")["sort"] == hangar


def test_a_category_is_translated_for_each_source(
    catalog: PluginCatalog, fake: PluginSources
) -> None:
    catalog.search("", "26.3", sources=list(PluginSource), category=PluginCategory.WORLD)

    facets = json.loads(fake.params("/v2/search")["facets"])
    assert ["categories:worldgen", "categories:decoration"] in facets
    assert ["versions:26.3"] in facets  # still filtered by version and loader
    assert fake.param_list("/api/v1/projects", "category") == ["world_management"]


def test_a_category_a_source_lacks_is_not_searched_there(
    catalog: PluginCatalog, fake: PluginSources
) -> None:
    modrinth, hangar = catalog.search(
        "", "26.3", sources=list(PluginSource), category=PluginCategory.PROTECTION
    )

    assert (modrinth.skipped, modrinth.projects, modrinth.error_code) == (True, [], None)
    assert all(url.host != "api.modrinth.com" for url in fake.requests)
    assert not hangar.skipped
    assert fake.param_list("/api/v1/projects", "category") == ["protection"]


def test_projects_carry_their_categories(catalog: PluginCatalog) -> None:
    modrinth, hangar = catalog.search("", "26.3", sources=list(PluginSource))

    # Loaders ("paper", "spigot") are not categories.
    assert modrinth.projects[0].categories == [PluginCategory.ADMIN, PluginCategory.UTILITY]
    assert hangar.projects[0].categories == [PluginCategory.SOCIAL]


@pytest.mark.parametrize(
    ("icon", "kept"),
    [
        ("https://cdn.modrinth.com/data/x/icon.png", True),
        ("http://cdn.modrinth.com/data/x/icon.png", False),
        ("https://evil.example/icon.png", False),
        ("javascript:alert(1)", False),
        ("", False),
        (None, False),
    ],
)
def test_only_icons_from_the_sources_cdns_are_kept(
    catalog: PluginCatalog, fake: PluginSources, icon: str | None, kept: bool
) -> None:
    fake.documents["/v2/search"]["hits"][0]["icon_url"] = icon

    (modrinth,) = catalog.search("", "26.3", sources=[PluginSource.MODRINTH])

    assert modrinth.projects[0].icon_url == (icon if kept else None)


def test_a_source_down_does_not_hide_the_other(catalog: PluginCatalog, fake: PluginSources) -> None:
    fake.down.add("hangar.papermc.io")
    fake.documents["/v2/search"] = {"unexpected": True}

    modrinth, hangar = catalog.search("x", "26.3", sources=list(PluginSource))

    assert (modrinth.error_code, modrinth.projects) == ("source_invalid", [])
    assert (hangar.error_code, hangar.projects) == ("source_unreachable", [])


# --------------------------------------------------------------------------- merge


def _project(
    source: PluginSource,
    name: str,
    downloads: int = 0,
    *,
    project_id: str | None = None,
    updated: int = 1,
    created: int = 1,
    categories: tuple[PluginCategory, ...] = (),
    icon: str | None = None,
    description: str = "",
) -> CatalogProject:
    return CatalogProject(
        source=source,
        project_id=project_id or f"{source.value}-{name}",
        name=name,
        description=description,
        author=f"{source.value} author",
        downloads=downloads,
        icon_url=icon,
        page_url=f"https://example/{name}",
        updated=datetime(2026, updated, 1, tzinfo=UTC),
        categories=list(categories),
        created=datetime(2026, created, 1, tzinfo=UTC),
    )


M, H = PluginSource.MODRINTH, PluginSource.HANGAR


def _results(modrinth: list[CatalogProject], hangar: list[CatalogProject]) -> list[SourceResult]:
    return [SourceResult(M, modrinth, len(modrinth)), SourceResult(H, hangar, len(hangar))]


@pytest.mark.parametrize(
    ("first", "second"),
    [("LuckPerms", "luckperms"), ("Hide-Seek", "hide seek"), ("Via Version", "ViaVersion")],
)
def test_names_that_match(first: str, second: str) -> None:
    assert merge_key(first) == merge_key(second)


def test_a_plugin_in_both_sources_is_shown_once() -> None:
    entries = merge(
        _results(
            [
                _project(M, "AxPlayerWarps", 25_000, categories=(PluginCategory.ECONOMY,)),
                _project(M, "VeinMiner", 9_000),
            ],
            [
                _project(
                    H,
                    "axplayerwarps",
                    500,
                    categories=(PluginCategory.SOCIAL,),
                    icon="https://hangarcdn.papermc.io/a.webp",
                    description="Warps",
                    updated=6,
                )
            ],
        ),
        PluginSort.DOWNLOADS,
    )

    assert len(entries) == 2
    warps = entries[0]
    assert [project.source for project in warps.projects] == [M, H]  # most downloaded first
    assert warps.main.name == "AxPlayerWarps"
    assert warps.downloads == 25_500
    assert warps.categories == [PluginCategory.SOCIAL, PluginCategory.ECONOMY]
    assert warps.icon_url == "https://hangarcdn.papermc.io/a.webp"  # taken from the other source
    assert warps.description == "Warps"
    assert warps.updated == datetime(2026, 6, 1, tzinfo=UTC)


def test_two_projects_of_one_source_never_merge() -> None:
    entries = merge(
        _results(
            [_project(M, "Warps", project_id="a"), _project(M, "warps", project_id="b")],
            [_project(H, "WARPS")],
        ),
        PluginSort.RELEVANCE,
    )

    assert [[project.project_id for project in entry.projects] for entry in entries] == [
        ["a", "hangar-WARPS"],
        ["b"],
    ]


def test_names_without_letters_never_merge() -> None:
    entries = merge(_results([_project(M, "!!!")], [_project(H, "???")]), PluginSort.RELEVANCE)

    assert len(entries) == 2


def test_relevance_interleaves_the_sources() -> None:
    entries = merge(
        _results(
            [_project(M, "A"), _project(M, "B"), _project(M, "C")],
            [_project(H, "X"), _project(H, "B")],
        ),
        PluginSort.RELEVANCE,
    )

    # Best position in either source, then Modrinth before Hangar on a tie.
    assert [entry.main.name for entry in entries] == ["A", "X", "B", "C"]


@pytest.mark.parametrize(
    ("sort", "expected"),
    [
        (PluginSort.DOWNLOADS, ["Big", "Mid", "Small"]),
        (PluginSort.UPDATED, ["Small", "Big", "Mid"]),
        (PluginSort.NEWEST, ["Mid", "Small", "Big"]),
    ],
)
def test_merged_results_follow_the_chosen_order(sort: PluginSort, expected: list[str]) -> None:
    entries = merge(
        _results(
            [_project(M, "Small", 10, updated=9, created=5), _project(M, "Big", 900, updated=8)],
            [_project(H, "Mid", 100, updated=2, created=7)],
        ),
        sort,
    )

    assert [entry.main.name for entry in entries] == expected


def test_a_source_that_failed_adds_nothing() -> None:
    results = [SourceResult(M, [_project(M, "A")], 1), SourceResult(H, error_code="source_invalid")]

    assert [entry.main.name for entry in merge(results, PluginSort.RELEVANCE)] == ["A"]


# --------------------------------------------------------------------------- versions


def test_modrinth_versions(catalog: PluginCatalog, fake: PluginSources) -> None:
    versions = catalog.versions(PluginSource.MODRINTH, "LuckPrms", "26.3")

    assert [version.version_id for version in versions] == ["v2bbbbbb", "v1aaaaaa"]  # no draft
    beta, release = versions
    assert beta.channel is VersionChannel.BETA
    assert release.channel is VersionChannel.RELEASE
    assert release.file is not None
    assert (release.file.algorithm, release.file.digest) == ("sha512", SHA512)
    assert release.file.size == 1234
    assert [(dep.name, dep.project_id) for dep in release.dependencies] == [("Vault", "VaultApi")]
    params = fake.params("/v2/project/LuckPrms/version")
    assert json.loads(params["game_versions"]) == ["26.3"]
    assert json.loads(params["loaders"]) == ["paper", "spigot", "bukkit"]


def test_hangar_versions(catalog: PluginCatalog, fake: PluginSources) -> None:
    versions = catalog.versions(PluginSource.HANGAR, "PlaceholderAPI", "26.3")

    assert [version.name for version in versions] == ["3.0.0", "2.11.6"]  # no Velocity-only
    external, hosted = versions
    assert external.file is None
    assert external.external_url == "https://github.com/example/releases"
    assert external.channel is VersionChannel.ALPHA
    assert hosted.file is not None
    assert (hosted.file.algorithm, hosted.file.digest) == ("sha256", SHA256)
    assert hosted.external_url is None
    assert [dep.name for dep in hosted.dependencies] == ["Vault"]
    assert fake.params("/api/v1/projects/PlaceholderAPI/versions")["platformVersion"] == "26.3"


def test_an_untrusted_download_url_is_refused(catalog: PluginCatalog, fake: PluginSources) -> None:
    fake.documents["/v2/project/LuckPrms/version"] = [
        _modrinth_version(
            files=[
                {
                    "url": "https://evil.example/LuckPerms.jar",
                    "filename": "LuckPerms.jar",
                    "primary": True,
                    "size": 1,
                    "hashes": {"sha512": SHA512},
                }
            ]
        )
    ]

    with pytest.raises(UnavailableError) as raised:
        catalog.versions(PluginSource.MODRINTH, "LuckPrms", "26.3")

    assert raised.value.code == "source_invalid"


def test_a_version_without_a_usable_digest_cannot_be_installed(
    catalog: PluginCatalog, fake: PluginSources
) -> None:
    broken = _hangar_version()
    broken["downloads"]["PAPER"]["fileInfo"]["sha256Hash"] = "not-a-digest"
    fake.documents["/api/v1/projects/PlaceholderAPI/versions"] = {"result": [broken]}

    (version,) = catalog.versions(PluginSource.HANGAR, "PlaceholderAPI", "26.3")

    assert version.file is None


@pytest.mark.parametrize("project_id", ["Unknown", "../etc", "a" * 65])
def test_unknown_or_invalid_projects(catalog: PluginCatalog, project_id: str) -> None:
    with pytest.raises(NotFoundError) as raised:
        catalog.versions(PluginSource.MODRINTH, project_id, "26.3")

    assert raised.value.code == "plugin_project_not_found"


# --------------------------------------------------------------------------- API


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def paper(client: TestClient, setup: Setup, fake: PluginSources, tmp_path: Path) -> str:
    server_id: str = _server(client, "paper")["id"]
    app: Any = client.app
    http = build_http_client(transport=httpx2.MockTransport(fake))
    app.state.remote = RemoteJson(http, JsonCache(tmp_path / "plugin-cache"))
    return f"/api/v1/servers/{server_id}/plugins/catalog"


def test_api_search(client: TestClient, paper: str, fake: PluginSources) -> None:
    fake.down.add("api.modrinth.com")

    body = client.get(paper, params={"query": "placeholder"}).json()

    assert (body["minecraft_version"], body["offset"], body["page_size"]) == ("26.3", 0, 20)
    by_source = {item["source"]: item for item in body["sources"]}
    assert by_source["modrinth"]["error_code"] == "source_unreachable"
    assert body["items"][0]["name"] == "PlaceholderAPI"
    assert body["items"][0]["projects"][0]["source"] == "hangar"


def test_api_search_with_a_category_and_an_order(
    client: TestClient, paper: str, fake: PluginSources
) -> None:
    body = client.get(paper, params={"category": "optimization", "sort": "newest"}).json()

    assert (body["category"], body["sort"]) == ("optimization", "newest")
    by_source = {item["source"]: item for item in body["sources"]}
    assert by_source["hangar"]["skipped"] is True  # Hangar has no such category
    assert body["items"][0]["categories"] == ["admin", "utility"]
    assert fake.params("/v2/search")["index"] == "newest"


def test_api_search_default_order(client: TestClient, paper: str) -> None:
    assert client.get(paper).json()["sort"] == "downloads"
    assert client.get(paper, params={"query": "perms"}).json()["sort"] == "relevance"


@pytest.mark.parametrize("params", [{"category": "weapons"}, {"sort": "random"}])
def test_api_search_rejects_unknown_filters(
    client: TestClient, paper: str, params: dict[str, str]
) -> None:
    response = client.get(paper, params=params)

    assert response.status_code == 422


def test_api_search_one_source(client: TestClient, paper: str, fake: PluginSources) -> None:
    body = client.get(paper, params={"source": "hangar"}).json()

    assert [item["source"] for item in body["sources"]] == ["hangar"]
    assert all(url.host == "hangar.papermc.io" for url in fake.requests)


def test_api_versions(client: TestClient, paper: str) -> None:
    response = client.get(f"{paper}/hangar/PlaceholderAPI/versions")

    assert response.status_code == 200
    body = response.json()
    assert body["minecraft_version"] == "26.3"
    assert body["items"][0]["file"] is None
    assert body["items"][1]["file"]["algorithm"] == "sha256"
    assert "url" not in body["items"][1]["file"]  # MineControl downloads it, not the browser


def test_api_versions_errors(client: TestClient, paper: str) -> None:
    missing = client.get(f"{paper}/modrinth/Unknown/versions")
    bad_source = client.get(f"{paper}/curseforge/x/versions")

    assert (missing.status_code, _code(missing)) == (404, "plugin_project_not_found")
    assert bad_source.status_code == 422


def test_api_vanilla_has_no_catalogue(client: TestClient, setup: Setup) -> None:
    vanilla: str = _server(client, "vanilla")["id"]

    response = client.get(f"/api/v1/servers/{vanilla}/plugins/catalog")

    assert (response.status_code, _code(response)) == (422, "plugins_not_supported")
