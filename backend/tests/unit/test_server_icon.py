import io
import struct
import zlib
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from test_server_create_api import Setup, _create, _wait
from test_server_create_api import setup as setup  # fixtures

from minecontrol.services.backup_archive import source_files
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.server_icon import (
    ICON_NAME,
    MAX_ICON_BYTES,
    icon_version,
    make_icon,
    save_icon,
)
from minecontrol.services.servers import ServerService


def _image(size: tuple[int, int], fmt: str = "PNG", **save: Any) -> bytes:
    image = Image.new("RGB", size, (200, 30, 30))
    for x in range(size[0] // 2):  # left half blue: the crop is visible
        for y in range(size[1]):
            image.putpixel((x, y), (30, 30, 200))
    buffer = io.BytesIO()
    image.save(buffer, format=fmt, **save)
    return buffer.getvalue()


def _open(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def _rgb(icon: Image.Image, x: int, y: int) -> tuple[int, int, int]:
    pixel = icon.getpixel((x, y))
    assert isinstance(pixel, tuple)
    return (pixel[0], pixel[1], pixel[2])


def _url(server_id: str) -> str:
    return f"/api/v1/servers/{server_id}/icon"


def _server(client: TestClient) -> str:
    server_id: str = _create(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    return server_id


# --------------------------------------------------------------------------- make_icon


def test_png_resized_to_64() -> None:
    icon = _open(make_icon(_image((300, 200))))

    assert (icon.format, icon.size, icon.mode) == ("PNG", (64, 64), "RGBA")
    # Centre crop of 200 x 200: 50 blue columns of 200 → about a quarter blue.
    assert _rgb(icon, 4, 32) == (30, 30, 200)
    assert _rgb(icon, 60, 32) == (200, 30, 30)


def test_small_pixel_art_nearest() -> None:
    icon = _open(make_icon(_image((16, 16))))

    colours = {colour[:3] for _count, colour in icon.getcolors() or []}  # type: ignore[index]
    assert colours == {(30, 30, 200), (200, 30, 30)}  # nothing in between


def test_metadata_dropped() -> None:
    exif = Image.Exif()
    exif[0x010F] = "Camera"  # Make
    icon = _open(make_icon(_image((100, 100), "JPEG", exif=exif.tobytes())))

    assert "exif" not in icon.info
    assert not icon.getexif()


def test_gif_first_frame() -> None:
    frames = [Image.new("RGB", (64, 64), colour) for colour in ((0, 255, 0), (255, 0, 0))]
    buffer = io.BytesIO()
    frames[0].save(buffer, format="GIF", save_all=True, append_images=frames[1:])

    icon = _open(make_icon(buffer.getvalue()))

    assert _rgb(icon, 10, 10) == (0, 255, 0)


def test_rejects_not_an_image() -> None:
    with pytest.raises(RuleViolationError) as caught:
        make_icon(b"not an image at all")

    assert caught.value.code == "invalid_icon"


def test_decompression_bomb() -> None:
    # A PNG header announcing 20 000 x 20 000 pixels, without the pixels.
    header = struct.pack(">IIBBBBB", 20_000, 20_000, 8, 2, 0, 0, 0)
    chunk = b"IHDR" + header
    png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + chunk
    png += struct.pack(">I", zlib.crc32(chunk))

    with pytest.raises(RuleViolationError) as caught:
        make_icon(png)

    assert caught.value.code == "invalid_icon"


# --------------------------------------------------------------------------- API


def test_put_get_delete(client: TestClient, setup: Setup) -> None:
    server_id = _server(client)
    assert client.get(f"/api/v1/servers/{server_id}").json()["icon_version"] is None

    response = client.put(_url(server_id), content=_image((128, 128)))

    assert response.status_code == 200
    assert response.json()["icon_version"] is not None
    icon = client.get(_url(server_id))
    assert icon.headers["content-type"] == "image/png"
    assert _open(icon.content).size == (64, 64)
    assert (setup.servers_dir / server_id / ICON_NAME).is_file()

    assert client.delete(_url(server_id)).status_code == 204
    missing = client.get(_url(server_id))
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "icon_not_found")
    assert client.get(f"/api/v1/servers/{server_id}").json()["icon_version"] is None


def test_put_invalid(client: TestClient, setup: Setup) -> None:
    server_id = _server(client)

    response = client.put(_url(server_id), content=b"nope")

    assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid_icon")
    assert not (setup.servers_dir / server_id / ICON_NAME).exists()


def test_too_large(client: TestClient, setup: Setup) -> None:
    server_id = _server(client)

    response = client.put(_url(server_id), content=b"x" * (MAX_ICON_BYTES + 1))

    assert (response.status_code, response.json()["error"]["code"]) == (422, "icon_too_large")


def test_manual_icon_recognized(client: TestClient, setup: Setup) -> None:
    server_id = _server(client)
    (setup.servers_dir / server_id / ICON_NAME).write_bytes(make_icon(_image((64, 64))))

    assert client.get(f"/api/v1/servers/{server_id}").json()["icon_version"] is not None
    assert icon_version(setup.servers_dir / server_id) is not None


def test_running_server_accepts_icon(
    client: TestClient, setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = _server(client)
    monkeypatch.setattr(ServerService, "open_run", lambda _self, _id: object())

    response = client.put(_url(server_id), content=_image((64, 64)))

    assert response.status_code == 200


def test_unknown_server(client: TestClient, setup: Setup) -> None:
    response = client.put(_url("0" * 32), content=_image((64, 64)))

    assert response.status_code == 404


def test_icon_in_export(client: TestClient, setup: Setup) -> None:
    server_id = _server(client)
    client.put(_url(server_id), content=_image((64, 64)))

    names = [file.name for file in source_files(setup.servers_dir / server_id)]

    assert ICON_NAME in names


def test_icon_before_install_made_the_folder(tmp_path: Path) -> None:
    """The wizard sends the icon right after the creation: the install job may
    not have made the server's folder yet."""
    folder = tmp_path / "server"

    save_icon(folder, _image((128, 128)))

    assert _open((folder / ICON_NAME).read_bytes()).size == (64, 64)
