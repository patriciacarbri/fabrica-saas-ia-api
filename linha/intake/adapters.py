"""YAML and JSON Schema implementations of the application ports."""

import json
from collections.abc import Hashable, Iterable, Iterator
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from linha.intake.application import UnreadableOrderError
from linha.intake.domain import Violation

TYPE_NAMES = {
    "array": "uma lista",
    "boolean": "verdadeiro ou falso",
    "integer": "um número inteiro",
    "number": "um número",
    "object": "um grupo de campos",
    "string": "um texto",
}


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that refuses repeated keys instead of keeping only the last one."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Hashable] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, Hashable):
                continue  # The parent class reports unhashable keys.
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f'campo "{key}" repetido', key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


class YamlOrderReader:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> Any:
        try:
            text = self._path.read_text(encoding="utf-8")
            # The loader derives from SafeLoader, so it builds plain data only.
            return yaml.load(text, Loader=_UniqueKeyLoader)  # noqa: S506 - extends SafeLoader
        except OSError as error:
            raise UnreadableOrderError(f"não foi possível abrir: {error.strerror}") from error
        except UnicodeDecodeError as error:
            raise UnreadableOrderError("o arquivo não está em UTF-8") from error
        except (yaml.YAMLError, ValueError, RecursionError) as error:
            raise UnreadableOrderError(f"YAML inválido: {error}") from error


class JsonSchemaChecker:
    def __init__(self, schema_path: Path) -> None:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        self._validator = Draft202012Validator(schema)

    def check(self, order: Any) -> list[Violation]:
        errors = self._validator.iter_errors(order)
        # A set, because jsonschema emits one error per missing property.
        return sorted({violation for error in errors for violation in _translate(error)})


def _translate(error: ValidationError) -> Iterator[Violation]:
    path = _format_path(error.absolute_path)
    # Read from a schema of the factory, already validated by check_schema.
    expected: Any = error.validator_value
    schema: Any = error.schema
    instance: Any = error.instance
    match error.validator:
        case "required":
            for name in expected:
                if name not in instance:
                    yield Violation(_join(path, name), "campo obrigatório ausente")
        case "additionalProperties":
            for name in instance:
                if name not in schema["properties"]:
                    yield Violation(_join(path, str(name)), "campo desconhecido")
        case "type":
            yield Violation(path, f"precisa ser {TYPE_NAMES[expected]}")
        case "minItems":
            yield Violation(path, f"precisa ter ao menos {expected} item")
        case "exclusiveMinimum":
            yield Violation(path, f"precisa ser maior que {expected}")
        case "enum":
            yield Violation(path, f"precisa ser um destes: {', '.join(expected)}")
        case "pattern" if not str(error.instance).strip():
            yield Violation(path, "não pode ficar vazio")
        case "pattern":
            yield Violation(path, f"formato inválido: {schema.get('description', expected)}")
        case _:
            yield Violation(path, error.message)


def _format_path(parts: Iterable[str | int]) -> str:
    path = ""
    for part in parts:
        path = f"{path}[{part}]" if isinstance(part, int) else _join(path, part)
    return path


def _join(path: str, name: str) -> str:
    return f"{path}.{name}" if path else name
