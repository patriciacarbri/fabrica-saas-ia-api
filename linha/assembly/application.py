"""Runs the stations in order and stops whenever a person must decide."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from linha.assembly.domain import (
    MAX_ATTEMPTS,
    Change,
    GateResult,
    Slice,
    blocking_findings,
    criteria_of,
    find_plan_problems,
    inspect_changes,
    inspect_test_station,
    missing_criteria,
    slices_of,
)

BUILDERS = {
    "backend": "data-squad:backend-engineer",
    "frontend": "data-squad:frontend-engineer",
}
TEST_AUTHOR = "data-squad:qa-engineer"
REVIEWERS = ("data-squad:code-reviewer", "data-squad:security-reviewer")


class LineStopped(Exception):
    """The line needs Patricia. The message says why and what to do."""


class AgentFailed(LineStopped):
    """Carries the cost, because a run that failed was charged too."""

    def __init__(self, message: str, cost_usd: float) -> None:
        super().__init__(message)
        self.cost_usd = cost_usd


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    report: str


class Agents(Protocol):
    """Each call is one isolated container. Returns the structured answer, if one was asked."""

    def run(
        self, role: str, agent: str | None, prompt: str, budget: float, schema: str | None = None
    ) -> "AgentResult": ...


@dataclass(frozen=True)
class AgentResult:
    cost_usd: float
    answer: dict[str, Any] | None = None


class Workspace(Protocol):
    """The slice's branch. Only files are taken from the agent, never its git data."""

    def open(self, name: str) -> None: ...
    def discard(self) -> None: ...
    def collect(self) -> list[Change]: ...
    def added_tests(self) -> list[str]: ...
    def fingerprint(self, paths: tuple[str, ...]) -> str: ...
    def commit(self, message: str) -> None: ...
    def diff(self) -> str: ...


class Checks(Protocol):
    def verify(self) -> CheckResult: ...
    def run_reserved(self, slice_id: str) -> list[str]:
        """Return the identifiers of the criteria that failed, and nothing else."""


class ReservedScenarios(Protocol):
    def save(self, slice_id: str, scenarios: list[dict[str, Any]]) -> None: ...


class State(Protocol):
    def load(self) -> dict[str, Any]: ...
    def save(self, state: dict[str, Any]) -> None: ...
    def record(self, station: str, slice_id: str | None, cost: float, result: str) -> None: ...
    def spent(self, slice_id: str | None = None) -> float: ...


class Delivery(Protocol):
    def open_pull_request(self, item: Slice, body: str) -> str: ...


@dataclass(frozen=True)
class Ports:
    agents: Agents
    workspace: Workspace
    checks: Checks
    reserved: ReservedScenarios
    state: State
    delivery: Delivery
    render: Callable[..., str]
    say: Callable[[str], None]


