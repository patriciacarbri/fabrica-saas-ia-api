"""Rules of the line. No I/O and no third-party imports."""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from fnmatch import fnmatchcase
from typing import Any

MAX_ATTEMPTS = 3
BLOCKING_SEVERITIES = {"critico", "alto"}


class ChangeKind(StrEnum):
    ADDED = "adicionado"
    MODIFIED = "alterado"
    DELETED = "removido"


@dataclass(frozen=True)
class Change:
    path: str
    kind: ChangeKind
    added_text: str = ""
    removed_text: str = ""


@dataclass(frozen=True)
class Slice:
    id: str
    title: str
    criteria: tuple[str, ...]
    layers: tuple[str, ...]
    sensitive: bool
    raw: dict[str, Any]


@dataclass(frozen=True)
class GateResult:
    """Refusals go back to the builder. Approvals stop the line and call Patricia."""

    refusals: tuple[str, ...]
    approvals: tuple[str, ...]
    # What an approval covers. Empty means the whole slice.
    approval_paths: tuple[str, ...] = ()


# --- Plan -----------------------------------------------------------------------------------


def criteria_of(order: dict[str, Any]) -> dict[str, str]:
    """Every testable statement of the order, by identifier. Error cases count too."""
    criteria = {}
    for feature in order["funcionalidades"]:
        for item in feature["criterios_de_aceite"]:
            text = f"Dado {item['dado']}, quando {item['quando']}, então {item['entao']}."
            criteria[f"{feature['id']}-{item['id']}"] = text
        for number, case in enumerate(feature["casos_de_erro"], start=1):
            text = f"Quando {case['situacao']}, então {case['resposta']}."
            criteria[f"{feature['id']}-E{number}"] = text
    return criteria


def slices_of(plan: dict[str, Any]) -> list[Slice]:
    return [
        Slice(
            id=item["id"],
            title=item["titulo"],
            criteria=tuple(item["criterios"]),
            layers=tuple(item["camadas"]),
            sensitive=item["sensivel"],
            raw=item,
        )
        for item in plan["fatias"]
    ]


def find_plan_problems(plan: dict[str, Any], order: dict[str, Any]) -> list[str]:
    slices, known = slices_of(plan), criteria_of(order)
    problems = [f"fatia {id_} repetida" for id_ in _repeated(s.id for s in slices)]
    assigned = [criterion for s in slices for criterion in s.criteria]
    problems += [f"critério {c} está em mais de uma fatia" for c in _repeated(assigned)]
    problems += [f"critério {c} não existe no pedido" for c in sorted(set(assigned) - set(known))]
    problems += [f"critério {c} ficou sem fatia" for c in known if c not in assigned]
    return problems


def _repeated(values: Iterable[str]) -> list[str]:
    return [value for value, count in Counter(values).items() if count > 1]


def missing_criteria(criteria: Iterable[str], covered_by: Iterable[str]) -> list[str]:
    """Criteria not mentioned in any text. Tests cite the identifier, as in [F1-C1]."""
    texts = list(covered_by)
    return [c for c in criteria if not any(f"[{c}]" in text for text in texts)]


# --- Gatekeeper -----------------------------------------------------------------------------

