"""Rules of the line. No I/O and no third-party imports."""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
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
    sensitive: bool
    raw: dict[str, Any]


class Station(StrEnum):
    PLAN = "fatiar"
    TESTS = "testes"
    SCENARIOS = "cenarios"
    BUILD = "construir"
    REVIEW_CORRECTNESS = "revisar-correcao"
    REVIEW_SECURITY = "revisar-seguranca"


@dataclass(frozen=True)
class Presented:
    """What made the line stop, waiting for Patricia."""

    content: str
    what: str
    # Set when the slice failed too many times: nothing continues before the approval.
    blocks: bool = False


@dataclass(frozen=True)
class Approval:
    what: str
    reason: str


@dataclass(frozen=True)
class Progress:
    station: Station = Station.TESTS
    attempt: int = 1
    feedback: str = ""
    # Seals of the work folder: before the task, and as the workshop left it.
    known: str | None = None
    sealed: str | None = None
    presented: Presented | None = None
    approvals: dict[str, Approval] = field(default_factory=dict)
    verified: str | None = None
    pull_request: str | None = None


@dataclass(frozen=True)
class Run:
    """The slices only exist after a plan, and the plan only counts once approved."""

    plan: dict[str, Any]
    approved: bool = False
    slices: dict[str, Progress] = field(default_factory=dict)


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
# Python runs a .pth or .so without anyone importing it by name.
SOURCES = ("backend/src/*", "backend/tests/*", "frontend/src/*")
SOURCE_TYPES = ("*.py", "*.ts", "*.tsx", "*.css", "*.json", "*.svg", "*.html", "*.txt", "*.md")
TESTS = ("backend/tests/*", "*.test.ts", "*.test.tsx")
# Files that change how every test runs, even when they are new.
TEST_CONTROL = (
    "*conftest.py",
    "*/__mocks__/*",
    "*setupTests.*",
    "*sitecustomize.py",
    "*usercustomize.py",
)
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
# Characters that make a person read something different from what the machine executes.
HIDDEN_TEXT = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")
RISKY_CODE = re.compile(
    r"auth\s*=\s*(None|\[\])|csrf_exempt|mark_safe|\b(eval|exec|__import__)\(|\bnew Function\b"
    r"|\b(subprocess|importlib|pickle|marshal|ctypes)\b|os\.(system|popen|environ|getenv|exec|spawn)"
    r"|\.(raw|extra)\(|RawSQL|\.cursor\(|BYPASSRLS|SECURITY DEFINER"
    r"|\b(import|from) (socket|requests|httpx|aiohttp|urllib|http\.client|smtplib)\b"
    r"|dangerouslySetInnerHTML|innerHTML|document\.write|\blocalStorage\b"
)


# Refused in any folder, even where other files are allowed.
SECRET_FILES = re.compile(
    r"(^|/)(\.env[^/]*|\.netrc|\.pgpass|\.npmrc|\.pypirc|id_(rsa|dsa|ecdsa|ed25519)|credentials(\.json)?)$"
    r"|\.(pem|key|p12|pfx|jks|keystore|kdbx)$|(^|/)segredos/",
    re.IGNORECASE,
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
        if SECRET_FILES.search(path) and change.kind is not ChangeKind.DELETED:
            refusals.append(f"{path}: arquivo que costuma guardar segredo")
            continue
        if matches(path, SOURCES) and not matches(path, SOURCE_TYPES):
            refusals.append(f"{path}: tipo de arquivo não permitido no código")
            continue
        if HIDDEN_TEXT.search(change.added_text):
            refusals.append(f"{path}: contém caracteres invisíveis ou de controle")
            continue
        if matches(path, TESTS) and not new:
            approvals.append(f"{path}: teste existente {change.kind}")
        if matches(path, TEST_CONTROL):
            approvals.append(f"{path}: controla como os testes rodam")
        if matches(path, TESTS) and SKIPPED_TEST.search(change.added_text):
            approvals.append(f"{path}: teste pulado")
        if SILENCED_CHECK.search(change.added_text):
            approvals.append(f"{path}: aviso de verificação silenciado")
        risky = RISKY_CODE.search(change.added_text)
        if risky and matches(path, SOURCES) and not matches(path, TESTS):
            approvals.append(f"{path}: usa recurso perigoso ({risky.group().strip()})")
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


def inspect_test_station(changes: list[Change]) -> list[str]:
    """Whoever writes the tests may only add tests."""
    return [
        f"{c.path}: esta estação só pode criar arquivos de teste novos"
        for c in changes
        if c.kind is not ChangeKind.ADDED
        or not matches(c.path, TESTS)
        or matches(c.path, TEST_CONTROL)
    ] + list(inspect_changes(changes).refusals)


# --- Reviews --------------------------------------------------------------------------------

# Every review answers all of these, with evidence. OWASP API Security Top 10:2023 and Top 10:2025.
SECURITY_ITEMS = {
    "SEG1": "Toda rota exige autenticação e o papel certo (API2, API5, A01, A07)",
    "SEG2": "Uma organização não lê, altera nem apaga dados de outra (API1, A01)",
    "SEG3": "Toda entrada é validada, sem injeção em SQL, HTML ou comandos (A05)",
    "SEG4": "A resposta e a escrita só expõem os campos necessários (API3)",
    "SEG5": "Dados pessoais, senhas e segredos não aparecem em código, erro ou registro (A04, A09)",
    "SEG6": "Há limite para listas, tamanhos e repetição de operações (API4, API6)",
    "SEG7": "Endereços e dados de terceiros são validados, com tempo limite (API7, API10)",
    "SEG8": "Um erro no meio da operação nega o acesso e desfaz o que ficou pela metade (A10)",
}


def review_problems(items: Iterable[str], answers: Iterable[dict[str, Any]]) -> list[str]:
    """A review that skips or repeats an item is not a review."""
    items, given = list(items), [answer["id"] for answer in answers]
    problems = [f"item {i} sem resposta" for i in items if i not in given]
    problems += [f"item {i} repetido" for i in _repeated(given)]
    problems += [f"item {i} não existe" for i in sorted(set(given) - set(items))]
    return problems


def failed_items(answers: Iterable[dict[str, Any]]) -> list[str]:
    return [f"[{a['id']}] {a['evidencia']}" for a in answers if a["situacao"] == "falha"]


def blocking_findings(findings: Iterable[dict[str, Any]]) -> list[str]:
    return [
        f"[{f['severidade']}] {f['arquivo']}:{f['linha']} {f['cenario']}"
        for f in findings
        if f["severidade"] in BLOCKING_SEVERITIES
    ]


# --- Workshop -------------------------------------------------------------------------------

HOST = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
# Publishing is the line's job, and packages are a decision of Patricia's.
FORBIDDEN_HOSTS = (
    "github.com",
    "githubusercontent.com",
    "gitlab.com",
    "bitbucket.org",
    "pypi.org",
    "pythonhosted.org",
    "npmjs.org",
    "npmjs.com",
)


def hosts_of(text: str) -> list[str]:
    lines = (line.split("#")[0].strip() for line in text.splitlines())
    return [line for line in lines if line]


def host_problems(hosts: Iterable[str]) -> list[str]:
    """Exact names only: a wildcard or an address would open more than what was reviewed."""
    problems = []
    for host in hosts:
        if not HOST.fullmatch(host):
            problems.append(f"{host}: use o nome completo, em minúsculas, sem * nem endereço IP")
        elif any(host == name or host.endswith(f".{name}") for name in FORBIDDEN_HOSTS):
            problems.append(f"{host}: destino proibido na oficina")
    return problems
