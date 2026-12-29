"""Gate: the architecture is enforced for every application, including the ones still to come."""

import ast
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "src"
# Nothing here reads a file, opens a connection or starts a program.
PURE = {
    "collections", "dataclasses", "datetime", "decimal", "enum", "functools", "itertools",
    "math", "re", "string", "typing", "uuid",
}  # fmt: skip
INNER = {"domain": {"domain"}, "application": {"domain", "application"}}
# What an application offers to the others. Everything else in it is private.
OFFERED = {
    "accounts.models",
    "audit.log",
    "organizations.adapters.authentication",
    "organizations.domain",
}


def imports(source: str) -> Iterator[str]:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield "." * node.level + (node.module or "")


def layer_of(parts: Sequence[str]) -> str | None:
    """Also finds domain/rules.py, when a layer becomes a folder."""
    return next((part for part in parts[1:] if part in INNER), None)


def violations(source: str, path: Path, applications: set[str]) -> list[str]:
    owner, layer = path.parts[0], layer_of(path.with_suffix("").parts)
    found = []
    for name in imports(source):
        root = name.split(".")[0]
        if layer:
            inside = root in applications and layer_of(name.split(".")) in INNER[layer]
            if root not in PURE and name != "shared.errors" and not inside:
                found.append(name)
        foreign = root in applications and root not in (owner, "shared") and owner != "config"
        if foreign and (owner == "shared" or name not in OFFERED):
            found.append(name)
    return found


def test_layers_and_applications_respect_their_limits() -> None:
    applications = {path.parent.name for path in SOURCE.glob("*/__init__.py")}
    assert {"organizations", "shared", "config"} <= applications
    for file in SOURCE.rglob("*.py"):
        path = file.relative_to(SOURCE)
        assert violations(file.read_text(encoding="utf-8"), path, applications) == [], path


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("tasks/domain.py", "from django.db import models"),
        ("tasks/domain.py", "from tasks.application import TaskService"),
        ("tasks/domain.py", "import os"),
        ("tasks/domain/rules/dates.py", "from django.db import models"),
        ("tasks/application.py", "from tasks.models import Task"),
        ("tasks/application.py", "def f():\n    from tasks.adapters import api"),
        ("tasks/adapters/api.py", "from organizations.models import Membership"),
        ("shared/database.py", "from organizations.domain import Role"),
    ],
)
def test_the_check_itself_catches_violations(path: str, source: str) -> None:
    assert violations(source, Path(path), {"tasks", "organizations", "shared", "config"})
