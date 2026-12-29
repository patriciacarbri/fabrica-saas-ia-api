import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from linha.assembly.__main__ import create_service, show_summary
from linha.assembly.adapters.agent_container import parse_result
from linha.assembly.adapters.files import FileState, render
from linha.assembly.adapters.scenarios import contains
from linha.assembly.adapters.workspace import GitWorkspace
from linha.assembly.application import (
    AgentFailed,
    AgentResult,
    Assembly,
    CheckResult,
    LineStopped,
    Ports,
)
from linha.assembly.domain import (
    Change,
    ChangeKind,
    criteria_of,
    find_plan_problems,
    inspect_changes,
    inspect_test_station,
)

ORDER = yaml.safe_load(
    (Path(__file__).parent / "fixtures" / "pedido_completo.yaml").read_text(encoding="utf-8")
)
CRITERIA = list(criteria_of(ORDER))
ADDED, MODIFIED, DELETED = ChangeKind.ADDED, ChangeKind.MODIFIED, ChangeKind.DELETED


def make_slice(id_: str = "S1", criteria: list[str] | None = None, **values: Any) -> dict[str, Any]:
    return {
        "id": id_,
        "titulo": "Criar tarefa",
        "objetivo": "Registrar uma tarefa",
        "criterios": CRITERIA if criteria is None else criteria,
        "camadas": ["backend"],
        "contrato": [],
        "sensivel": False,
        "roteiro_de_teste": "Crie uma tarefa.",
    } | values


class PlanTest(unittest.TestCase):
    def test_accepts_plan_with_every_criterion_once(self) -> None:
        self.assertEqual(find_plan_problems({"fatias": [make_slice()]}, ORDER), [])

    def test_error_cases_are_criteria(self) -> None:
        self.assertTrue(any("-E" in criterion for criterion in CRITERIA))

    def test_reports_forgotten_invented_and_repeated_criteria(self) -> None:
        plan = {
            "fatias": [
                make_slice("S1", CRITERIA[1:]),
                make_slice("S1", [CRITERIA[1], "F9-C9"]),
            ]
        }
        problems = "\n".join(find_plan_problems(plan, ORDER))
        self.assertIn(f"{CRITERIA[0]} ficou sem fatia", problems)
        self.assertIn(f"{CRITERIA[1]} está em mais de uma", problems)
        self.assertIn("F9-C9 não existe", problems)
        self.assertIn("fatia S1 repetida", problems)


