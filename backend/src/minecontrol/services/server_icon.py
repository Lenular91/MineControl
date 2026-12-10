"""The server's icon (ADR 0040): ``server-icon.png``, 64 x 64, in its folder.

Minecraft shows it in the multiplayer list. Every image received is decoded
and encoded again here: only a plain PNG of the right size ever reaches the
server's folder, without the sender's metadata.
"""

import io
import logging
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import RuleViolationError

logger = logging.getLogger(__name__)

ICON_NAME = "server-icon.png"
ICON_SIZE = 64
MAX_ICON_BYTES = 5 * 1024 * 1024
MAX_ICON_PIXELS = 40_000_000  # well above a photo, far below a decompression bomb
PARTIAL = ".server-icon.png.partial"  # backups skip ".partial" files


def _invalid() -> RuleViolationError:
    return RuleViolationError("invalid_icon", "This file is not an image MineControl can read.")


def icon_too_large() -> RuleViolationError:
    return RuleViolationError(
        "icon_too_large", f"An icon has at most {MAX_ICON_BYTES // 1024 // 1024} MB."
    )


def make_icon(data: bytes) -> bytes:
    """A 64 x 64 RGBA PNG from any image Pillow reads (first frame of an
    animation); not square: its centre. Small pixel art stays sharp."""
    if len(data) > MAX_ICON_BYTES:
        raise icon_too_large()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                if source.width * source.height > MAX_ICON_PIXELS:
                    raise _invalid()
                source.seek(0)
                image = source.convert("RGBA")
    except RuleViolationError:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        logger.info("Icon refused: %s", exc)
        raise _invalid() from exc
    side = min(image.size)
    resample = Image.Resampling.NEAREST if side <= ICON_SIZE else Image.Resampling.LANCZOS
    icon = ImageOps.fit(image, (ICON_SIZE, ICON_SIZE), method=resample)
    output = io.BytesIO()
    icon.save(output, format="PNG", optimize=True)
    return output.getvalue()


def icon_path(server_dir: Path) -> Path:
    return server_dir / ICON_NAME


def icon_version(server_dir: Path) -> int | None:
    """When the icon last changed (ns), to reload it; None without one."""
    try:
        return icon_path(server_dir).stat().st_mtime_ns
    except FileNotFoundError:
        return None


def save_icon(server_dir: Path, data: bytes) -> None:
    """Write the icon made from ``data``, all at once."""
    icon = make_icon(data)
    # Right after the creation, the install job may not have made it yet.
    server_dir.mkdir(parents=True, exist_ok=True)
    partial = server_dir / PARTIAL
    partial.write_bytes(icon)
    try:
        rename_with_retry(partial, icon_path(server_dir), replace=True)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def delete_icon(server_dir: Path) -> None:
    icon_path(server_dir).unlink(missing_ok=True)
