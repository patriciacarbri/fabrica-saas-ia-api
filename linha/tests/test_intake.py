import copy
import io
import json
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

import yaml

from linha.intake.__main__ import ACCEPTED, REFUSED, SCHEMA_PATH, UNREADABLE, main
from linha.intake.domain import Violation, find_inconsistencies, find_placeholders

COMPLETE_ORDER = Path(__file__).parent / "fixtures" / "pedido_completo.yaml"
TEMPLATE = SCHEMA_PATH.parent / "modelo.yaml"


def run(path: Path) -> tuple[int, str]:
    output = io.StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        code = main([str(path)])
    return code, output.getvalue()


def object_paths(value: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """Yield the path of every (object, field) pair in the order."""
    children = value.items() if isinstance(value, dict) else enumerate(value)
    for key, child in children:
        if isinstance(value, dict):
            yield (*path, key)
        if isinstance(child, (dict, list)):
            yield from object_paths(child, (*path, key))


def parent_of(order: Any, path: tuple[Any, ...]) -> Any:
    for part in path[:-1]:
        order = order[part]
    return order


class OrderRulesTest(unittest.TestCase):
    """The message must point to the exact place, because a person will correct the file."""

    def test_points_to_each_inconsistency(self) -> None:
        accept = [{"id": "C1"}, {"id": "C1"}]
        feature = {"id": "F1", "papeis": ["a", "z"], "criterios_de_aceite": accept}
        order = {"usuarios": [{"papel": "a"}, {"papel": "a"}], "funcionalidades": [feature] * 2}
        criteria = '.criterios_de_aceite[1].id: "C1" está repetido'
        role = '.papeis[1]: papel "z" não foi declarado em usuarios'
        self.assertEqual(
            [f"{v.path}: {v.message}" for v in find_inconsistencies(order)],
            [
                'usuarios[1].papel: "a" está repetido',
                'funcionalidades[1].id: "F1" está repetido',
                f"funcionalidades[0]{criteria}",
                f"funcionalidades[0]{role}",
                f"funcionalidades[1]{criteria}",
                f"funcionalidades[1]{role}",
            ],
        )

    def test_points_to_each_placeholder(self) -> None:
        order = {"a": {"b": ["ok", "[PREENCHER]"]}}
        self.assertEqual(
            list(find_placeholders(order)), [Violation("a.b[1]", "ainda não foi preenchido")]
        )


class IntakeTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "pedido.yaml"
        self.order = yaml.safe_load(COMPLETE_ORDER.read_text(encoding="utf-8"))

    def run_text(self, text: str) -> tuple[int, str]:
        self.path.write_text(text, encoding="utf-8")
        return run(self.path)

    def run_order(self, order: Any) -> tuple[int, str]:
        return self.run_text(yaml.safe_dump(order, allow_unicode=True))

    def assert_refused(self, order: Any, *expected: str) -> None:
        code, output = self.run_order(order)
        self.assertEqual(code, REFUSED, output)
        for text in expected:
            self.assertIn(text, output)

    def test_accepts_complete_order(self) -> None:
        code, output = run(COMPLETE_ORDER)
        self.assertEqual(code, ACCEPTED, output)

    def test_accepts_explicitly_empty_personal_data(self) -> None:
        self.order["dados_pessoais"] = []
        code, output = self.run_order(self.order)
        self.assertEqual(code, ACCEPTED, output)

    def test_refuses_untouched_template_listing_every_field(self) -> None:
        code, output = run(TEMPLATE)
        self.assertEqual(code, REFUSED)
        placeholders = TEMPLATE.read_text(encoding="utf-8").count('"[PREENCHER]"')
        self.assertEqual(output.count("ainda não foi preenchido"), placeholders)
        self.assertIn(f"({placeholders} problema(s))", output)

    def test_template_has_every_top_level_field(self) -> None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        template = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        self.assertEqual(set(template), set(schema["required"]))

    def test_refuses_order_missing_any_field(self) -> None:
        for path in list(object_paths(self.order)):
            with self.subTest(path=path):
                order = copy.deepcopy(self.order)
                del parent_of(order, path)[path[-1]]
                self.assert_refused(order, "campo obrigatório ausente")

    def test_refuses_any_field_left_null_or_blank(self) -> None:
        for path in list(object_paths(self.order)):
            for empty in (None, "   "):
                with self.subTest(path=path, empty=empty):
                    order = copy.deepcopy(self.order)
                    parent_of(order, path)[path[-1]] = empty
                    self.assert_refused(order)

    def test_refuses_empty_required_lists(self) -> None:
        for field in ("usuarios", "funcionalidades", "fora_de_escopo"):
            with self.subTest(field=field):
                self.assert_refused(self.order | {field: []}, f"{field}: precisa ter")

    def test_refuses_feature_without_criteria_or_error_cases(self) -> None:
        for field in ("criterios_de_aceite", "casos_de_erro"):
            with self.subTest(field=field):
                order = copy.deepcopy(self.order)
                order["funcionalidades"][0][field] = []
                self.assert_refused(order, f"funcionalidades[0].{field}")

    def test_refuses_unknown_field(self) -> None:
        self.assert_refused(self.order | {"prazo": "ontem"}, "prazo: campo desconhecido")

    def test_refuses_unknown_risk_level(self) -> None:
        self.assert_refused(self.order | {"nivel_risco": "nenhum"}, "baixo, medio, alto")

    def test_refuses_service_name_outside_format(self) -> None:
        for name in ("Lista", "lista tarefas", "../fora", "lista\n"):
            with self.subTest(name=name):
                self.assert_refused(self.order | {"servico": name}, "servico")

    def test_refuses_undeclared_role(self) -> None:
        self.order["funcionalidades"][0]["papeis"].append("gerente")
        self.assert_refused(self.order, 'papeis[2]: papel "gerente" não foi declarado')

    def test_refuses_repeated_ids(self) -> None:
        self.order["funcionalidades"][0]["criterios_de_aceite"][1]["id"] = "C1"
        self.assert_refused(self.order, 'criterios_de_aceite[1].id: "C1" está repetido')

    def test_refuses_repeated_features_and_roles(self) -> None:
        for field in ("funcionalidades", "usuarios"):
            with self.subTest(field=field):
                order = copy.deepcopy(self.order)
                order[field].append(copy.deepcopy(order[field][0]))
                self.assert_refused(order, "está repetido")

    def test_refuses_content_that_is_not_an_order(self) -> None:
        for text in ("", "- a\n- b\n", "apenas texto"):
            with self.subTest(text=text):
                code, output = self.run_text(text)
                self.assertEqual(code, REFUSED)
                self.assertIn("pedido: precisa ser um grupo de campos", output)

    def test_reports_unreadable_files(self) -> None:
        repeated_key = "problema: a\nproblema: b\n"
        python_object = "problema: !!python/object/apply:os.getcwd []\n"
        for text in ("a: [", repeated_key, python_object, "a: 2026-99-99\n", "? [a]\n: b\n"):
            with self.subTest(text=text):
                self.assertEqual(self.run_text(text)[0], UNREADABLE)

    def test_reports_missing_file_and_wrong_encoding(self) -> None:
        self.assertEqual(run(self.path)[0], UNREADABLE)
        self.path.write_bytes("problema: ação".encode("latin-1"))
        self.assertEqual(run(self.path)[0], UNREADABLE)


if __name__ == "__main__":
    unittest.main()
