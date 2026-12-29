"""Compares construction with and without one instruction: python3 -m linha.benchmark --help"""

import argparse
import shutil
import sys
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from linha.assembly.__main__ import Line, build_line
from linha.assembly.adapters.checks import ServiceChecks
from linha.assembly.adapters.files import TASKS, TaskFolders
from linha.assembly.adapters.workshop import ContainerWorkshop
from linha.assembly.adapters.workspace import GitWorkspace, git
from linha.assembly.application import LineStopped, Task
from linha.assembly.domain import Station, inspect_changes
from linha.benchmark.domain import (
    Outcome,
    average_tokens,
    judge,
    rules_of,
    without_rule,
)

# The smallest number with which a result can be told from luck.
MIN_TIMES = 4


@dataclass(frozen=True)
class Trial:
    service: Path
    reserved: Path
    runs: Path
    slice_id: str
    tool: Path


def run_once(run: Trial, name: str, task: Task) -> Outcome:
    """One construction from the same start, judged by the same locks as a real slice."""
    workspace = GitWorkspace(run.service, run.runs)
    workspace.open(name)
    tasks = TaskFolders(lambda: workspace.clone.parent)
    tasks.open(task)
    ContainerWorkshop(run.service, run.tool, lambda: workspace.agent_dir, tasks.folder).run(task)
    tokens = tasks.tokens(task)
    try:
        gate = inspect_changes(workspace.collect())
    except LineStopped:
        return Outcome(False, tokens)
    # Work that would stop the line, even to wait for a person, is not a success. And the checks
    # execute files of the service, so a refused one never gets there.
    if gate.refusals or gate.approvals:
        return Outcome(False, tokens)
    checks = ServiceChecks(lambda: workspace.clone, run.reserved, run.runs)
    passed = checks.verify().passed and not checks.run_reserved(run.slice_id)
    return Outcome(passed, tokens)


def starting_point(line: Line, target: Path) -> None:
    """The service with the tests of the slice, before any construction."""
    shutil.copytree(line.workspace.clone, target, ignore=shutil.ignore_patterns(".git"))
    git(target, "init", "--quiet", "--initial-branch", "main")
    git(target, "add", "--all")
    git(target, "commit", "--quiet", "--message", "início")


def compare(line: Line, trial: Trial, number: int, times: int) -> None:
    task = line.assembly.open_task(trial.slice_id)
    if task.station is not Station.BUILD or task.attempt > 1:
        raise LineStopped("A fatia precisa estar na primeira tentativa de construir.")
    rule = rules_of((TASKS / "construir.md").read_text(encoding="utf-8"))[number - 1]
    shorter = replace(task, instructions=without_rule(task.instructions, rule))
    outcomes: dict[str, list[Outcome]] = {"com": [], "sem": []}
    with tempfile.TemporaryDirectory() as folder:
        service, runs = Path(folder) / "servico", Path(folder) / "execucoes"
        trial = replace(trial, service=service, runs=runs)
        starting_point(line, service)
        # Alternated, so that a slow or unstable moment affects both sides.
        for turn in range(1, times + 1):
            for side, version in (("com", task), ("sem", shorter)):
                outcome = run_once(trial, f"{side}-{turn}", version)
                outcomes[side].append(outcome)
                print(f"{side} a instrução, {turn}: {'passou' if outcome.passed else 'falhou'}")
    verdict = judge(outcomes["com"], outcomes["sem"])
    print(f"\nInstrução {number}:\n{rule}\n")
    for side, passed in (("com", verdict.passed_with), ("sem", verdict.passed_without)):
        tokens = average_tokens(outcomes[side])
        used = "não informados" if tokens is None else tokens
        print(f"{side}: {passed} de {times} passaram, tokens por execução: {used}")
    print(f"Probabilidade de ser acaso: {verdict.chance:.0%}")
    print(verdict.decision)


def main(arguments: list[str] | None = None) -> int:
    rules = rules_of((TASKS / "construir.md").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(
        prog="python3 -m linha.benchmark",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(f"{n}. {rule[2:]}" for n, rule in enumerate(rules, start=1)),
    )
    parser.add_argument("servico", type=Path, help="pasta do serviço")
    parser.add_argument("fatia", help="fatia na primeira tentativa de construir")
    parser.add_argument("instrucao", type=int, choices=range(1, len(rules) + 1), metavar="numero")
    parser.add_argument("--ferramenta", type=Path, required=True, help="pasta da ferramenta")
    parser.add_argument("--vezes", type=int, default=5, help="execuções de cada lado, padrão 5")
    options = parser.parse_args(arguments)
    if options.vezes < MIN_TIMES:
        parser.error(f"use ao menos {MIN_TIMES} execuções de cada lado")
    service = options.servico.resolve()
    reserved = service.with_name(f"{service.name}-cenarios")
    line = build_line(service, reserved)
    tool = options.ferramenta.resolve()
    trial = Trial(service, reserved, service, options.fatia, tool)
    try:
        compare(line, trial, options.instrucao, options.vezes)
    except LineStopped as reason:
        print(f"PAROU: {reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
