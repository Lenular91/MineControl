"""Command-line entry point: ``python -m minecontrol`` (or ``minecontrol``).

The server always binds to 127.0.0.1 with a single worker:
- the administration API must never be reachable from the network (MVP rule);
- running Minecraft processes are tracked in memory, so a second worker
  would not see them.
"""

import argparse
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import uvicorn

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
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
        "--port", type=_port, default=DEFAULT_PORT, help=f"HTTP port (default: {DEFAULT_PORT})"
    )
    parser.add_argument(
        "--reload", action="store_true", help="development only: restart on source changes"
    )
    return parser.parse_args(argv)


def uvicorn_options(args: argparse.Namespace) -> dict[str, Any]:
    options: dict[str, Any] = {
        "app": APP_FACTORY,
        "factory": True,
        "host": HOST,
        "port": args.port,
        "workers": 1,
        "reload": args.reload,
    }
    if args.reload:
        options["reload_dirs"] = [str(PACKAGE_DIR)]
    return options


def main(argv: Sequence[str] | None = None) -> None:
    uvicorn.run(**uvicorn_options(parse_args(argv)))


if __name__ == "__main__":
    main()
