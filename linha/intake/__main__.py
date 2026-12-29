"""Command line entry point: python3 -m linha.intake <order.yaml>"""

import argparse
import sys
from pathlib import Path

from linha.intake.adapters import JsonSchemaChecker, YamlOrderReader
from linha.intake.application import UnreadableOrderError, validate_order

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "pedidos" / "esquema.json"

ACCEPTED = 0
REFUSED = 1
UNREADABLE = 2


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m linha.intake", description="Valida um pedido de serviço."
    )
    parser.add_argument("pedido", type=Path, help="caminho do arquivo YAML do pedido")
    order_path = parser.parse_args(arguments).pedido

    try:
        violations = validate_order(
            YamlOrderReader(order_path), JsonSchemaChecker(SCHEMA_PATH)
        )
    except UnreadableOrderError as error:
        print(f"ERRO: {order_path}: {error}", file=sys.stderr)
        return UNREADABLE

    if violations:
        print(f"RECUSADO: {order_path} ({len(violations)} problema(s))")
        for violation in violations:
            print(f"  - {violation.path or 'pedido'}: {violation.message}")
        return REFUSED

    print(f"ACEITO: {order_path}")
    return ACCEPTED


if __name__ == "__main__":
    sys.exit(main())