class GatekeeperTest(unittest.TestCase):
    def test_refuses_changes_to_locks(self) -> None:
        for path in (
            ".github/workflows/ci.yml",
            "verificar.sh",
            "compose.yaml",
            "backend/pyproject.toml",
            "backend/uv.lock",
            "frontend/package.json",
            "frontend/vite.config.ts",
            "database/01-roles.sh",
            ".claude/settings.json",
            "CLAUDE.md",
            "pedido.yaml",
        ):
            for kind in ChangeKind:
                with self.subTest(path=path, kind=kind):
                    self.assertTrue(inspect_changes([Change(path, kind)]).refusals)

    def test_ordinary_change_needs_nobody(self) -> None:
        result = inspect_changes(
            [
                Change("backend/src/tasks/domain.py", ADDED, "class Task: ..."),
                Change("backend/tests/test_more_tasks.py", ADDED, "def test_ok(): ..."),
                Change("backend/src/tasks/migrations/0001_initial.py", ADDED, "CreateModel("),
                Change("backend/src/config/api.py", MODIFIED, "api.add_router(...)"),
            ]
        )
        self.assertEqual((result.refusals, result.approvals), ((), ()))

    def test_asks_for_approval(self) -> None:
        for change in (
            Change("backend/tests/test_organizations.py", MODIFIED, "assert True"),
            Change("backend/tests/test_organizations.py", DELETED),
            Change("frontend/src/App.test.tsx", MODIFIED),
            Change("backend/tests/test_new.py", ADDED, "@pytest.mark.skip"),
            Change("frontend/src/New.test.tsx", ADDED, "it.only('x')"),
            Change("backend/tests/unit/conftest.py", ADDED, "def pytest_runtest_call(): ..."),
            Change("backend/src/tasks/api.py", ADDED, "x = 1  # noqa"),
            Change("frontend/src/New.tsx", ADDED, "// eslint-disable-next-line"),
            Change("backend/src/accounts/api.py", MODIFIED),
            Change("backend/src/shared/database.py", MODIFIED),
            Change("backend/src/tasks/migrations/0002_drop.py", ADDED, "migrations.RemoveField("),
            Change("backend/src/tasks/migrations/0003_sql.py", ADDED, "DROP TABLE x"),
            Change("backend/src/organizations/migrations/0001_initial.py", MODIFIED),
        ):
            with self.subTest(path=change.path, text=change.added_text):
                self.assertTrue(inspect_changes([change]).approvals)

    def test_entry_point_accepts_only_the_registration_of_routers(self) -> None:
        path = "backend/src/config/api.py"
        registration = (
            "from tasks.adapters.api import router as tasks_router\n"
            'api.add_router("", tasks_router)'
        )
        self.assertEqual(inspect_changes([Change(path, MODIFIED, registration)]).approvals, ())
        for change in (
            Change(path, MODIFIED, "    auth=None,", "    auth=OrganizationSession(),"),
            Change(path, MODIFIED, "", "    auth=OrganizationSession(),"),
            Change(path, MODIFIED, 'api.add_router("", tasks_router, auth=None)'),
            Change(path, MODIFIED, f"{registration}\napi.auth = None"),
            Change(path, MODIFIED, 'api.add_router("", tasks_router); setattr(api, "auth", None)'),
            Change(path, DELETED),
            Change("backend/src/config/urls.py", MODIFIED, "", "admin.site.login = ..."),
            Change("backend/src/config/middleware.py", ADDED, "x = 1"),
        ):
            with self.subTest(path=change.path, text=change.added_text):
                self.assertTrue(inspect_changes([change]).approvals)

    def test_approval_covers_the_flagged_files_or_the_whole_sensitive_slice(self) -> None:
        changes = [
            Change("backend/src/tasks/api.py", ADDED),
            Change("backend/src/config/settings.py", MODIFIED),
        ]
        paths = inspect_changes(changes).approval_paths
        self.assertEqual(paths, ("backend/src/config/settings.py",))
        self.assertEqual(inspect_changes(changes, sensitive_slice=True).approval_paths, ())

    def test_sensitive_slice_always_asks(self) -> None:
        self.assertTrue(inspect_changes([], sensitive_slice=True).approvals)

    def test_test_author_only_adds_tests(self) -> None:
        self.assertEqual(inspect_test_station([Change("backend/tests/test_a.py", ADDED)]), [])
        for change in (
            Change("backend/src/tasks/api.py", ADDED),
            Change("backend/tests/test_organizations.py", MODIFIED),
            Change("backend/tests/conftest.py", ADDED),
        ):
            with self.subTest(path=change.path):
                self.assertTrue(inspect_test_station([change]))


