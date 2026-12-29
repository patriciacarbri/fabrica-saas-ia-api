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
from linha.assembly.adapters.files import FileState, TaskFolders, render
from linha.assembly.adapters.scenarios import contains
from linha.assembly.adapters.workshop import ContainerWorkshop, run_redacted
from linha.assembly.adapters.workspace import GitWorkspace
from linha.assembly.application import Assembly, CheckResult, LineStopped, Ports, Task
from linha.assembly.domain import (
    SECURITY_ITEMS,
    Approval,
    Change,
    ChangeKind,
    Presented,
    Progress,
    Run,
    Station,
    criteria_of,
    find_plan_problems,
    host_problems,
    hosts_of,
    inspect_changes,
    inspect_test_station,
    slices_of,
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

    def test_dangerous_code_asks_for_approval(self) -> None:
        for path, text in (
            ("backend/src/tasks/api.py", '@router.get("/x", auth=None)'),
            ("backend/src/tasks/api.py", "@csrf_exempt"),
            ("backend/src/tasks/api.py", "import subprocess"),
            ("backend/src/tasks/api.py", "eval(text)"),
            ("backend/src/tasks/adapters.py", "Task.objects.raw(sql)"),
            ("backend/src/tasks/adapters.py", "with connection.cursor() as c:"),
            ("backend/src/tasks/adapters.py", "import requests"),
            ("backend/src/tasks/adapters.py", 'os.environ["SECRET_KEY"]'),
            ("frontend/src/modules/tasks/View.tsx", "<p dangerouslySetInnerHTML={x} />"),
            ("backend/src/sitecustomize.py", "x = 1"),
        ):
            with self.subTest(text=text):
                self.assertTrue(inspect_changes([Change(path, ADDED, text)]).approvals)

    def test_refuses_hidden_text_and_unknown_file_types(self) -> None:
        for change in (
            Change("backend/src/tasks/api.py", ADDED, "x = 1  # \u202e oculto"),
            Change("backend/src/tasks/api.py", ADDED, "x = 1\rapi.auth = 2"),
            Change("docs/nota.md", ADDED, "texto\u200b"),
            Change("backend/src/x.pth", ADDED, "import tasks"),
            Change("backend/src/tasks/lib.so", ADDED),
            Change("backend/tests/run.sh", ADDED, "true"),
            Change("docs/.env", ADDED),
            Change("docs/servidor.pem", ADDED),
            Change("docs/segredos/token.md", ADDED),
        ):
            with self.subTest(path=change.path, text=change.added_text):
                self.assertTrue(inspect_changes([change]).refusals)


class ToolNetworkTest(unittest.TestCase):
    def test_accepts_only_exact_names(self) -> None:
        self.assertEqual(host_problems(["api.example.com"]), [])
        for host in (
            "*.example.com",
            ".example.com",
            "1.1.1.1",
            "example",
            "https://example.com",
            "example.com\nx.com",
            "example.com|.*",
            "github.com",
            "api.github.com",
            "pypi.org",
        ):
            with self.subTest(host=host):
                self.assertTrue(host_problems([host]))


def review(items: list[str], failing: str = "", findings: Any = ()) -> dict[str, Any]:
    return {
        "itens": [
            {
                "id": item,
                "situacao": "falha" if item == failing else "atende",
                "evidencia": f"evidência de {item} em a.py",
            }
            for item in items
        ],
        "achados": list(findings),
    }


class FakeFactory:
    """Every port in memory. Each list says what happens in the next attempts."""

    def __init__(self) -> None:
        self.opened: list[Task] = []
        self.changes = [Change("backend/src/tasks/api.py", ADDED, "x")]
        self.test_changes = [
            Change("backend/tests/test_tasks.py", ADDED, " ".join(f"[{c}]" for c in CRITERIA))
        ]
        self.verifications: list[CheckResult] = []
        self.reserved_failures: list[list[str]] = []
        self.answers: dict[str, dict[str, Any]] = {
            "fatiar": {"fatias": [make_slice()]},
            "cenarios": {
                "cenarios": [{"id": f"R{n}", "criterio": c} for n, c in enumerate(CRITERIA)]
            },
            "revisar-correcao": review(CRITERIA),
            "revisar-seguranca": review(list(SECURITY_ITEMS)),
        }
        self.commits: list[str] = []
        self.files = self.content = "v1"
        self.body = ""

    # Workshop and tasks
    def run(self, task: Task) -> None: ...

    def answer(self, task: Task) -> dict[str, Any]:
        return self.answers[task.station]

    def close(self, task: Task) -> None: ...

    # Workspace. The two protocols have `open` and `seal`, told apart by the argument.
    def open(self, target: Any) -> None:
        if isinstance(target, Task):
            self.opened.append(target)

    def seal(self, task: Task | None = None) -> str:
        return json.dumps(self.answers.get(task.station)) if task else self.files

    def tokens(self, task: Task) -> int | None:
        return 100

    def discard(self) -> None: ...

    def collect(self) -> list[Change]:
        return self.changes if self.commits else self.test_changes

    def added_tests(self) -> list[str]:
        return [change.added_text for change in self.test_changes]

    def fingerprint(self, paths: tuple[str, ...]) -> str:
        return self.content

    def commit(self, message: str) -> None:
        self.commits.append(message)

    def diff(self) -> str:
        return "diff"

    # Checks, reserved scenarios and delivery
    def verify(self) -> CheckResult:
        return self.verifications.pop(0) if self.verifications else CheckResult(True, "")

    def run_reserved(self, slice_id: str) -> list[str]:
        return self.reserved_failures.pop(0) if self.reserved_failures else []

    def save(self, slice_id: str, scenarios: list[dict[str, Any]]) -> None: ...

    def open_pull_request(self, item: Any, body: str) -> str:
        self.body = body
        return "https://example.com/pr/1"


class MessagesTest(unittest.TestCase):
    """What Patricia and the builder read is part of the rule."""

    def test_every_refusal_and_approval_names_the_file_and_the_reason(self) -> None:
        code, test = "backend/src/tasks/x.py", "backend/tests/test_x.py"
        migration = "backend/src/tasks/migrations/0002_x.py"
        for change, refusals, approvals in (
            (Change("x.sh", ADDED), ["arquivo protegido, desfaça a mudança"], []),
            (Change("docs/.env", ADDED), ["arquivo que costuma guardar segredo"], []),
            (Change("frontend/src/x.sh", ADDED), ["tipo de arquivo não permitido no código"], []),
            (Change(code, ADDED, "\x00"), ["contém caracteres invisíveis ou de controle"], []),
            (Change(test, MODIFIED), [], ["teste existente alterado"]),
            (Change("backend/tests/a/conftest.py", ADDED), [], ["controla como os testes rodam"]),
            (Change(test, ADDED, "pytest.skip()"), [], ["teste pulado"]),
            (Change(code, ADDED, "# noqa"), [], ["aviso de verificação silenciado"]),
            (Change(code, ADDED, "x = eval(y)"), [], ["usa recurso perigoso (eval()"]),
            (
                Change(migration, ADDED, "DROP"),
                [],
                ["migration que pode alterar ou perder dados"],
            ),
        ):
            with self.subTest(change=change):
                result = inspect_changes([change])
                self.assertEqual(result.refusals, tuple(f"{change.path}: {r}" for r in refusals))
                self.assertEqual(result.approvals, tuple(f"{change.path}: {a}" for a in approvals))

    def test_a_refusal_does_not_hide_the_next_file(self) -> None:
        last = Change("verificar.sh", MODIFIED)
        for first in (
            Change("x.sh", ADDED),
            Change("docs/.env", ADDED),
            Change("frontend/src/x.sh", ADDED),
            Change("backend/src/tasks/x.py", ADDED, "\x00"),
        ):
            with self.subTest(first=first):
                self.assertEqual(len(inspect_changes([first, last]).refusals), 2)

    def test_sensitive_slice_says_why(self) -> None:
        result = inspect_changes([], sensitive_slice=True)
        self.assertEqual(result.approvals, ("a fatia foi marcada como sensível no plano",))

    def test_criteria_and_slices_carry_the_words_of_the_order(self) -> None:
        accept = {"id": "C1", "dado": "a", "quando": "b", "entao": "c"}
        error = {"situacao": "d", "resposta": "e"}
        feature = {"id": "F1", "criterios_de_aceite": [accept], "casos_de_erro": [error]}
        self.assertEqual(
            criteria_of({"funcionalidades": [feature]}),
            {"F1-C1": "Dado a, quando b, então c.", "F1-E1": "Quando d, então e."},
        )
        [item] = slices_of({"fatias": [make_slice(sensivel=True)]})
        self.assertEqual((item.title, item.sensitive), ("Criar tarefa", True))

    def test_network_list_and_its_problems(self) -> None:
        text = "example.com # motivo\n\n# só comentário\napi.example.com\n"
        self.assertEqual(hosts_of(text), ["example.com", "api.example.com"])
        self.assertEqual(host_problems(["github.com"]), ["github.com: destino proibido na oficina"])


class AssemblyTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = FileState(Path(folder.name))
        self.fake = fake = FakeFactory()
        ports = Ports(fake, fake, fake, fake, self.state, fake, render, lambda text: None)
        self.line = Assembly(ORDER, ports)

    def start(self) -> None:
        self.line.work(None, self.fake)
        self.line.check(None)
        self.line.approve_plan()

    def step(self) -> str:
        self.line.work("S1", self.fake)
        return self.line.check("S1")

    def until(self, station: str) -> None:
        while self.line.open_task("S1").station != station:
            self.step()

    def until_stopped(self, reason: str) -> None:
        self.until("construir")
        with self.assertRaisesRegex(LineStopped, reason):
            self.step()

    def progress(self) -> Progress:
        run = self.state.load()
        assert run
        return run.slices["S1"]

    def test_goes_from_order_to_pull_request(self) -> None:
        self.start()
        stations = []
        for _ in range(5):
            stations.append(self.line.open_task("S1").station)
            message = self.step()
        self.assertEqual(
            stations, ["testes", "cenarios", "construir", "revisar-correcao", "revisar-seguranca"]
        )
        self.assertEqual(message, "PR aberto: https://example.com/pr/1")
        self.assertEqual(len(self.fake.commits), 2)
        self.assertIn("Nenhuma foi necessária.", self.fake.body)
        for text in [self.fake.body, *(task.instructions for task in self.fake.opened)]:
            self.assertNotIn("{{", text)
        with self.assertRaisesRegex(LineStopped, "já foi entregue"):
            self.step()

    def test_only_tests_and_construction_may_write(self) -> None:
        self.start()
        self.until("revisar-seguranca")
        self.assertEqual(
            {task.station for task in self.fake.opened if task.writable}, {"testes", "construir"}
        )

    def test_needs_approved_plan(self) -> None:
        self.line.check(None)
        with self.assertRaisesRegex(LineStopped, "não foi aprovado"):
            self.step()

    def test_work_outside_the_workshop_needs_approval(self) -> None:
        self.start()
        self.until("construir")
        with self.assertRaisesRegex(LineStopped, "fora da oficina"):
            self.line.check("S1")
        self.line.approve("S1", "fiz à mão")
        self.line.check("S1")
        self.assertEqual(self.progress().station, "revisar-correcao")

    def test_change_after_the_workshop_needs_approval(self) -> None:
        self.start()
        self.until("construir")
        self.line.work("S1", self.fake)
        self.fake.files = "alterado depois"
        with self.assertRaisesRegex(LineStopped, "fora da oficina"):
            self.line.check("S1")

    def test_idle_tool_does_not_seal_a_change_made_outside(self) -> None:
        self.start()
        self.until("construir")
        self.fake.files = "alterado antes"
        for _ in range(2):
            self.line.work("S1", self.fake)
            with self.assertRaisesRegex(LineStopped, "fora da oficina"):
                self.line.check("S1")

    def test_answer_swapped_after_the_workshop_needs_approval(self) -> None:
        self.start()
        self.until("revisar-seguranca")
        self.fake.answers["revisar-seguranca"] = review(list(SECURITY_ITEMS), failing="SEG2")
        self.line.work("S1", self.fake)
        self.fake.answers["revisar-seguranca"] = review(list(SECURITY_ITEMS))
        with self.assertRaisesRegex(LineStopped, "fora da oficina"):
            self.line.check("S1")

    def test_builder_learns_only_the_failed_criterion(self) -> None:
        self.start()
        self.until("construir")
        self.assertIn("Primeira tentativa.", self.line.open_task("S1").instructions)
        self.fake.reserved_failures = [[CRITERIA[0]]]
        self.step()
        task = self.line.open_task("S1")
        self.assertEqual((task.station, task.attempt), ("construir", 2))
        self.assertIn(f"Critérios não atendidos:\n[{CRITERIA[0]}]", task.instructions)
        self.assertNotIn("R0", task.instructions)

    def test_serious_finding_goes_back_and_minor_one_does_not(self) -> None:
        finding = {"arquivo": "a.py", "linha": 3, "cenario": "vaza dados"}
        for severity, station in (("alto", "construir"), ("medio", "revisar-seguranca")):
            with self.subTest(severity=severity):
                self.setUp()
                self.start()
                self.until("revisar-correcao")
                findings = [finding | {"severidade": severity}]
                self.fake.answers["revisar-correcao"] = review(CRITERIA, findings=findings)
                self.step()
                task = self.line.open_task("S1")
                self.assertEqual(task.station, station)
        self.assertNotIn("vaza dados", task.instructions)

    def test_slice_marked_as_sensitive_in_the_plan_needs_approval(self) -> None:
        self.fake.answers["fatiar"] = {"fatias": [make_slice(sensivel=True)]}
        self.start()
        self.until_stopped("marcada como sensível")

    def test_failed_security_item_goes_back(self) -> None:
        self.start()
        self.until("revisar-seguranca")
        self.fake.answers["revisar-seguranca"] = review(list(SECURITY_ITEMS), failing="SEG2")
        self.step()
        task = self.line.open_task("S1")
        self.assertEqual(task.station, "construir")
        self.assertIn("[SEG2]", task.instructions)

    def test_incomplete_review_is_refused(self) -> None:
        self.start()
        self.until("revisar-seguranca")
        items = list(SECURITY_ITEMS)
        for given in (items[1:], [*items, items[0]], [*items, "SEG99"]):
            with self.subTest(given=given):
                self.fake.answers["revisar-seguranca"] = review(given)
                with self.assertRaisesRegex(LineStopped, "incompleta"):
                    self.step()
        self.assertEqual(self.fake.body, "")

    def test_stops_after_three_attempts_until_approved(self) -> None:
        self.start()
        self.until("construir")
        self.fake.verifications = [CheckResult(False, "testes falharam")] * 3
        self.step()
        self.step()
        with self.assertRaisesRegex(LineStopped, "falhou 3 vezes"):
            self.step()
        with self.assertRaisesRegex(LineStopped, "espera a sua aprovação"):
            self.line.open_task("S1")
        self.line.approve("S1", "mais três")
        self.assertEqual(self.line.open_task("S1").attempt, 4)

    def test_refused_file_never_reaches_the_checks(self) -> None:
        self.start()
        self.until("construir")
        self.fake.changes = [Change("verificar.sh", MODIFIED)]
        self.fake.verify = lambda: self.fail("executou arquivo alterado")  # type: ignore[method-assign]
        self.assertIn("arquivo protegido", self.step())

    def test_approval_is_for_the_exact_content(self) -> None:
        self.start()
        self.until("construir")
        self.fake.changes = [Change("backend/src/accounts/api.py", MODIFIED)]
        with self.assertRaisesRegex(LineStopped, "sua aprovação"):
            self.step()
        self.line.approve("S1", "conferi o login")
        self.fake.content = "v2"
        with self.assertRaisesRegex(LineStopped, "sua aprovação"):
            self.line.check("S1")
        self.line.approve("S1", "conferi de novo")
        self.line.check("S1")
        self.until("revisar-seguranca")
        self.step()
        self.assertIn("toca em contas e autenticação: conferi de novo", self.fake.body)

    def test_nothing_to_approve_and_reason_is_required(self) -> None:
        self.start()
        with self.assertRaisesRegex(LineStopped, "não está esperando"):
            self.line.approve("S1", "ok")
        with self.assertRaisesRegex(LineStopped, "motivo"):
            self.line.approve("S1", " ")

    def test_test_without_criterion_is_not_accepted(self) -> None:
        self.start()
        self.fake.test_changes = [Change("backend/tests/test_tasks.py", ADDED, "sem nada")]
        with self.assertRaisesRegex(LineStopped, "sem teste visível"):
            self.step()
        self.assertEqual(self.fake.commits, [])

    def test_code_changed_after_the_checks_is_not_delivered(self) -> None:
        self.start()
        self.until("revisar-seguranca")
        self.fake.content = "outro"
        with self.assertRaisesRegex(LineStopped, "mudou depois de verificado"):
            self.step()
        self.assertEqual(self.fake.body, "")


class TaskFoldersTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.tasks = TaskFolders(lambda: self.root)
        self.task = Task(Station.REVIEW_SECURITY, 1, "faça", "revisao")
        self.tasks.open(self.task)
        self.path = self.tasks.folder(self.task) / "saida" / "resposta.json"

    def test_reads_an_answer_in_the_standard(self) -> None:
        self.path.write_text(json.dumps(review(["SEG1"])))
        self.assertEqual(self.tasks.answer(self.task), review(["SEG1"]))
        self.assertTrue((self.tasks.folder(self.task) / "entrada/esquema.json").is_file())

    def test_refuses_anything_else(self) -> None:
        for text in ("", "não é json", "{}", "[]", '{"itens": [], "achados": []}', '{"itens": 1}'):
            with self.subTest(text=text):
                self.path.write_text(text)
                with self.assertRaises(LineStopped):
                    self.tasks.answer(self.task)

    def test_refuses_missing_answer_and_link(self) -> None:
        with self.assertRaisesRegex(LineStopped, "Falta a resposta"):
            self.tasks.answer(self.task)
        self.path.symlink_to("/etc/passwd")
        with self.assertRaisesRegex(LineStopped, "arquivo comum"):
            self.tasks.answer(self.task)


class ToolFolderTest(unittest.TestCase):
    """Everything here is refused before any container exists."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tool = Path(folder.name) / "ferramenta"
        self.tool.mkdir()
        for name in ("Dockerfile", "comando.sh", "rede"):
            (self.tool / name).touch()

    def assert_refused(self, reason: str, service: Path = Path("/servico")) -> None:
        workshop = ContainerWorkshop(service, self.tool, lambda: self.tool, lambda _: self.tool)
        with self.assertRaisesRegex(LineStopped, reason):
            workshop.run(Task(Station.BUILD, 1, ""))

    def test_refuses_tool_outside_the_standard(self) -> None:
        (self.tool / "rede").write_text("*.example.com\n")
        self.assert_refused("Rede da ferramenta recusada")
        (self.tool / "comando.sh").unlink()
        self.assert_refused("falta")

    def test_refuses_readable_secrets_and_tool_inside_the_service(self) -> None:
        self.assert_refused("dentro do serviço", self.tool.parent.resolve())
        secret = self.tool / "segredos" / "token"
        secret.parent.mkdir()
        secret.write_text("valor-de-teste-longo")
        secret.chmod(0o644)
        self.assert_refused("chmod 600")


class LeakTest(unittest.TestCase):
    """The search after the tool ends, without a container."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "saida").mkdir()
        self.workshop = ContainerWorkshop(
            Path("/servico"), self.root / "ferramenta", lambda: self.root, lambda _: self.root
        )

    def test_finds_it_in_content_and_in_names_without_repeating_it(self) -> None:
        value = b"valor-de-teste-longo"
        for name, content in (("a.txt", b"x " + value), (f"{value.decode()}.txt", b"")):
            with self.subTest(name=name):
                path = self.root / name
                path.write_bytes(content)
                with self.assertRaisesRegex(LineStopped, "Revogue") as stopped:
                    self.workshop.refuse_leaks(Task(Station.BUILD, 1, ""), [value])
                self.assertNotIn(value.decode(), str(stopped.exception))
                path.unlink()
        self.workshop.refuse_leaks(Task(Station.BUILD, 1, ""), [value])

    def test_what_the_tool_prints_is_redacted(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = run_redacted(
                ["sh", "-c", "echo a valor-de-teste-longo b; exit 3"],
                {"PATH": os.environ["PATH"]},
                [b"valor-de-teste-longo"],
            )
        self.assertEqual((code, output.getvalue()), (3, "a [oculto] b\n"))

    def test_refuses_a_folder_of_secrets_that_is_a_link(self) -> None:
        tool = self.root / "ferramenta"
        tool.mkdir()
        for name in ("Dockerfile", "comando.sh", "rede"):
            (tool / name).touch()
        (tool / "segredos").symlink_to(self.root / "saida")
        with self.assertRaisesRegex(LineStopped, "link"):
            self.workshop.run(Task(Station.BUILD, 1, ""))


class SummaryTest(unittest.TestCase):
    def test_plan_and_slices_are_separate(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            state = FileState(Path(folder))
            state.save(Run({}, True, {"S1": Progress(Station.BUILD, attempt=2)}))
            state.record("fatiar", None, "ok")
            state.record("verificar", "S1", "falhou")
            state.record("construir", "S1", "feita na oficina", 100)
            state.record("construir", "S1", "feita na oficina", 20)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                show_summary(state)
        rows = [line.split() for line in output.getvalue().splitlines()[1:]]
        self.assertEqual(
            rows, [["-", "0", "0", "0", "-", "plano"], ["S1", "2", "1", "0", "120", "construir"]]
        )


class StateTest(unittest.TestCase):
    def test_survives_an_interruption_and_refuses_an_invalid_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            state = FileState(Path(folder))
            self.assertIsNone(state.load())
            progress = Progress(
                Station.BUILD,
                presented=Presented("a", "b", blocks=True),
                approvals={"c": Approval("d", "e")},
            )
            run = Run({"fatias": []}, True, {"S1": progress})
            state.save(run)
            self.assertEqual(state.load(), run)
            file = Path(folder) / "estado.json"
            for wrong in (
                file.read_text().replace("construir", "publicar"),
                "{}",
                "x",
                '{"plan": {}, "approved": true, "slices": 1}',
            ):
                file.write_text(wrong)
                with self.assertRaisesRegex(LineStopped, "Estado ilegível"):
                    state.load()


class CreateServiceTest(unittest.TestCase):
    def test_only_known_orders(self) -> None:
        for name in ("../pedidos/modelo", "/etc/passwd", "inexistente"):
            with self.subTest(name=name), self.assertRaisesRegex(LineStopped, "Não há pedido"):
                create_service(name)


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
        self.addCleanup(os.environ.update, previous)
        self.addCleanup(os.environ.clear)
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

    def test_seal_follows_every_file(self) -> None:
        before = self.workspace.seal()
        self.assertEqual(self.workspace.seal(), before)
        (self.agent / "novo.txt").write_text("x")
        self.assertNotEqual(self.workspace.seal(), before)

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
