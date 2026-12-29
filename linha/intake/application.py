"""Use case: decide whether an order may enter the line."""

from typing import Any, Protocol

from linha.intake.domain import Violation, find_inconsistencies, find_placeholders


class UnreadableOrderError(Exception):
    """The order could not be read, so its content cannot be judged."""


class OrderReader(Protocol):
    def read(self) -> Any: ...


class StructureChecker(Protocol):
    def check(self, order: Any) -> list[Violation]: ...


def validate_order(reader: OrderReader, checker: StructureChecker) -> list[Violation]:
    """Return every violation found. An empty list means the order is accepted."""
    order = reader.read()
    placeholders = list(find_placeholders(order))
    unfilled = {violation.path for violation in placeholders}
    # An unfilled field also breaks the schema; one message per field is enough.
    structural = [v for v in checker.check(order) if v.path not in unfilled]

    violations = placeholders + structural
    if not violations:
        violations = list(find_inconsistencies(order))
    return sorted(violations)
