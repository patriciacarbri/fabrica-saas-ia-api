"""Command line of the assisted line: python3 -m linha.assembly --help"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Any

from linha.assembly.adapters.agent_container import ContainerAgents
from linha.assembly.adapters.checks import ReservedRepository, ServiceChecks, copy_template
from linha.assembly.adapters.files import FileState, GitHubDelivery, render
from linha.assembly.adapters.workspace import GitWorkspace, git
from linha.assembly.application import Assembly, LineStopped, Ports
from linha.assembly.domain import criteria_of
from linha.intake.__main__ import SCHEMA_PATH
from linha.intake.adapters import JsonSchemaChecker, YamlOrderReader
from linha.intake.application import UnreadableOrderError, validate_order

FACTORY = Path(__file__).resolve().parents[2]
TEMPLATE = FACTORY / "moldes" / "src"
ORDERS = FACTORY / "pedidos"
PROJECTS = FACTORY.parent
RUNS = FACTORY / "painel" / "execucoes"
CREDENTIAL = Path.home() / ".config" / "fabrica" / "agente.env"
ORDER_FILE = "pedido.yaml"


def read_order(path: Path) -> dict[str, Any]:
    reader = YamlOrderReader(path)
    try:
        violations = validate_order(reader, JsonSchemaChecker(SCHEMA_PATH))
    except UnreadableOrderError as error:
        raise LineStopped(f"{path}: {error}") from error
    if violations:
        raise LineStopped(f"Pedido recusado. Rode: python3 -m linha.intake {path}")
    return reader.read()


def create_service(name: str) -> None:
    """Folders come from the factory and from the validated order, not from free input."""
    orders = {path.stem: path for path in ORDERS.glob("*.yaml")}
    if name not in orders:
        raise LineStopped(f"Não há pedido {name}.yaml em {ORDERS}")
    order_path = orders[name]
    order = read_order(order_path)
    target = PROJECTS / order["servico"]
    if target.exists():
        raise LineStopped(f"{target} já existe.")
    copy_template(TEMPLATE, target)
    (target / ORDER_FILE).write_bytes(order_path.read_bytes())
    git(target, "init", "--quiet", "--initial-branch", "main")
    git(target, "add", "--all")
    git(target, "commit", "--quiet", "--message", "feat: cria o serviço a partir do molde")
    print(f"Serviço {order['servico']} criado em {target}")
    print("Crie o repositório privado dele no GitHub:")
    print(f"  cd {target} && gh repo create {order['servico']} --private --source . --push")


def build_assembly(service: Path, reserved: Path, run_budget: float) -> tuple[Assembly, FileState]:
    order = read_order(service / ORDER_FILE)
    runs = RUNS / order["servico"]
    state = FileState(runs)
    workspace = GitWorkspace(service, runs / "fatias")
    ports = Ports(
        agents=ContainerAgents(service, lambda: workspace.agent_dir, CREDENTIAL),
        workspace=workspace,
        checks=ServiceChecks(lambda: workspace.clone, reserved, runs / "relatorios"),
        reserved=ReservedRepository(reserved),
        state=state,
        delivery=GitHubDelivery(service, workspace),
        render=render,
        say=lambda text: print(text, flush=True),
    )
    return Assembly(order, ports, run_budget), state


def show_plan(service: Path, state: FileState) -> None:
    content = state.load()
    if "plan" not in content:
        raise LineStopped("Ainda não há plano. Rode a estação fatiar.")
    criteria = criteria_of(read_order(service / ORDER_FILE))
    print("Plano aprovado" if content["approved"] else "Plano à espera da sua aprovação")
    for item in content["plan"]["fatias"]:
        progress = content["slices"].get(item["id"], {})
        waiting = "espera aprovação" if progress.get("waiting") else ""
        status = progress.get("pull_request") or waiting or "pendente"
        mark = " (sensível)" if item["sensivel"] else ""
        print(f"\n{item['id']}. {item['titulo']}{mark} [{status}]")
        print(f"   {item['objetivo']}")
        for criterion in item["criterios"]:
            print(f"   - {criterion}: {criteria[criterion]}")
        for route in item["contrato"]:
            print(f"   > {route['metodo']} {route['caminho']}: {route['descricao']}")


def show_summary(state: FileState) -> None:
    slices = state.load().get("slices", {})
    total = 0.0
    print(f"{'fatia':<8}{'custo (US$)':>12}{'construções':>13}{'falhas':>8}  situação")
    entries = state.entries()
    for name in dict.fromkeys(e["fatia"] for e in entries):
        rows = [e for e in entries if e["fatia"] == name]
        cost = sum(e["custo_usd"] for e in rows)
        total += cost
        builds = sum(e["estacao"].startswith("construir") for e in rows)
        failures = sum(e["resultado"] == "falhou" for e in rows)
        status = slices.get(name, {}).get("pull_request", "") if name else "plano"
        print(f"{name or '-':<8}{cost:>12.2f}{builds:>13}{failures:>8}  {status}")
    print(f"Total: US$ {total:.2f} (estimativa do Claude Code)")


def parse(arguments: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python3 -m linha.assembly")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("novo", help="cria o serviço a partir do molde")
    create.add_argument("pedido", help="nome do arquivo em pedidos/, sem .yaml")

    def service_command(name: str, text: str) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=text)
        command.add_argument("servico", type=Path, help="pasta do serviço")
        command.add_argument("--cenarios", type=Path, help="padrão: <servico>-cenarios")
        command.add_argument("--teto", type=float, default=5, help="US$ por execução do agente")
        return command

    service_command("fatiar", "propõe as fatias")
    service_command("plano", "mostra as fatias e a situação de cada uma")
    service_command("aprovar-plano", "registra a sua aprovação das fatias")
    service_command("executar", "leva uma fatia até o PR").add_argument("fatia")
    approve = service_command("aprovar", "aprova o conteúdo que fez a linha parar")
    approve.add_argument("fatia")
    approve.add_argument("motivo")
    service_command("resumo", "mostra custo e tentativas")
    return parser.parse_args(arguments)


def run(options: argparse.Namespace) -> None:
    if options.command == "novo":
        return create_service(options.pedido)
    service = options.servico.resolve()
    reserved = (options.cenarios or service.with_name(f"{service.name}-cenarios")).resolve()
    if reserved.is_relative_to(service):
        raise LineStopped("Os cenários reservados não podem ficar dentro do serviço.")
    assembly, state = build_assembly(service, reserved, options.teto)
    match options.command:
        case "fatiar":
            assembly.plan()
            show_plan(service, state)
        case "plano":
            show_plan(service, state)
        case "aprovar-plano":
            assembly.approve_plan()
            print("Plano aprovado.")
        case "executar":
            print(f"PR aberto: {assembly.run_slice(options.fatia)}")
        case "aprovar":
            assembly.approve(options.fatia, options.motivo)
            print("Aprovado. Rode executar de novo para continuar.")
        case "resumo":
            show_summary(state)


def main(arguments: list[str] | None = None) -> int:
    try:
        run(parse(arguments))
    except LineStopped as reason:
        print(f"PAROU: {reason}", file=sys.stderr)
        return 1
    except FileNotFoundError as error:
        print(f"PAROU: não encontrado: {error.filename}", file=sys.stderr)
        return 1
    except subprocess.SubprocessError as error:
        print(f"PAROU: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
