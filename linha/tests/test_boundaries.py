"""The architecture is enforced here, so that nobody has to remember it."""

import ast
import unittest
from collections.abc import Iterator, Sequence
from pathlib import Path

LINE = Path(__file__).resolve().parents[1]
# Nothing here reads a file, opens a connection or starts a program.
PURE = {
    "collections", "dataclasses", "datetime", "decimal", "enum", "fnmatch", "functools",
    "itertools", "math", "re", "string", "typing", "uuid",
}  # fmt: skip


def imports(source: str) -> Iterator[str]:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield "." * node.level + (node.module or "")


def layer_of(parts: Sequence[str]) -> str | None:
    """Also finds domain/rules.py, when a layer becomes a folder."""
    return next((part for part in parts if part in ("domain", "application")), None)


def forbidden(source: str, layer: str) -> list[str]:
    inner = {"domain": {"domain"}, "application": {"domain", "application"}}[layer]
    return [
        name
        for name in imports(source)
        if name.split(".")[0] not in PURE
        and not (name.startswith("linha.") and layer_of(name.split(".")) in inner)
    ]


class BoundariesTest(unittest.TestCase):
    def test_inner_layers_do_not_know_the_outer_ones(self) -> None:
        layers = {
            path: layer_of(path.relative_to(LINE).with_suffix("").parts)
            for path in LINE.rglob("*.py")
        }
        files = {path: layer for path, layer in layers.items() if layer}
        self.assertGreaterEqual(len(files), 4)
        for path, layer in files.items():
            with self.subTest(path=path.relative_to(LINE)):
                self.assertEqual(forbidden(path.read_text(encoding="utf-8"), layer), [])

    def test_the_check_itself_catches_violations(self) -> None:
        for source in ("import os", "from pathlib import Path", "import yaml", "from . import x",
                       "from linha.assembly.adapters import files",
                       "def f():\n    import subprocess"):  # fmt: skip
            with self.subTest(source=source):
                self.assertTrue(forbidden(source, "application"))
        self.assertTrue(forbidden("from linha.assembly.application import Task", "domain"))
        self.assertEqual(layer_of(("assembly", "domain", "rules")), "domain")


if __name__ == "__main__":
    unittest.main()
