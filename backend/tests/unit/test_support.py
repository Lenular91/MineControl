"""What tests share lives in tests/support: a test file can then change or go alone."""

import ast
from pathlib import Path


def test_no_test_file_imports_from_another_one() -> None:
    wrong = []
    for path in Path(__file__).parents[1].rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            wrong += [(path.name, name) for name in names if name.startswith("test_")]
    assert not wrong
