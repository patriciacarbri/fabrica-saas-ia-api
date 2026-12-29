"""Order rules that a schema cannot express. No I/O and no third-party imports."""

import math
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

PLACEHOLDER = "[PREENCHER]"


@dataclass(frozen=True, order=True)
class Violation:
    path: str
    message: str


def find_placeholders(value: Any, path: str = "") -> Iterator[Violation]:
    """Report every field still holding the template placeholder."""
    if isinstance(value, dict):
        for key, child in value.items():
            yield from find_placeholders(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from find_placeholders(child, f"{path}[{index}]")
    elif isinstance(value, str) and PLACEHOLDER in value:
        yield Violation(path, "ainda não foi preenchido")


def find_inconsistencies(order: dict[str, Any]) -> Iterator[Violation]:
    """Check cross-field rules. Expects an order that already matches the schema."""
    if not math.isfinite(order["teto_gasto_usd"]):
        yield Violation("teto_gasto_usd", "precisa ser um número finito")

    roles = [user["papel"] for user in order["usuarios"]]
    yield from _find_duplicates(roles, "usuarios", "papel")

    features = order["funcionalidades"]
    yield from _find_duplicates([f["id"] for f in features], "funcionalidades", "id")

    for index, feature in enumerate(features):
        path = f"funcionalidades[{index}]"
        criteria_ids = [c["id"] for c in feature["criterios_de_aceite"]]
        yield from _find_duplicates(criteria_ids, f"{path}.criterios_de_aceite", "id")
        for role_index, role in enumerate(feature["papeis"]):
            if role not in roles:
                yield Violation(
                    f"{path}.papeis[{role_index}]",
                    f'papel "{role}" não foi declarado em usuarios',
                )


def _find_duplicates(values: list[str], path: str, field: str) -> Iterator[Violation]:
    seen: set[str] = set()
    for index, value in enumerate(values):
        if value in seen:
            yield Violation(f"{path}[{index}].{field}", f'"{value}" está repetido')
        seen.add(value)
