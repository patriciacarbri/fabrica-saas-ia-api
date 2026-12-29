"""Stations 5: the service's own checks, then the reserved scenarios against the running app."""

import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from linha.assembly.adapters.scenarios import ScenarioRunner
from linha.assembly.application import CheckResult, LineStopped

WEB_PORT, MAIL_PORT = 25173, 28025


class ServiceChecks:
    """Runs only after the gatekeeper confirmed that scripts and containers were not changed."""

    def __init__(self, clone: Callable[[], Path], reserved: Path, reports: Path) -> None:
        self._clone = clone
        self._reserved = reserved
        self._reports = reports

    def verify(self) -> CheckResult:
        environment = os.environ | {
            "CHECK_PROJECT_NAME": "fabrica-verificacao",
            "CHECK_WEB_PORT": str(WEB_PORT),
            "CHECK_MAIL_PORT": str(MAIL_PORT),
            "BASE_REF": "origin/main",
        }
        result = subprocess.run(
            ["./verificar.sh"],
            cwd=self._clone(),
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        return CheckResult(result.returncode == 0, (result.stdout + result.stderr)[-12000:])

    def run_reserved(self, slice_id: str) -> list[str]:
        """Includes the scenarios of earlier slices, so that nothing delivered breaks."""
        files = sorted(self._reserved.glob("*.yaml"))
        if self._reserved / f"{slice_id}.yaml" not in files:
            raise LineStopped(f"Faltam os cenários reservados da fatia {slice_id}.")
        environment = os.environ | {
            "PROJECT_NAME": "fabrica-reservados",
            "WEB_PORT": str(WEB_PORT),
            "MAIL_PORT": str(MAIL_PORT),
            "HOST_UID": str(os.getuid()),
            "HOST_GID": str(os.getgid()),
        }
        compose = ["docker", "compose"]
        up = [*compose, "up", "--build", "--wait", "--wait-timeout", "180"]
        try:
            started = subprocess.run(
                up, cwd=self._clone(), env=environment, capture_output=True, text=True, check=False
            )
            if started.returncode:
                raise LineStopped(f"O serviço não subiu:\n{started.stderr[-2000:]}")
            runner = ScenarioRunner(f"http://localhost:{WEB_PORT}", f"http://localhost:{MAIL_PORT}")
            failures = {}
            for file in files:
                for scenario in yaml.safe_load(file.read_text(encoding="utf-8")):
                    reason = runner.run(scenario)
                    if reason:
                        failures[f"{file.stem}/{scenario['id']}"] = (scenario["criterio"], reason)
        finally:
            down = [*compose, "down", "--volumes", "--remove-orphans", "--timeout", "2"]
            subprocess.run(
                down, cwd=self._clone(), env=environment, capture_output=True, check=False
            )
        self._write_report(slice_id, failures)
        return sorted({criterion for criterion, _ in failures.values()})

    def _write_report(self, slice_id: str, failures: dict[str, tuple[str, str]]) -> None:
        """For Patricia only. Whoever builds receives just the criterion."""
        lines = [f"{name} [{criterion}] {reason}" for name, (criterion, reason) in failures.items()]
        self._reports.mkdir(parents=True, exist_ok=True)
        report = self._reports / f"{slice_id}-reservados.txt"
        report.write_text("\n".join(lines) or "Todos passaram.", encoding="utf-8")


class ReservedRepository:
    """Another private repository. Its folder is never mounted in any container."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def save(self, slice_id: str, scenarios: list[dict[str, Any]]) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        content = yaml.safe_dump(scenarios, allow_unicode=True, sort_keys=False)
        (self._folder / f"{slice_id}.yaml").write_text(content, encoding="utf-8")


def copy_template(template: Path, target: Path) -> None:
    ignored = shutil.ignore_patterns(".git", "node_modules", "__pycache__", "dist")
    shutil.copytree(template, target, ignore=ignored)
