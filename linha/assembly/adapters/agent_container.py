"""Starts one container per agent run. See ambiente/ for what it can and cannot reach."""

import json
import os
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from linha.assembly.application import AgentFailed, AgentResult, LineStopped

ENVIRONMENT = Path(__file__).resolve().parents[3] / "ambiente"
SCHEMAS = Path(__file__).resolve().parents[1] / "prompts"
# Pinned: a new version may change how hooks work. The preflight check covers the rest.
CLAUDE_CODE_VERSION = "2.1.358"
SQUAD_VERSION = "0.7.0"
TIMEOUT_SECONDS = 3600


class ContainerAgents:
    def __init__(self, service: Path, work_dir: Callable[[], Path], credential: Path) -> None:
        self._image = f"fabrica-agente-{service.name}"
        self._service = service
        self._work_dir = work_dir
        self._credential = credential
        self._squad = (
            Path.home() / ".claude/plugins/cache/patricia/data-squad" / SQUAD_VERSION
        )

    def run(
        self, role: str, agent: str | None, prompt: str, budget: float, schema: str | None = None
    ) -> AgentResult:
        self._check_requirements()
        self._build_image()
        with tempfile.TemporaryDirectory(prefix="fabrica-") as folder:
            input_dir = Path(folder)
            (input_dir / "prompt.md").write_text(prompt, encoding="utf-8")
            content = (SCHEMAS / f"{schema}.json").read_text(encoding="utf-8") if schema else ""
            (input_dir / "schema.json").write_text(content, encoding="utf-8")
            return self._execute(role, agent, budget, input_dir)

    def _check_requirements(self) -> None:
        if not self._squad.is_dir():
            raise LineStopped(f"data-squad {SQUAD_VERSION} não encontrado em {self._squad}")
        if not self._credential.is_file():
            raise LineStopped(
                f"Falta a chave do modelo em {self._credential}. Veja ambiente/README.md."
            )
        if self._credential.stat().st_mode & 0o077:
            raise LineStopped(f"Outras pessoas podem ler a chave. Rode: chmod 600 {self._credential}")

    def _build_image(self) -> None:
        """From Patricia's repository, never from the folder that the agent can change."""
        command = ["docker", "build", "--quiet", "--tag", self._image]
        command += ["--build-arg", f"CLAUDE_CODE_VERSION={CLAUDE_CODE_VERSION}"]
        command += ["--build-context", f"service={self._service}", str(ENVIRONMENT)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode:
            raise LineStopped(f"A imagem do agente não foi criada:\n{result.stderr[-3000:]}")

    def _execute(
        self, role: str, agent: str | None, budget: float, input_dir: Path
    ) -> AgentResult:
        environment = os.environ | {
            "RUN_NAME": f"fabrica-{uuid4().hex[:12]}",
            "AGENT_IMAGE": self._image,
            "HOST_UID": str(os.getuid()),
            "HOST_GID": str(os.getgid()),
            "WORK_DIR": str(self._work_dir()),
            "WORK_READ_ONLY": "true" if role == "review" else "false",
            "INPUT_DIR": str(input_dir),
            "SQUAD_DIR": str(self._squad),
            "CREDENTIAL_FILE": str(self._credential),
            "DATABASE_DIR": str(self._service / "database"),
            "FACTORY_ROLE": role,
        }
        compose = ["docker", "compose", "--file", str(ENVIRONMENT / "compose.yaml")]
        arguments = ["run", "--rm", "--no-TTY", "agent", agent or "claude", f"{budget:.2f}"]
        try:
            result = subprocess.run(
                [*compose, *arguments],
                env=environment,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SECONDS,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as error:
            raise LineStopped("O agente passou de uma hora e foi interrompido.") from error
        finally:
            down = [*compose, "down", "--volumes", "--remove-orphans", "--timeout", "2"]
            subprocess.run(down, env=environment, capture_output=True)
        return parse_result(result.stdout, result.stderr)


def parse_result(stdout: str, stderr: str) -> AgentResult:
    try:
        payload = json.loads(stdout.strip().splitlines()[-1])
        cost = float(payload["total_cost_usd"])
    except (IndexError, KeyError, TypeError, ValueError) as error:
        raise LineStopped(f"O agente não terminou:\n{(stderr or stdout)[-2000:]}") from error
    if payload.get("is_error") or payload.get("subtype") != "success":
        reason = payload.get("result") or payload.get("subtype")
        raise AgentFailed(f"O agente parou: {reason}", cost)
    return AgentResult(cost, payload.get("structured_output"))

