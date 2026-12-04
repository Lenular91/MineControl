from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from minecontrol.core.config import Settings
from minecontrol.main import create_app

BASE_URL = "http://127.0.0.1:8000"
INDEX = "<!doctype html><title>MineControl</title>"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX, encoding="utf-8")
    (dist / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    return dist


@pytest.fixture
def app_client(tmp_path: Path, dist: Path) -> TestClient:
    settings = Settings(data_dir=tmp_path / "Data", frontend_dir=dist)
    return TestClient(create_app(settings), base_url=BASE_URL)


@pytest.mark.parametrize("path", ["/", "/servers", "/servers/42/console"])
def test_application_routes_serve_index(app_client: TestClient, path: str) -> None:
    with app_client:
        response = app_client.get(path)

    assert response.status_code == 200
    assert response.text == INDEX
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"


def test_hashed_assets_are_served_with_long_cache(app_client: TestClient) -> None:
    with app_client:
        response = app_client.get("/assets/index-abc123.js")

    assert response.status_code == 200
    assert response.text == "console.log(1)"
    assert "immutable" in response.headers["cache-control"]


def test_public_files_are_served(app_client: TestClient) -> None:
    with app_client:
        assert app_client.get("/favicon.svg").text == "<svg/>"


@pytest.mark.parametrize("path", ["/assets/missing.js", "/missing.png"])
def test_missing_files_are_404_not_index(app_client: TestClient, path: str) -> None:
    with app_client:
        response = app_client.get(path)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    "path", ["/..%2Fsecret.txt", "/%2e%2e/secret.txt", "/assets/..%5C..%5Csecret.txt", "/CON"]
)
def test_files_outside_dist_are_never_served(app_client: TestClient, path: str) -> None:
    with app_client:
        response = app_client.get(path)

    assert "secret" not in response.text


def test_api_and_docs_keep_priority(app_client: TestClient) -> None:
    with app_client:
        assert app_client.get("/api/v1/health").json()["status"] == "ok"
        unknown_api = app_client.get("/api/v1/does-not-exist")
        assert unknown_api.status_code == 404
        assert unknown_api.json()["error"]["code"] == "not_found"
        assert app_client.get("/ws/unknown").status_code == 404
        assert app_client.get("/docs").status_code == 200
        assert app_client.get("/openapi.json").status_code == 200


def test_frontend_is_still_protected_by_host_check(app_client: TestClient) -> None:
    with app_client:
        assert app_client.get("/", headers={"Host": "evil.example"}).status_code == 400


def test_without_build_only_the_api_is_served(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "Data", frontend_dir=tmp_path / "no-build")
    with TestClient(create_app(settings), base_url=BASE_URL) as client:
        assert client.get("/").status_code == 404
        assert client.get("/api/v1/health").status_code == 200


def test_default_frontend_dir_is_the_repository_build(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MINECONTROL_FRONTEND_DIR")
    expected = Path(__file__).resolve().parents[3] / "frontend" / "dist"

    assert Settings().frontend_dir == expected
