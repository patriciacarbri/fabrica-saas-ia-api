"""Hands out tasks, checks what comes back and stops whenever a person must decide.

The line never calls a tool by name. Whoever does a task, a plugin, a program or a person,
receives the same folder, and the result passes through the same checks.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Protocol

from linha.assembly.domain import (
    MAX_ATTEMPTS,
    SECURITY_ITEMS,
    Approval,
    Change,
    Presented,
    Progress,
    Run,
    Slice,
    Station,
    blocking_findings,
    criteria_of,
    failed_items,
    find_plan_problems,
    inspect_changes,
    inspect_test_station,
    missing_criteria,
    review_problems,
    slices_of,
)


class LineStopped(Exception):
    """The line needs Patricia. The message says why and what to do."""


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    report: str


@dataclass(frozen=True)
class Task:
    """Only tests and construction may write in the service. The others answer in a schema."""

    station: Station
    attempt: int
    instructions: str
    schema: str | None = None

    @property
    def writable(self) -> bool:
        return self.schema is None


class Tasks(Protocol):
    def open(self, task: Task) -> None: ...
    def answer(self, task: Task) -> dict[str, Any]: ...
    def seal(self, task: Task) -> str: ...
    def tokens(self, task: Task) -> int | None: ...
    def close(self, task: Task) -> None: ...


class Workshop(Protocol):
    def run(self, task: Task) -> None:
        """Run the chosen tool with no access beyond the task."""


class Workspace(Protocol):
    """The slice's branch. Only files are taken from the work folder, never its git data."""

    def open(self, name: str) -> None: ...
    def discard(self) -> None: ...
    def collect(self) -> list[Change]: ...
    def added_tests(self) -> list[str]: ...
    def fingerprint(self, paths: tuple[str, ...]) -> str: ...
    def seal(self) -> str: ...
    def commit(self, message: str) -> None: ...
    def diff(self) -> str: ...


class Checks(Protocol):
    def verify(self) -> CheckResult: ...
    def run_reserved(self, slice_id: str) -> list[str]:
        """Return the identifiers of the criteria that failed, and nothing else."""


class ReservedScenarios(Protocol):
    def save(self, slice_id: str, scenarios: list[dict[str, Any]]) -> None: ...


class State(Protocol):
    def load(self) -> Run | None: ...
    def save(self, run: Run) -> None: ...
    def record(
        self, station: str, slice_id: str | None, result: str, tokens: int | None = None
    ) -> None: ...


class Delivery(Protocol):
    def open_pull_request(self, item: Slice, body: str) -> str: ...


@dataclass(frozen=True)
class Ports:
    tasks: Tasks
    workspace: Workspace
    checks: Checks
    reserved: ReservedScenarios
    state: State
    delivery: Delivery
    render: Callable[..., str]
    say: Callable[[str], None]


