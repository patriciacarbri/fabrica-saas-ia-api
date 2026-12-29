"""Stores a secret without showing it: python3 -m linha.secret_store <folder> <name>"""

import argparse
import getpass
import os
import re
import secrets
import sys
import tempfile
from pathlib import Path

NAME = re.compile(r"[a-z][a-z0-9_]{1,62}")
MINIMUM_LENGTH = 12


class Refused(Exception):
    pass


def store(folder: Path, name: str, value: str) -> Path:
    """One file per secret, readable only by its owner and never inside a repository."""
    if not NAME.fullmatch(name):
        raise Refused("Use um nome em minúsculas, com letras, números e _.")
    folder = folder.resolve()
    if not folder.is_dir():
        raise Refused(f"A pasta não existe: {folder}")
    if any((parent / ".git").exists() for parent in (folder, *folder.parents)):
        raise Refused("A pasta está dentro de um repositório Git. Escolha outra.")
    value = value.strip()
    if len(value) < MINIMUM_LENGTH:
        raise Refused(f"O valor precisa ter ao menos {MINIMUM_LENGTH} caracteres.")
    target = folder / "segredos"
    if target.is_symlink():
        raise Refused("A pasta segredos é um link. Use uma pasta comum.")
    target.mkdir(mode=0o700, exist_ok=True)
    target.chmod(0o700)
    # Created already closed to others, with no moment in between.
    descriptor, temporary = tempfile.mkstemp(dir=target, prefix=f".{name}.")
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(value)
    return Path(temporary).replace(target / name)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m linha.secret_store")
    parser.add_argument("pasta", type=Path, help="pasta fora de qualquer repositório")
    parser.add_argument("nome", help="nome do segredo, em minúsculas")
    parser.add_argument("--gerar", action="store_true", help="gera um valor aleatório")
    options = parser.parse_args(arguments)
    # There is no option for the value: it would stay in the shell history.
    value = secrets.token_urlsafe(48) if options.gerar else getpass.getpass("Valor (não aparece): ")
    try:
        print(f"Guardado em {store(options.pasta, options.nome, value)}")
    except Refused as reason:
        print(f"RECUSADO: {reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
