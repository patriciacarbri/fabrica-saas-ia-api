"""Command line of the assisted line: python3 -m linha.assembly --help"""

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from linha.assembly.adapters.checks import ReservedRepository, ServiceChecks, copy_template
from linha.assembly.adapters.files import FileState, GitHubDelivery, TaskFolders, render
from linha.assembly.adapters.workshop import ContainerWorkshop
from linha.assembly.adapters.workspace import GitWorkspace, git
from linha.assembly.application import Assembly, LineStopped, Ports, Task
from linha.assembly.domain import Progress, criteria_of
from linha.intake.__main__ import SCHEMA_PATH
from linha.intake.adapters import JsonSchemaChecker, YamlOrderReader
from linha.intake.application import UnreadableOrderError, validate_order

FACTORY = Path(__file__).resolve().parents[2]
TEMPLATE = FACTORY / "moldes" / "src"
ORDERS = FACTORY / "pedidos"
PROJECTS = FACTORY.parent
RUNS = FACTORY / "painel" / "execucoes"
ORDER_FILE = "pedido.yaml"


def read_order(path: Path) -> dict[str, Any]:
    reader = YamlOrderReader(path)
    try:
        violations = validate_order(reader, JsonSchemaChecker(SCHEMA_PATH))
    except UnreadableOrderError as error:
        raise LineStopped(f"{path}: {error}") from error
    if violations:
        raise LineStopped(f"Pedido recusado. Rode: python3 -m linha.intake {path}")
    return dict(reader.read())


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


@dataclass(frozen=True)
class Line:
    assembly: Assembly
    state: FileState
    workspace: GitWorkspace
    tasks: TaskFolders


def build_line(service: Path, reserved: Path) -> Line:
    order = read_order(service / ORDER_FILE)
    runs = RUNS / order["servico"]
    state = FileState(runs)
    workspace = GitWorkspace(service, runs / "fatias")
    tasks = TaskFolders(lambda: workspace.clone.parent)
    ports = Ports(
        tasks=tasks,
        workspace=workspace,
        checks=ServiceChecks(lambda: workspace.clone, reserved, runs / "relatorios"),
        reserved=ReservedRepository(reserved),
        state=state,
        delivery=GitHubDelivery(service, workspace),
        render=render,
        say=lambda text: print(text, flush=True),
    )
    return Line(Assembly(order, ports), state, workspace, tasks)


def show_task(line: Line, task: Task) -> None:
    folder = line.tasks.folder(task)
    print(f"Tarefa: {task.station}, tentativa {task.attempt}")
    print(f"  Instruções: {folder / 'entrada' / 'TAREFA.md'}")
    access = "pode alterar" if task.writable else "só leitura"
    print(f"  Serviço ({access}): {line.workspace.agent_dir}")
    if task.schema:
        print(
            f"  Resposta: {folder / 'saida' / 'resposta.json'}, no formato de entrada/esquema.json"
        )


def show_plan(service: Path, state: FileState) -> None:
    run = state.load()
    if not run:
        raise LineStopped("Ainda não há plano. Comece pela tarefa de fatiar.")
    criteria = criteria_of(read_order(service / ORDER_FILE))
    print("Plano aprovado" if run.approved else "Plano à espera da sua aprovação")
    for item in run.plan["fatias"]:
        progress = run.slices.get(item["id"])
        status = _status(progress) if progress else "pendente"
        mark = " (sensível)" if item["sensivel"] else ""
        print(f"\n{item['id']}. {item['titulo']}{mark} [{status}]")
        print(f"   {item['objetivo']}")
        for criterion in item["criterios"]:
            print(f"   - {criterion}: {criteria[criterion]}")
        for route in item["contrato"]:
            print(f"   > {route['metodo']} {route['caminho']}: {route['descricao']}")


def _status(progress: Progress) -> str:
    waiting = "espera aprovação" if progress.presented else ""
    return progress.pull_request or waiting or progress.station


def show_summary(state: FileState) -> None:
    run = state.load()
    slices = run.slices if run else {}
    print(f"{'fatia':<8}{'construções':>13}{'falhas':>8}{'aprovações':>12}{'tokens':>10}  situação")
    entries = state.entries()
    for name in dict.fromkeys(e["fatia"] for e in entries):
        rows = [e for e in entries if e["fatia"] == name]
        progress = slices.get(name)
        failures = sum(e["resultado"] == "falhou" for e in rows)
        approvals = len(progress.approvals) if progress else 0
        used = [e["tokens"] for e in rows if e.get("tokens") is not None]
        tokens = sum(used) if used else "-"
        status = _status(progress) if progress else "plano"
        attempts = progress.attempt if progress else 0
        print(f"{name or '-':<8}{attempts:>13}{failures:>8}{approvals:>12}{tokens:>10}  {status}")


def parse(arguments: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python3 -m linha.assembly")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("novo", help="cria o serviço a partir do molde")
    create.add_argument("pedido", help="nome do arquivo em pedidos/, sem .yaml")

    def service_command(name: str, text: str) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=text)
        command.add_argument("servico", type=Path, help="pasta do serviço")
        command.add_argument("--cenarios", type=Path, help="padrão: <servico>-cenarios")
        return command

    def task_command(name: str, text: str) -> argparse.ArgumentParser:
        command = service_command(name, text)
        command.add_argument("fatia", nargs="?", help="sem fatia, vale o plano")
        return command

    task_command("tarefa", "mostra a tarefa atual e onde estão os arquivos")
    workshop = task_command(
        "oficina", "faz a tarefa atual com uma ferramenta, no container restrito"
    )
    workshop.add_argument("--ferramenta", type=Path, required=True, help="pasta da ferramenta")
    task_command("conferir", "confere a tarefa atual e avança. No fim, abre o PR")
    service_command("plano", "mostra as fatias e a situação de cada uma")
    service_command("aprovar-plano", "registra a sua aprovação das fatias")
    approve = service_command("aprovar", "aprova o conteúdo que fez a linha parar")
    approve.add_argument("fatia")
    approve.add_argument("motivo")
    service_command("resumo", "mostra tentativas, falhas e aprovações")
    return parser.parse_args(arguments)


def run(options: argparse.Namespace) -> None:
    if options.command == "novo":
        return create_service(options.pedido)
    service = options.servico.resolve()
    reserved = (options.cenarios or service.with_name(f"{service.name}-cenarios")).resolve()
    if reserved.is_relative_to(service):
        raise LineStopped("Os cenários reservados não podem ficar dentro do serviço.")
    line = build_line(service, reserved)
    match options.command:
        case "tarefa":
            show_task(line, line.assembly.open_task(options.fatia))
        case "oficina":
            tool = options.ferramenta.resolve()
            workshop = ContainerWorkshop(
                service, tool, lambda: line.workspace.agent_dir, line.tasks.folder
            )
            show_task(line, line.assembly.work(options.fatia, workshop))
            print("Feita na oficina. Rode conferir.")
        case "conferir":
            print(line.assembly.check(options.fatia))
            if options.fatia is None:
                show_plan(service, line.state)
        case "plano":
            show_plan(service, line.state)
        case "aprovar-plano":
            line.assembly.approve_plan()
            print("Plano aprovado.")
        case "aprovar":
            line.assembly.approve(options.fatia, options.motivo)
            print("Aprovado. Rode conferir de novo para continuar.")
        case "resumo":
            show_summary(line.state)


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
