import json
from pathlib import Path

from minecontrol.openapi import main


def test_export_writes_schema_without_creating_data(
    tmp_path: Path, isolated_environment: Path
) -> None:
    output = tmp_path / "out" / "openapi.json"

    main([str(output)])

    schema = json.loads(output.read_text(encoding="utf-8"))
    assert "/api/v1/health" in schema["paths"]
    assert "/api/v1/system" in schema["paths"]
    assert "ErrorResponse" in schema["components"]["schemas"]
    assert not isolated_environment.exists()