class Assembly:
    def __init__(self, order: dict[str, Any], ports: Ports) -> None:
        self._order = order
        self._ports = ports
        self._criteria = criteria_of(order)

    # --- Plan ----------------------------------------------------------------------------------

    def _plan_task(self) -> Task:
        run = self._ports.state.load()
        if run and run.approved:
            raise LineStopped("O plano já foi aprovado. As fatias não mudam depois disso.")
        self._ports.workspace.open("plano")
        text = self._ports.render("fatiar", criterios=self._criteria, pedido=self._order)
        return Task(Station.PLAN, 1, text, "plano")

    def _check_plan(self) -> str:
        task = self._plan_task()
        plan = self._ports.tasks.answer(task)
        problems = find_plan_problems(plan, self._order)
        if problems:
            raise LineStopped("O plano tem problemas:\n- " + "\n- ".join(problems))
        self._ports.state.save(Run(plan))
        self._ports.state.record(Station.PLAN, None, "ok")
        return "Plano dentro do padrão. Falta a sua aprovação."

    def approve_plan(self) -> None:
        run = self._ports.state.load()
        if not run:
            raise LineStopped("Ainda não há plano. Comece pela tarefa de fatiar.")
        self._ports.state.save(replace(run, approved=True))
        self._ports.workspace.open("plano")
        self._ports.workspace.discard()

    # --- Tasks ---------------------------------------------------------------------------------

    def open_task(self, slice_id: str | None) -> Task:
        """The current task. Opening it again changes nothing."""
        task = self._slice_task(slice_id) if slice_id else self._plan_task()
        self._ports.tasks.open(task)
        return task

    def work(self, slice_id: str | None, workshop: Workshop) -> Task:
        task = self.open_task(slice_id)
        # Otherwise an edit made outside would be sealed by a tool that did nothing.
        untouched = not slice_id or self._ports.workspace.seal() == self._open(slice_id)[1].known
        workshop.run(task)
        if slice_id and untouched:
            self._update(slice_id, sealed=self._seal(task))
        elif slice_id:
            self._ports.say("Os arquivos já tinham sido alterados fora da oficina.")
        tokens = self._ports.tasks.tokens(task)
        self._ports.state.record(task.station, slice_id, "feita na oficina", tokens)
        return task

    def _slice_task(self, slice_id: str) -> Task:
        item, progress = self._open(slice_id)
        if progress.pull_request:
            raise LineStopped(f"A fatia já foi entregue: {progress.pull_request}")
        if progress.presented and progress.presented.blocks:
            raise LineStopped(
                f"A fatia {slice_id} falhou {MAX_ATTEMPTS} vezes e espera a sua aprovação para "
                f"continuar. Último motivo:\n{progress.feedback}"
            )
        self._ports.workspace.open(slice_id)
        if progress.known is None:
            self._update(slice_id, known=self._ports.workspace.seal())
        station, attempt = progress.station, progress.attempt
        common = {"fatia": item.raw, "criterios": self._texts(item)}
        if station is Station.TESTS:
            return Task(station, attempt, self._ports.render("testes", **common))
        if station is Station.SCENARIOS:
            return Task(station, attempt, self._ports.render("cenarios", **common), "cenarios")
        if station is Station.BUILD:
            feedback = progress.feedback or "Primeira tentativa."
            text = self._ports.render("construir", retorno=feedback, **common)
            return Task(station, attempt, text)
        text = self._ports.render(
            "revisar",
            itens=self._review_items(item, station),
            diferenca=self._ports.workspace.diff(),
            **common,
        )
        return Task(station, attempt, text, "revisao")

    # --- Checks --------------------------------------------------------------------------------

    def check(self, slice_id: str | None) -> str:
        """Check the current task. Advance if it passed, say what is wrong if it did not."""
        if slice_id is None:
            return self._check_plan()
        task = self._slice_task(slice_id)
        item, progress = self._open(slice_id)
        answer = self._ports.tasks.answer(task) if task.schema else {}
        seal = self._seal(task)
        if progress.sealed != seal:
            reason = f"a tarefa {task.station} foi feita ou alterada fora da oficina restrita"
            self._require_approval(item, f"{task.station}:{seal}", [reason])

        if task.station is Station.TESTS:
            message = self._check_tests(item)
        elif task.station is Station.SCENARIOS:
            message = self._check_scenarios(item, answer)
        elif task.station is Station.BUILD:
            message = self._check_build(item)
        else:
            message = self._check_review(item, task.station, answer)
        self._ports.tasks.close(task)
        return message

    def approve(self, slice_id: str, reason: str) -> None:
        """Valid only for the exact changes that made the line stop."""
        if not reason.strip():
            raise LineStopped("Escreva o motivo da aprovação. Ele aparece no PR.")
        _, progress = self._open(slice_id)
        presented = progress.presented
        if not presented:
            raise LineStopped("Esta fatia não está esperando aprovação.")
        approval = {presented.content: Approval(presented.what, reason)}
        self._update(slice_id, approvals=progress.approvals | approval, presented=None)
        self._ports.state.record("aprovar", slice_id, reason)

    def _check_tests(self, item: Slice) -> str:
        problems = inspect_test_station(self._ports.workspace.collect())
        missing = missing_criteria(item.criteria, self._ports.workspace.added_tests())
        problems += [f"critério {c} sem teste visível" for c in missing]
        if problems:
            raise LineStopped("Os testes não foram aceitos:\n- " + "\n- ".join(problems))
        self._ports.workspace.commit(f"test: define os testes da fatia {item.id}")
        return self._advance(item, Station.TESTS, Station.SCENARIOS)

    def _check_scenarios(self, item: Slice, answer: dict[str, Any]) -> str:
        scenarios = answer["cenarios"]
        if {scenario["criterio"] for scenario in scenarios} != set(item.criteria):
            raise LineStopped("Os cenários reservados não cobrem exatamente os critérios da fatia.")
        self._ports.reserved.save(item.id, scenarios)
        return self._advance(item, Station.SCENARIOS, Station.BUILD)

    def _check_build(self, item: Slice) -> str:
        # First of all, because the next steps execute files that came from the work folder.
        gate = inspect_changes(self._ports.workspace.collect(), item.sensitive)
        if gate.refusals:
            return self._fail("porteiro", item, "\n".join(gate.refusals))
        if gate.approvals:
            content = self._ports.workspace.fingerprint(gate.approval_paths)
            self._require_approval(item, f"porteiro:{content}", list(gate.approvals))

        self._ports.say("Verificando testes e segurança...")
        result = self._ports.checks.verify()
        if not result.passed:
            return self._fail("verificar", item, result.report)

        self._ports.say("Executando os cenários reservados...")
        failed = self._ports.checks.run_reserved(item.id)
        if failed:
            lines = [f"[{c}] {self._criteria[c]}" for c in failed]
            return self._fail("reservados", item, "Critérios não atendidos:\n" + "\n".join(lines))
        self._update(item.id, verified=self._ports.workspace.fingerprint(()))
        return self._advance(item, Station.BUILD, Station.REVIEW_CORRECTNESS)

    def _check_review(self, item: Slice, station: Station, answer: dict[str, Any]) -> str:
        problems = review_problems(self._review_items(item, station), answer["itens"])
        if problems:
            raise LineStopped("A revisão está incompleta:\n- " + "\n- ".join(problems))
        serious = failed_items(answer["itens"]) + blocking_findings(answer["achados"])
        if serious:
            return self._fail(station, item, "\n".join(serious))
        if station is Station.REVIEW_CORRECTNESS:
            return self._advance(item, station, Station.REVIEW_SECURITY)
        return self._deliver(item)

    def _deliver(self, item: Slice) -> str:
        progress = self._open(item.id)[1]
        if self._ports.workspace.fingerprint(()) != progress.verified:
            self._update(item.id, station=Station.BUILD)
            raise LineStopped("O código mudou depois de verificado. Confira a construção de novo.")
        approvals = [f"- {a.what}: {a.reason}" for a in progress.approvals.values()]
        self._ports.workspace.commit(f"feat: {item.title}")
        body = self._ports.render(
            "pr",
            fatia=item.raw,
            criterios=self._texts(item),
            tentativas=str(progress.attempt),
            aprovacao="\n".join(approvals) or "Nenhuma foi necessária.",
        )
        url = self._ports.delivery.open_pull_request(item, body)
        self._update(item.id, pull_request=url)
        self._ports.state.record("entregar", item.id, url)
        return f"PR aberto: {url}"

    # --- Helpers -----------------------------------------------------------------------------

    def _review_items(self, item: Slice, station: Station) -> dict[str, str]:
        return self._texts(item) if station is Station.REVIEW_CORRECTNESS else SECURITY_ITEMS

    def _seal(self, task: Task) -> str:
        return f"{self._ports.workspace.seal()}:{self._ports.tasks.seal(task)}"

    def _require_approval(self, item: Slice, content: str, reasons: list[str]) -> None:
        if content in self._open(item.id)[1].approvals:
            return
        self._update(item.id, presented=Presented(content, "; ".join(reasons)))
        self._ports.state.record("porteiro", item.id, "espera aprovação")
        raise LineStopped("Esta fatia precisa da sua aprovação:\n- " + "\n- ".join(reasons))

    def _texts(self, item: Slice) -> dict[str, str]:
        return {c: self._criteria[c] for c in item.criteria}

    def _advance(self, item: Slice, station: Station, following: Station) -> str:
        known = self._ports.workspace.seal()
        self._update(item.id, station=following, known=known, sealed=None, presented=None)
        self._ports.state.record(station, item.id, "ok")
        return f"{station}: aprovada. Próxima tarefa: {following}."

    def _fail(self, station: str, item: Slice, reason: str) -> str:
        """Send the slice back to construction, or to Patricia after too many attempts."""
        self._ports.state.record(station, item.id, "falhou")
        attempt = self._open(item.id)[1].attempt
        feedback = f"Estação {station}:\n{reason}"
        self._update(
            item.id,
            station=Station.BUILD,
            attempt=attempt + 1,
            feedback=feedback,
            known=self._ports.workspace.seal(),
            sealed=None,
            presented=None,
        )
        if attempt % MAX_ATTEMPTS == 0:
            what = f"continuar depois de {attempt} tentativas"
            presented = Presented(f"tentativas:{attempt}", what, blocks=True)
            self._update(item.id, presented=presented)
            raise LineStopped(f"A fatia {item.id} falhou {MAX_ATTEMPTS} vezes. Motivo:\n{feedback}")
        return f"Não passou. Volta para construir, tentativa {attempt + 1}.\n{feedback}"

    def _open(self, slice_id: str) -> tuple[Slice, Progress]:
        run = self._ports.state.load()
        if not run or not run.approved:
            raise LineStopped("O plano ainda não foi aprovado.")
        for item in slices_of(run.plan):
            if item.id == slice_id:
                return item, run.slices.get(slice_id, Progress())
        raise LineStopped(f"A fatia {slice_id} não existe no plano.")

    def _update(self, slice_id: str, **values: Any) -> None:
        run = self._ports.state.load()
        if not run:
            raise LineStopped("Ainda não há plano. Comece pela tarefa de fatiar.")
        progress = replace(run.slices.get(slice_id, Progress()), **values)
        self._ports.state.save(replace(run, slices=run.slices | {slice_id: progress}))