class Assembly:
    def __init__(self, order: dict[str, Any], ports: Ports, run_budget: float) -> None:
        self._order = order
        self._ports = ports
        self._run_budget = run_budget
        self._criteria = criteria_of(order)

    # --- Station 2 ---------------------------------------------------------------------------

    def plan(self) -> dict[str, Any]:
        state = self._ports.state.load()
        if state.get("approved"):
            raise LineStopped("O plano já foi aprovado. As fatias não mudam depois disso.")
        self._ports.workspace.open("plano")
        prompt = self._ports.render("fatiar", criterios=self._criteria, pedido=self._order)
        answer = self._ask("fatiar", None, "review", None, prompt, "plano").answer
        self._ports.workspace.discard()
        assert answer is not None
        problems = find_plan_problems(answer, self._order)
        if problems:
            raise LineStopped("O plano veio com problemas. Rode de novo:\n- " + "\n- ".join(problems))
        self._ports.state.save({"plan": answer, "approved": False, "slices": {}})
        return answer

    def approve_plan(self) -> None:
        state = self._ports.state.load()
        if "plan" not in state:
            raise LineStopped("Ainda não há plano. Rode a estação fatiar.")
        self._ports.state.save(state | {"approved": True})

    # --- Stations 3 to 7 -----------------------------------------------------------------------

    def run_slice(self, slice_id: str) -> str:
        item, progress = self._open(slice_id)
        if progress.get("pull_request"):
            raise LineStopped(f"A fatia já foi entregue: {progress['pull_request']}")
        self._ports.workspace.open(slice_id)
        if not progress.get("tests_ready"):
            self._write_tests(item)
            self._update(slice_id, tests_ready=True)

        # Work already built is checked again, not paid for again, after a stop or a crash.
        feedback, built = progress.get("feedback", ""), progress.get("built", False)
        for attempt in range(progress.get("attempt", 1), MAX_ATTEMPTS + 1):
            self._update(slice_id, attempt=attempt, feedback=feedback, built=built, waiting=False)
            if not built:
                self._build(item, feedback)
                self._update(slice_id, built=True)
            built = False
            feedback = self._inspect(item, attempt)
            if not feedback:
                return self._deliver(item, attempt)
            self._ports.say(f"Tentativa {attempt} não passou.")
        self._update(slice_id, attempt=1, feedback=feedback, built=False)
        raise LineStopped(
            f"A fatia {slice_id} falhou {MAX_ATTEMPTS} vezes. Último motivo:\n{feedback}"
        )

    def approve(self, slice_id: str, reason: str) -> None:
        """Valid only for the exact changes that made the line stop."""
        _, progress = self._open(slice_id)
        if not progress.get("waiting"):
            raise LineStopped("Esta fatia não está esperando aprovação.")
        approval = {"content": progress["presented"], "reason": reason}
        self._update(slice_id, approval=approval)
        self._ports.state.record("aprovar", slice_id, 0, reason)

    def _write_tests(self, item: Slice) -> None:
        prompt = self._ports.render("testes", fatia=item.raw, criterios=self._texts(item))
        self._ask("testes", item.id, "tests", TEST_AUTHOR, prompt)
        problems = inspect_test_station(self._ports.workspace.collect())
        missing = missing_criteria(item.criteria, self._ports.workspace.added_tests())
        problems += [f"critério {c} sem teste visível" for c in missing]
        if problems:
            self._ports.workspace.discard()
            raise LineStopped("Os testes não foram aceitos. Rode de novo:\n- " + "\n- ".join(problems))

        prompt = self._ports.render("cenarios", fatia=item.raw, criterios=self._texts(item))
        answer = self._ask("cenarios", item.id, "review", None, prompt, "cenarios").answer
        assert answer is not None
        scenarios = answer["cenarios"]
        covered = {scenario["criterio"] for scenario in scenarios}
        if covered != set(item.criteria):
            raise LineStopped("Os cenários reservados não cobrem os critérios da fatia. Rode de novo.")
        self._ports.reserved.save(item.id, scenarios)
        self._ports.workspace.commit(f"test: define os testes da fatia {item.id}")

    def _build(self, item: Slice, feedback: str) -> None:
        for layer in item.layers:
            prompt = self._ports.render(
                "construir",
                camada=layer,
                fatia=item.raw,
                criterios=self._texts(item),
                retorno=feedback or "Primeira tentativa.",
            )
            self._ask(f"construir-{layer}", item.id, "build", BUILDERS[layer], prompt)

    def _inspect(self, item: Slice, attempt: int) -> str:
        """Return what the builder must fix, or an empty text when everything passed."""
        # First of all, because the next steps execute files that came from the agent.
        gate = inspect_changes(self._ports.workspace.collect(), item.sensitive)
        if gate.refusals:
            return self._fail("porteiro", item, "\n".join(gate.refusals))
        self._require_approval(item, attempt, gate)

        self._ports.say("Verificando testes e segurança...")
        result = self._ports.checks.verify()
        if not result.passed:
            return self._fail("verificar", item, result.report)

        self._ports.say("Executando os cenários reservados...")
        failed = self._ports.checks.run_reserved(item.id)
        if failed:
            lines = [f"[{c}] {self._criteria[c]}" for c in failed]
            return self._fail("reservados", item, "Critérios não atendidos:\n" + "\n".join(lines))

        prompt = self._ports.render(
            "revisar", fatia=item.raw, criterios=self._texts(item), diferenca=self._ports.workspace.diff()
        )
        findings: list[str] = []
        for reviewer in REVIEWERS:
            answer = self._ask("revisar", item.id, "review", reviewer, prompt, "revisao").answer
            assert answer is not None
            findings += blocking_findings(answer["achados"])
        return self._fail("revisar", item, "\n".join(findings)) if findings else ""

    def _require_approval(self, item: Slice, attempt: int, gate: GateResult) -> None:
        content = self._ports.workspace.fingerprint(gate.approval_paths)
        approval = self._open(item.id)[1].get("approval") or {}
        if not gate.approvals or approval.get("content") == content:
            return
        self._update(item.id, waiting=True, presented=content, attempt=attempt)
        self._ports.state.record("porteiro", item.id, 0, "espera aprovação")
        raise LineStopped("Esta fatia precisa da sua aprovação:\n- " + "\n- ".join(gate.approvals))

    def _deliver(self, item: Slice, attempt: int) -> str:
        approval = self._open(item.id)[1].get("approval") or {}
        self._ports.workspace.commit(f"feat: {item.title}")
        body = self._ports.render(
            "pr",
            fatia=item.raw,
            criterios=self._texts(item),
            tentativas=attempt,
            custo=f"{self._ports.state.spent(item.id):.2f}",
            aprovacao=approval.get("reason", "Não foi necessária."),
        )
        url = self._ports.delivery.open_pull_request(item, body)
        self._update(item.id, pull_request=url)
        self._ports.state.record("entregar", item.id, 0, url)
        return url

    # --- Helpers -----------------------------------------------------------------------------

    def _texts(self, item: Slice) -> dict[str, str]:
        return {c: self._criteria[c] for c in item.criteria}

    def _fail(self, station: str, item: Slice, reason: str) -> str:
        self._ports.state.record(station, item.id, 0, "falhou")
        return f"Estação {station}:\n{reason}"

    def _ask(
        self,
        station: str,
        slice_id: str | None,
        role: str,
        agent: str | None,
        prompt: str,
        schema: str | None = None,
    ) -> AgentResult:
        remaining = float(self._order["teto_gasto_usd"]) - self._ports.state.spent()
        if remaining <= 0:
            raise LineStopped("O teto de gasto do pedido foi atingido.")
        self._ports.say(f"Agente trabalhando: {station}...")
        try:
            result = self._ports.agents.run(
                role, agent, prompt, min(remaining, self._run_budget), schema
            )
        except AgentFailed as failure:
            self._ports.state.record(station, slice_id, failure.cost_usd, "agente parou")
            raise
        self._ports.state.record(station, slice_id, result.cost_usd, "ok")
        if schema and result.answer is None:
            raise LineStopped(f"A estação {station} não devolveu a resposta no formato pedido.")
        return result

    def _open(self, slice_id: str) -> tuple[Slice, dict[str, Any]]:
        state = self._ports.state.load()
        if not state.get("approved"):
            raise LineStopped("O plano ainda não foi aprovado.")
        for item in slices_of(state["plan"]):
            if item.id == slice_id:
                return item, state["slices"].get(slice_id, {})
        raise LineStopped(f"A fatia {slice_id} não existe no plano.")

    def _update(self, slice_id: str, **values: Any) -> None:
        state = self._ports.state.load()
        state["slices"][slice_id] = state["slices"].get(slice_id, {}) | values
        self._ports.state.save(state)
