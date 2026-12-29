"""The architecture is enforced here, so that nobody has to remember it."""

import ast
import unittest
from collections.abc import Iterator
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


def forbidden(source: str, layer: str) -> list[str]:
    inner = {"domain": ("domain",), "application": ("domain", "application")}[layer]
    return [
        name
        for name in imports(source)
        if name.split(".")[0] not in PURE
        and not (name.startswith("linha.") and name.split(".")[-1] in inner)
    ]


class BoundariesTest(unittest.TestCase):
    def test_inner_layers_do_not_know_the_outer_ones(self) -> None:
        files = [path for path in LINE.glob("*/*.py") if path.stem in ("domain", "application")]
        self.assertGreaterEqual(len(files), 4)
        for path in files:
            with self.subTest(path=path.relative_to(LINE)):
                self.assertEqual(forbidden(path.read_text(encoding="utf-8"), path.stem), [])

    def test_the_check_itself_catches_violations(self) -> None:
        for source in ("import os", "from pathlib import Path", "import yaml", "from . import x",
                       "from linha.assembly.adapters import files",
                       "def f():\n    import subprocess"):  # fmt: skip
            with self.subTest(source=source):
                self.assertTrue(forbidden(source, "application"))
        self.assertTrue(forbidden("from linha.assembly.application import Task", "domain"))


if __name__ == "__main__":
    unittest.main()
