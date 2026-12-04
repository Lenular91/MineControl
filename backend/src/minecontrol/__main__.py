"""Command-line entry point: ``python -m minecontrol`` (or ``minecontrol``).

The server always binds to 127.0.0.1 with a single worker:
- the administration API must never be reachable from the network (MVP rule);
- running Minecraft processes are tracked in memory, so a second worker
  would not see them.
"""

import argparse
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import uvicorn
from pydantic import ValidationError

from minecontrol.core.config import Settings

HOST = "127.0.0.1"
APP_FACTORY = "minecontrol.main:create_app"
PACKAGE_DIR = Path(__file__).resolve().parent


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid port: {value!r}") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"port must be between 1 and 65535, got {port}")
    return port


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="minecontrol",
        description="Start the MineControl backend on http://127.0.0.1.",
    )
    parser.add_argument(
        "--port",
        type=_port,
        default=None,
        help="HTTP port (default: MINECONTROL_PORT, otherwise 8000)",
    )
    parser.add_argument(
        "--reload", action="store_true", help="development only: restart on source changes"
    )
    return parser.parse_args(argv)


def uvicorn_options(args: argparse.Namespace, settings: Settings) -> dict[str, Any]:
    options: dict[str, Any] = {
        "app": APP_FACTORY,
        "factory": True,
        "host": HOST,
        "port": args.port if args.port is not None else settings.port,
        "workers": 1,
        "reload": args.reload,
    }
    if args.reload:
        options["reload_dirs"] = [str(PACKAGE_DIR)]
    return options


def _env_name(location: tuple[int | str, ...]) -> str:
    return "_".join(str(part) for part in location).upper()


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        settings = Settings()
    except ValidationError as exc:
        details = "\n".join(
            f"  - MINECONTROL_{_env_name(error['loc'])}: {error['msg']}" for error in exc.errors()
        )
        raise SystemExit(f"Invalid MineControl configuration:\n{details}") from None
    options = uvicorn_options(args, settings)
    # uvicorn builds the app itself through the factory (in a subprocess with
    # --reload): the environment is how the effective port reaches Settings,
    # which needs it for the Origin allowlist.
    os.environ["MINECONTROL_PORT"] = str(options["port"])
    uvicorn.run(**options)


if __name__ == "__main__":
    main()
