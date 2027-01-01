"""The shape of the code: size of each part, longest files and functions, imports in circles.

    python tools/dev/shape.py
"""

import ast
import collections
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTS = {
    "backend": ("backend/src/", (".py",)),
    "frontend": ("frontend/src/", (".ts", ".tsx", ".css")),
    "generator": ("tools/minigames/", (".py",)),
    "robots": ("tools/robots/", (".py",)),
    "backend tests": ("backend/tests/", (".py",)),
    "page tests": ("frontend/e2e/", (".ts",)),
}


def circles(graph: dict[str, set[str]]) -> list[list[str]]:
    """Modules that import each other, directly or not."""
    reach = {}
    for start in graph:
        seen, todo = set(), [start]
        while todo:
            for other in graph[todo.pop()] - seen:
                seen.add(other)
                todo.append(other)
        reach[start] = seen
    found = {frozenset(b for b in reach[a] if a in reach[b]) for a in graph if a in reach[a]}
    return sorted(sorted(one) for one in found)


def imports(files: dict[str, ast.Module], root: str) -> dict[str, set[str]]:
    """What each module imports when it loads: imports written inside a function do not count."""
    named = {n.removeprefix(root).removesuffix(".py").removesuffix("/__init__").replace("/", "."): t for n, t in files.items()}
    graph = {}
    for module, tree in named.items():
        used = set()
        for one in tree.body:
            if isinstance(one, ast.Import):
                used |= {alias.name for alias in one.names}
            elif isinstance(one, ast.ImportFrom) and one.module and not one.level:
                used |= {one.module} | {f"{one.module}.{alias.name}" for alias in one.names}
        graph[module] = {name for name in used if name in named and name != module}
    return graph


def main() -> None:
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True).stdout.decode("utf-8").split("\0")
    for part, (folder, ends) in PARTS.items():
        files = {n: (ROOT / n).read_text("utf-8") for n in listed if n.startswith(folder) and n.endswith(ends) and (ROOT / n).is_file()}
        sizes = collections.Counter({n: t.count("\n") for n, t in files.items()})
        print(f"== {part}: {len(files)} files, {sizes.total()} lines")
        print("  files: " + ", ".join(f"{n.rsplit('/', 1)[-1]} {k}" for n, k in sizes.most_common(6)))
        if ends != (".py",):
            continue
        trees = {n: ast.parse(t) for n, t in files.items()}
        functions = collections.Counter(
            {
                f"{n.rsplit('/', 1)[-1]}:{one.name}": one.end_lineno - one.lineno + 1
                for n, tree in trees.items()
                for one in ast.walk(tree)
                if isinstance(one, ast.FunctionDef | ast.AsyncFunctionDef)
            }
        )
        print("  functions: " + ", ".join(f"{n} {k}" for n, k in functions.most_common(6)))
        if part in ("backend", "generator"):
            graph = imports(trees, folder)
            used = collections.Counter(name for names in graph.values() for name in names)
            print("  most imported: " + ", ".join(f"{n} {k}" for n, k in used.most_common(6)))
            print("  circles: " + (", ".join("+".join(one[:8]) for one in circles(graph)) or "none"))


if __name__ == "__main__":
    main()