class FakeFactory:
    """Every port in memory. Each list says what happens in the next attempts."""

    def __init__(self, state: FileState) -> None:
        self.state = state
        self.calls: list[tuple[str, str | None, str]] = []
        self.changes = [Change("backend/src/tasks/api.py", ADDED, "x")]
        self.test_changes = [
            Change("backend/tests/test_tasks.py", ADDED, " ".join(f"[{c}]" for c in CRITERIA))
        ]
        self.verifications: list[CheckResult] = []
        self.reserved_failures: list[list[str]] = []
        self.findings: list[dict[str, Any]] = []
        self.plan = {"fatias": [make_slice()]}
        self.cost = 0.5
        self.failure: LineStopped | None = None
        self.saved: list[dict[str, Any]] = []
        self.commits: list[str] = []
        self.content = "v1"
        self.body = ""

    def run(
        self, role: str, agent: str | None, prompt: str, budget: float, schema: str | None = None
    ) -> AgentResult:
        self.calls.append((role, agent, prompt))
        if self.failure:
            raise self.failure
        scenarios = [{"id": f"R{n}", "criterio": c} for n, c in enumerate(CRITERIA)]
        if schema == "revisao":
            findings = self.findings.pop(0) if self.findings else {"achados": []}
            return AgentResult(self.cost, findings)
        answers = {"plano": self.plan, "cenarios": {"cenarios": scenarios}}
        return AgentResult(self.cost, answers[schema] if schema else None)

    def open(self, name: str) -> None: ...

    def discard(self) -> None: ...

    def collect(self) -> list[Change]:
        return self.test_changes if self.calls[-1][0] == "tests" else self.changes

    def added_tests(self) -> list[str]:
        return [change.added_text for change in self.test_changes]

    def fingerprint(self, paths: tuple[str, ...]) -> str:
        return self.content

    def commit(self, message: str) -> None:
        self.commits.append(message)

    def diff(self) -> str:
        return "diff"

    def verify(self) -> CheckResult:
        return self.verifications.pop(0) if self.verifications else CheckResult(True, "")

    def run_reserved(self, slice_id: str) -> list[str]:
        return self.reserved_failures.pop(0) if self.reserved_failures else []

    def save(self, slice_id: str, scenarios: list[dict[str, Any]]) -> None:
        self.saved = scenarios

    def open_pull_request(self, item: Any, body: str) -> str:
        self.body = body
        return "https://example.com/pr/1"

    def builds(self) -> list[str]:
        return [prompt for role, _, prompt in self.calls if role == "build"]


class AssemblyTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = FileState(Path(folder.name))
        self.fake = FakeFactory(self.state)
        fake = self.fake
        ports = Ports(fake, fake, fake, fake, self.state, fake, render, lambda text: None)
        self.line = Assembly(ORDER | {"teto_gasto_usd": 100}, ports, run_budget=5)

    def start(self) -> None:
        self.line.plan()
        self.line.approve_plan()

    def test_goes_from_order_to_pull_request(self) -> None:
        self.start()
        self.assertEqual(self.line.run_slice("S1"), "https://example.com/pr/1")
        self.assertEqual(
            [agent for _, agent, _ in self.fake.calls],
            [
                None,
                "data-squad:qa-engineer",
                None,
                "data-squad:backend-engineer",
                "data-squad:code-reviewer",
                "data-squad:security-reviewer",
            ],
        )
        self.assertEqual(len(self.fake.commits), 2)
        self.assertIn("US$ 2.50", self.fake.body)
        self.assertNotIn("{{", self.fake.body)

    def test_needs_approved_plan(self) -> None:
        self.line.plan()
        with self.assertRaisesRegex(LineStopped, "não foi aprovado"):
            self.line.run_slice("S1")

    def test_builder_learns_only_the_failed_criterion(self) -> None:
        self.start()
        self.fake.reserved_failures = [[CRITERIA[0]]]
        self.line.run_slice("S1")
        first, second = self.fake.builds()
        self.assertIn("Primeira tentativa.", first)
        self.assertIn(f"[{CRITERIA[0]}]", second)
        self.assertNotIn("R0", second)

    def test_serious_finding_goes_back_and_minor_one_does_not(self) -> None:
        self.start()
        finding = {"arquivo": "a.py", "linha": 3, "cenario": "vaza dados"}
        clean: dict[str, Any] = {"achados": []}
        self.fake.findings = [
            {"achados": [finding | {"severidade": "alto"}]},
            clean,
            clean,
            {"achados": [finding | {"severidade": "medio"}]},
        ]
        self.line.run_slice("S1")
        self.assertEqual(len(self.fake.builds()), 2)
        self.assertIn("a.py:3 vaza dados", self.fake.builds()[1])

    def test_stops_after_three_attempts(self) -> None:
        self.start()
        self.fake.verifications = [CheckResult(False, "testes falharam")] * 3
        with self.assertRaisesRegex(LineStopped, "falhou 3 vezes"):
            self.line.run_slice("S1")
        self.assertEqual(len(self.fake.builds()), 3)

    def test_refused_file_never_reaches_the_checks(self) -> None:
        self.start()
        self.fake.changes = [Change("verificar.sh", MODIFIED)]
        self.fake.verify = lambda: self.fail("executou arquivo alterado")  # type: ignore[method-assign]
        with self.assertRaises(LineStopped):
            self.line.run_slice("S1")
        self.assertIn("verificar.sh", self.fake.builds()[1])

    def test_approval_is_for_the_exact_content_and_does_not_pay_again(self) -> None:
        self.start()
        self.fake.changes = [Change("backend/src/accounts/api.py", MODIFIED)]
        with self.assertRaisesRegex(LineStopped, "sua aprovação"):
            self.line.run_slice("S1")
        self.line.approve("S1", "conferi o login")
        self.fake.content = "v2"
        with self.assertRaisesRegex(LineStopped, "sua aprovação"):
            self.line.run_slice("S1")
        self.line.approve("S1", "conferi de novo")
        self.line.run_slice("S1")
        self.assertEqual(len(self.fake.builds()), 1)
        self.assertIn("conferi de novo", self.fake.body)

    def test_nothing_to_approve(self) -> None:
        self.start()
        with self.assertRaisesRegex(LineStopped, "não está esperando"):
            self.line.approve("S1", "ok")

    def test_test_without_criterion_is_not_accepted(self) -> None:
        self.start()
        self.fake.test_changes = [Change("backend/tests/test_tasks.py", ADDED, "sem nada")]
        with self.assertRaisesRegex(LineStopped, "sem teste visível"):
            self.line.run_slice("S1")
        self.assertEqual(self.fake.commits, [])

    def test_spending_limit_of_the_order(self) -> None:
        self.fake.cost = 100
        self.start()
        with self.assertRaisesRegex(LineStopped, "teto de gasto"):
            self.line.run_slice("S1")

    def test_failed_agent_run_is_charged(self) -> None:
        self.fake.failure = AgentFailed("parou", 1.25)
        with self.assertRaises(LineStopped):
            self.line.plan()
        self.assertEqual(self.state.spent(), 1.25)

    def test_delivered_slice_does_not_run_again(self) -> None:
        self.start()
        self.line.run_slice("S1")
        with self.assertRaisesRegex(LineStopped, "já foi entregue"):
            self.line.run_slice("S1")


