from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from minecontrol.services.adoptium import AdoptiumCatalog
from minecontrol.services.java_runtimes import RuntimeStore
from minecontrol.services.java_selection import (
    KNOWN_LTS,
    JavaSelector,
    recommended_major,
    required_major,
)
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from support.java import install_fake_runtime

LTS = (8, 11, 17, 21, 25)


@pytest.mark.parametrize(
    ("required", "recommended"),
    [(8, 8), (6, 8), (16, 17), (17, 17), (21, 21), (22, 25), (25, 25), (26, None)],
)
def test_recommended_major(required: int, recommended: int | None) -> None:
    assert recommended_major(required, LTS) == recommended


def test_required_major() -> None:
    assert required_major(8) == 8
    assert required_major(8, 6) == 8  # Paper 1.7.10 accepts Java 6
    assert required_major(21, 25) == 25
    assert required_major(21, None) == 21


def _selector(tmp_path: Path, *, online: bool = True) -> JavaSelector:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if not online:
            raise httpx2.ConnectError("offline", request=request)
        return httpx2.Response(
            200, json={"available_lts_releases": [8, 11, 17, 21, 25], "most_recent_lts": 25}
        )

    remote = RemoteJson(
        build_http_client(transport=httpx2.MockTransport(handler)), JsonCache(tmp_path / "cache")
    )
    return JavaSelector(
        RuntimeStore(tmp_path / "runtimes"), AdoptiumCatalog(remote, "x64", "windows")
    )


def test_choose_without_runtimes(tmp_path: Path) -> None:
    choice = _selector(tmp_path).choose(16)

    assert (choice.required, choice.recommended, choice.runtime) == (16, 17, None)


def test_choose_the_newest_matching_runtime(tmp_path: Path) -> None:
    runtimes = tmp_path / "runtimes"
    install_fake_runtime(runtimes, "temurin-old-21", 21, "2026-01-01T00:00:00+00:00")
    install_fake_runtime(runtimes, "temurin-new-21", 21, "2026-12-01T00:00:00+00:00")
    install_fake_runtime(runtimes, "temurin-25", 25)

    choice = _selector(tmp_path).choose(21)

    assert choice.runtime is not None
    assert choice.runtime.id == "temurin-new-21"
    assert choice.runtime.installed_at == datetime(2026, 12, 1, tzinfo=UTC)


def test_a_newer_runtime_is_not_used_for_an_older_requirement(tmp_path: Path) -> None:
    install_fake_runtime(tmp_path / "runtimes", "temurin-25", 25)

    assert _selector(tmp_path).choose(8).runtime is None


def test_offline_falls_back_to_known_lts(tmp_path: Path) -> None:
    selector = _selector(tmp_path, online=False)

    assert selector.lts_releases() == KNOWN_LTS
    assert selector.choose(16).recommended == 17
