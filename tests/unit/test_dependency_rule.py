"""Checks the dependency rule of Clean Architecture: source code dependencies point inward only."""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "saunavuoro"

FRAMEWORKS = ("fastapi", "starlette", "pydantic", "sqlalchemy", "alembic", "psycopg", "uvicorn")

FORBIDDEN = {
    "domain": (
        "saunavuoro.application",
        "saunavuoro.api",
        "saunavuoro.infrastructure",
        *FRAMEWORKS,
    ),
    "application": ("saunavuoro.api", "saunavuoro.infrastructure", *FRAMEWORKS),
    "infrastructure": ("saunavuoro.api",),
    "api": ("saunavuoro.infrastructure",),
}


def imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


@pytest.mark.parametrize("layer", FORBIDDEN)
def test_layer_does_not_import_outer_layers(layer: str) -> None:
    violations = [
        f"{path.relative_to(SRC)} imports {module}"
        for path in sorted((SRC / layer).rglob("*.py"))
        for module in sorted(imported_modules(path))
        if module.startswith(FORBIDDEN[layer])
    ]

    assert violations == []
