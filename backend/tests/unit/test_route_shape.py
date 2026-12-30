"""Routes only translate HTTP: short functions with no SQL and no transaction of their own (P2-15)."""

import ast
from pathlib import Path

import pytest

ROUTERS = Path(__file__).resolve().parents[2] / "app" / "api" / "v1"
MAX_LINES = 15
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
SESSION_CALLS = {"add", "commit", "delete", "execute", "flush", "rollback", "scalar", "scalars"}


def _trees():
    return {path.name: ast.parse(path.read_text(encoding="utf-8")) for path in sorted(ROUTERS.glob("*.py"))}


def _routes(tree):
    """The functions decorated with `@router.<method>(...)`, whatever the router is called."""
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and any(
            isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr in HTTP_METHODS
            for decorator in node.decorator_list
        ):
            yield node


@pytest.mark.tc("LINT-PY-004")
def test_every_route_function_is_at_most_15_lines():
    routes = [(name, route) for name, tree in _trees().items() for route in _routes(tree)]
    lengths = {f"{name}:{route.name}": route.end_lineno - route.lineno + 1 for name, route in routes}

    assert len(lengths) >= 70  # the search still finds the routes
    assert {route: lines for route, lines in lengths.items() if lines > MAX_LINES} == {}


@pytest.mark.tc("LINT-PY-004")
def test_the_api_layer_holds_no_sql_and_no_transaction():
    found = []
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "sqlalchemy":
                found.append(f"{name}:{node.lineno} imports {', '.join(alias.name for alias in node.names)}")
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in SESSION_CALLS
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in {"db", "session"}
            ):
                found.append(f"{name}:{node.lineno} calls {node.func.value.id}.{node.func.attr}")

    assert found == []