# Everything else is a lock of the factory: CI, containers, dependencies, configuration of the
# checks. A list of what is allowed cannot be bypassed by a file nobody thought of.
WRITABLE = (
    "backend/src/*",
    "backend/tests/*",
    "contract/openapi.json",
    "docs/*",
    "frontend/src/*",
    "README.md",
)
TESTS = ("backend/tests/*", "*.test.ts", "*.test.tsx")
# Files that change how every test runs, even when they are new.
TEST_CONTROL = ("*conftest.py", "*/__mocks__/*", "*setupTests.*")
SENSITIVE = {
    "backend/src/config/*": "configuração de segurança e autenticação",
    "backend/src/accounts/*": "contas e autenticação",
    "backend/src/organizations/*": "clientes e permissões",
    "backend/src/shared/*": "separação entre clientes",
    "backend/src/audit/*": "registro de auditoria",
    "frontend/src/services/auth.ts": "autenticação",
    "frontend/src/services/csrf.ts": "autenticação",
}
# Every module registers its router here, next to the authentication of the whole API.
ENTRY_POINT = "backend/src/config/api.py"
ROUTER_REGISTRATION = re.compile(
    r"from [\w.]+ import router as \w+_router|api\.add_router\([^=;()]*\)"
)
SKIPPED_TEST = re.compile(r"pytest\.(mark\.)?(skip|xfail)|importorskip|\.(skip|only|todo|fails)\b")
SILENCED_CHECK = re.compile(
    r"#\s*(noqa|nosec|type:\s*ignore)|ruff:\s*noqa|mypy:|eslint-disable|@ts-(ignore|expect-error|nocheck)"
    r"|NOSONAR|gitleaks:allow"
)
RISKY_MIGRATION = re.compile(
    r"\b(RemoveField|DeleteModel|RenameField|RenameModel|AlterField|AlterModelTable|RemoveConstraint"
    r"|RunSQL|RunPython|SeparateDatabaseAndState)\b|\b(DROP|TRUNCATE|DISABLE)\b"
)


def matches(path: str, patterns: Iterable[str]) -> bool:
    return any(fnmatchcase(path, pattern) for pattern in patterns)


def only_registers_routers(change: Change) -> bool:
    lines = [line for line in change.added_text.split("\n") if line.strip()]
    return (
        change.path == ENTRY_POINT
        and change.kind is ChangeKind.MODIFIED
        and not change.removed_text.strip()
        and bool(lines)
        and all(ROUTER_REGISTRATION.fullmatch(line) for line in lines)
    )


def inspect_changes(changes: Iterable[Change], sensitive_slice: bool = False) -> GateResult:
    refusals: list[str] = []
    approvals: list[str] = []
    paths: list[str] = []
    for change in changes:
        before = len(approvals)
        path, new = change.path, change.kind is ChangeKind.ADDED
        if not matches(path, WRITABLE):
            refusals.append(f"{path}: arquivo protegido, desfaça a mudança")
            continue
        if matches(path, TESTS) and not new:
            approvals.append(f"{path}: teste existente {change.kind}")
        if matches(path, TEST_CONTROL):
            approvals.append(f"{path}: controla como os testes rodam")
        if matches(path, TESTS) and SKIPPED_TEST.search(change.added_text):
            approvals.append(f"{path}: teste pulado")
        if SILENCED_CHECK.search(change.added_text):
            approvals.append(f"{path}: aviso de verificação silenciado")
        if "/migrations/" in path and (not new or RISKY_MIGRATION.search(change.added_text)):
            approvals.append(f"{path}: migration que pode alterar ou perder dados")
        approvals += [
            f"{path}: toca em {reason}"
            for pattern, reason in SENSITIVE.items()
            if fnmatchcase(path, pattern) and not only_registers_routers(change)
        ]
        if len(approvals) > before:
            paths.append(path)
    if sensitive_slice:
        approvals.append("a fatia foi marcada como sensível no plano")
        paths.clear()
    return GateResult(tuple(refusals), tuple(approvals), tuple(paths))


def inspect_test_station(changes: Iterable[Change]) -> list[str]:
    """The test author may only add tests."""
    return [
        f"{c.path}: esta estação só pode criar arquivos de teste novos"
        for c in changes
        if c.kind is not ChangeKind.ADDED
        or not matches(c.path, TESTS)
        or matches(c.path, TEST_CONTROL)
    ]


def blocking_findings(findings: Iterable[dict[str, Any]]) -> list[str]:
    return [
        f"[{f['severidade']}] {f['arquivo']}:{f['linha']} {f['cenario']}"
        for f in findings
        if f["severidade"] in BLOCKING_SEVERITIES
    ]
