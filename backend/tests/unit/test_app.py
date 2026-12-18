from importlib.metadata import version

from fastapi import FastAPI
from fastapi.testclient import TestClient

from minecontrol import __version__
from minecontrol.main import create_app


def test_create_app_returns_configured_fastapi_instance() -> None:
    app = create_app()

    assert isinstance(app, FastAPI)
    assert app.title == "MineControl"
    assert app.version == __version__


def test_create_app_returns_a_new_instance_each_call() -> None:
    assert create_app() is not create_app()


def test_openapi_schema_and_docs_are_served(client: TestClient) -> None:
    schema = client.get("/openapi.json")
    docs = client.get("/docs")

    assert schema.status_code == 200
    assert schema.json()["info"]["title"] == "MineControl"
    assert docs.status_code == 200


def test_version_matches_package_metadata() -> None:
    assert __version__ == version("minecontrol")