class SummaryTest(unittest.TestCase):
    def test_plan_and_slices_have_separate_costs(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            state = FileState(Path(folder))
            state.record("fatiar", None, 1, "ok")
            state.record("construir-backend", "S1", 2, "ok")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                show_summary(state)
        costs = [line.split()[1] for line in output.getvalue().splitlines()[1:3]]
        self.assertEqual(costs, ["1.00", "2.00"])
        self.assertIn("Total: US$ 3.00", output.getvalue())


class CreateServiceTest(unittest.TestCase):
    def test_only_known_orders(self) -> None:
        for name in ("../pedidos/modelo", "/etc/passwd", "inexistente"):
            with self.subTest(name=name), self.assertRaisesRegex(LineStopped, "Não há pedido"):
                create_service(name)


class AgentAnswerTest(unittest.TestCase):
    def test_reads_cost_and_answer(self) -> None:
        payload = {"total_cost_usd": 0.1, "subtype": "success", "structured_output": {"a": 1}}
        self.assertEqual(parse_result(json.dumps(payload), ""), AgentResult(0.1, {"a": 1}))

    def test_error_is_not_an_answer(self) -> None:
        payload = {"total_cost_usd": 0.1, "subtype": "success", "is_error": True, "result": "401"}
        with self.assertRaises(AgentFailed):
            parse_result(json.dumps(payload), "")
        with self.assertRaisesRegex(LineStopped, "travas"):
            parse_result("", "As travas do agente não estão ativas.")


class ContainsTest(unittest.TestCase):
    def test_partial_comparison(self) -> None:
        actual = {"items": [{"id": 1, "done": False}, {"id": 2}], "total": 2}
        self.assertTrue(contains(actual, {"items": [{"id": 2}]}))
        self.assertFalse(contains(actual, {"items": [{"id": 3}]}))
        self.assertFalse(contains(actual, {"items": [{"id": 1, "done": 0}]}))


class WorkspaceTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.service = root / "service"
        (self.service / "backend/tests").mkdir(parents=True)
        (self.service / "backend/tests/test_a.py").write_text("a = 1\n")
        (self.service / ".gitignore").write_text("*.secret\n")
        # The CI machine has no git identity.
        identity = {
            f"GIT_{role}_{field}": value
            for role in ("AUTHOR", "COMMITTER")
            for field, value in (("NAME", "Teste"), ("EMAIL", "teste@example.com"))
        }
        previous = dict(os.environ)
        os.environ.update(identity)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(previous)))
        for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "início"]):
            subprocess.run(["git", "-C", str(self.service), *command], check=True)
        self.workspace = GitWorkspace(self.service, root / "runs")
        self.workspace.open("S1")
        self.agent = self.workspace.agent_dir

    def test_lists_what_the_agent_changed(self) -> None:
        (self.agent / "backend/tests/test_a.py").unlink()
        (self.agent / "backend/tests/test_ação.py").write_text("[F1-C1]\n")
        (self.agent / "hidden.secret").write_text("x\n")
        changes = {c.path: (c.kind, c.added_text) for c in self.workspace.collect()}
        self.assertEqual(
            changes,
            {
                "backend/tests/test_a.py": (DELETED, ""),
                "backend/tests/test_ação.py": (ADDED, "[F1-C1]"),
                "hidden.secret": (ADDED, "x"),
            },
        )
        self.assertEqual(self.workspace.added_tests(), ["[F1-C1]"])

    def test_shows_removed_lines_and_unusual_line_breaks(self) -> None:
        # Python also ends a line at a carriage return, so nothing after it may be left out.
        (self.agent / "backend/tests/test_a.py").write_bytes(b"b = 1\rc = 2\x0cd = 3\n")
        [change] = self.workspace.collect()
        self.assertEqual(change.added_text, "b = 1\rc = 2\x0cd = 3")
        self.assertEqual(change.removed_text, "a = 1")

    def test_fingerprint_follows_only_the_presented_files(self) -> None:
        test = self.agent / "backend/tests/test_a.py"
        test.write_text("a = 2\n")
        paths = ("backend/tests/test_a.py",)
        self.workspace.collect()
        before, everything = self.workspace.fingerprint(paths), self.workspace.fingerprint(())
        (self.agent / "novo.txt").write_text("x")
        self.workspace.collect()
        self.assertEqual(self.workspace.fingerprint(paths), before)
        self.assertNotEqual(self.workspace.fingerprint(()), everything)
        test.write_text("a = 3\n")
        self.workspace.collect()
        self.assertNotEqual(self.workspace.fingerprint(paths), before)

    def test_agent_git_data_is_never_used(self) -> None:
        self.assertFalse((self.agent / ".git").exists())
        (self.agent / ".git").mkdir()
        (self.agent / ".git/config").write_text("[core]\n\tfsmonitor = touch /tmp/x\n")
        self.assertEqual(self.workspace.collect(), [])

    def test_refuses_links(self) -> None:
        (self.agent / "atalho").symlink_to("/etc/passwd")
        with self.assertRaisesRegex(LineStopped, "link"):
            self.workspace.collect()

    def test_refuses_link_in_the_place_of_a_folder(self) -> None:
        (self.agent / "pasta").symlink_to("/etc")
        with self.assertRaisesRegex(LineStopped, "link"):
            self.workspace.collect()


if __name__ == "__main__":
    unittest.main()
