"""Export the OpenAPI schema without starting the server.

    python -m minecontrol.openapi path/to/openapi.json

Used by the frontend (``npm run api:types``) to generate its TypeScript types.
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from minecontrol.main import create_app


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m minecontrol.openapi")
    parser.add_argument("output", type=Path, help="JSON file to write")
    args = parser.parse_args(argv)

    schema = create_app().openapi()  # builds the app only: no data directory, no database
    output: Path = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(schema, file, indent=2, ensure_ascii=False)
        file.write("\n")


if __name__ == "__main__":
    main()
