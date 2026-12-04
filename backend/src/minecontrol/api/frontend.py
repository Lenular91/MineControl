"""Serve the built React application (``frontend/dist``) from the backend.

Production uses a single origin: the page and the API come from
http://127.0.0.1:<port>. Rules:

- ``/api/*``, ``/ws/*``, ``/docs``, ``/openapi.json`` keep priority (registered
  before this catch-all; unknown API paths stay JSON 404s);
- an existing file of the build is served; hashed ``/assets/*`` are cached
  for a year, everything else is revalidated;
- a missing path *with* a file extension is a 404 (never HTML posing as JS);
- any other path is a client-side route: ``index.html``;
- paths are resolved with ``resolve_within``: nothing outside the build.
"""

import logging
from pathlib import Path, PurePosixPath

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from minecontrol.core.paths import UnsafePathError, resolve_within

logger = logging.getLogger(__name__)

_RESERVED_PREFIXES = ("api", "ws")
_IMMUTABLE = "public, max-age=31536000, immutable"
_REVALIDATE = "no-cache"


def install_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"
    if not index.is_file():
        logger.info("No frontend build in %s: serving the API only", dist)
        return

    @app.get("/{path:path}", include_in_schema=False)
    def serve_frontend(path: str) -> FileResponse:
        first_segment = path.split("/", 1)[0]
        if first_segment in _RESERVED_PREFIXES:
            raise HTTPException(status_code=404)

        if path:
            try:
                candidate = resolve_within(dist, path)
            except UnsafePathError:
                raise HTTPException(status_code=404) from None
            if candidate.is_file():
                cache = _IMMUTABLE if first_segment == "assets" else _REVALIDATE
                return FileResponse(candidate, headers={"Cache-Control": cache})
            if PurePosixPath(path).suffix:
                raise HTTPException(status_code=404)

        return FileResponse(index, headers={"Cache-Control": _REVALIDATE})
