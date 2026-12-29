"""Runs any tool in a restricted container. See oficina/ for what it can and cannot reach."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from linha.assembly.application import LineStopped, Task
from linha.assembly.domain import host_problems, hosts_of
from linha.secret_store import MINIMUM_LENGTH

WORKSHOP = Path(__file__).resolve().parents[3] / "oficina"
TIMEOUT_SECONDS = 3600
DOCKERFILE, COMMAND, HOSTS, SECRETS = "Dockerfile", "comando.sh", "rede", "segredos"


class ContainerWorkshop:
    """The tool folder says what to install, run and reach. The limits are not up to it."""

    def __init__(
        self,
        service: Path,
        tool: Path,
        work_dir: Callable[[], Path],
        task_dir: Callable[[Task], Path],
    ) -> None:
        self._service = service
        self._tool = tool
        self._work_dir = work_dir
        self._task_dir = task_dir

    def run(self, task: Task) -> None:
        hosts = self._check_tool()
        image = self._build_images()
        with tempfile.TemporaryDirectory(prefix="fabrica-") as folder:
            allowlist = Path(folder) / "destinos"
            patterns = [f"^{host.replace('.', '[.]')}$\n" for host in hosts]
            allowlist.write_text("".join(patterns), encoding="utf-8")
            allowlist.chmod(0o644)
            secrets = Path(folder) / SECRETS
            secrets.mkdir()
            for file in self._secrets():
                shutil.copy(file, secrets)
            try:
                self._execute(task, image, allowlist, secrets)
            finally:
                self._refuse_leaks(task)

    def _check_tool(self) -> list[str]:
        for name in (DOCKERFILE, COMMAND, HOSTS):
            if not (self._tool / name).is_file():
                raise LineStopped(f"Ferramenta fora do padrão: falta {self._tool / name}")
        if self._tool.resolve().is_relative_to(self._service):
            raise LineStopped("A ferramenta não pode ficar dentro do serviço.")
        for file in self._secrets():
            if file.is_symlink() or not file.is_file():
                raise LineStopped(f"Um segredo precisa ser um arquivo comum: {file}")
            if file.stat().st_mode & 0o077:
                raise LineStopped(f"Outras pessoas podem ler o segredo. Rode: chmod 600 {file}")
            # A very short value would also be found in files where it did not leak.
            if len(file.read_bytes().strip()) < MINIMUM_LENGTH:
                raise LineStopped(f"Segredo curto demais: {file}")
        hosts = hosts_of((self._tool / HOSTS).read_text(encoding="utf-8"))
        problems = host_problems(hosts)
        if problems:
            raise LineStopped("Rede da ferramenta recusada:\n- " + "\n- ".join(problems))
        return hosts

    def _secrets(self) -> list[Path]:
        folder = self._tool / SECRETS
        return sorted(folder.iterdir()) if folder.is_dir() else []

    def _refuse_leaks(self, task: Task) -> None:
        """The tool can read its own secrets, so what it wrote is searched for them."""
        values = [file.read_bytes().strip() for file in self._secrets()]
        for folder in (self._work_dir(), self._task_dir(task) / "saida"):
            for path in (path for path in folder.rglob("*") if path.is_file()):
                content = path.read_bytes()
                if any(value and value in content for value in values):
                    raise LineStopped(
                        f"A ferramenta gravou o próprio segredo em {path}. Revogue o segredo, "
                        "crie outro e retire-o do arquivo antes de continuar."
                    )

    def _build_images(self) -> str:
        base = f"fabrica-oficina-{self._service.name}"
        # Always built here: Compose would reuse an old image, with old network rules.
        _build("fabrica-oficina-proxy", WORKSHOP / "proxy")
        _build(base, WORKSHOP, "--build-context", f"service={self._service}")
        image = f"{base}-{hashlib.sha256(str(self._tool).encode()).hexdigest()[:12]}"
        with tempfile.TemporaryDirectory(prefix="fabrica-") as folder:
            # The secrets stay out of the image, where they would remain stored.
            context = Path(folder) / "contexto"
            ignored = shutil.ignore_patterns(SECRETS, ".git")
            shutil.copytree(self._tool, context, ignore=ignored, symlinks=True)
            _build(image, context, "--build-arg", f"OFICINA={base}")
        return image

    def _execute(self, task: Task, image: str, allowlist: Path, secrets: Path) -> None:
        folder = self._task_dir(task)
        environment = {
            # Nothing else from Patricia's session gets as far as the compose file.
            **{k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "DOCKER_HOST")},
            "RUN_NAME": f"fabrica-{uuid4().hex[:12]}",
            "TOOL_IMAGE": image,
            "HOST_UID": str(os.getuid()),
            "HOST_GID": str(os.getgid()),
            "WORK_DIR": str(self._work_dir()),
            "WORK_READ_ONLY": "false" if task.writable else "true",
            "ENTRY_DIR": str(folder / "entrada"),
            "OUTPUT_DIR": str(folder / "saida"),
            "COMMAND_FILE": str(self._tool.resolve() / COMMAND),
            "SECRETS_DIR": str(secrets),
            "ALLOWLIST_FILE": str(allowlist),
            "DATABASE_DIR": str(self._service / "database"),
            "STATION": task.station,
        }
        compose = ["docker", "compose", "--file", str(WORKSHOP / "compose.yaml")]
        interactive = sys.stdin is not None and sys.stdin.isatty()
        command = [*compose, "run", "--rm", *([] if interactive else ["--no-TTY"]), "tool"]
        try:
            result = subprocess.run(
                command,
                env=environment,
                stdin=None if interactive else subprocess.DEVNULL,
                timeout=None if interactive else TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise LineStopped("A ferramenta passou de uma hora e foi interrompida.") from error
        finally:
            down = [*compose, "down", "--volumes", "--remove-orphans", "--timeout", "2"]
            subprocess.run(down, env=environment, capture_output=True, check=False)
        if result.returncode:
            raise LineStopped(f"A ferramenta terminou com erro {result.returncode}.")


def _build(image: str, folder: Path, *arguments: str) -> None:
    command = ["docker", "build", "--quiet", "--tag", image, *arguments, str(folder)]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode:
        raise LineStopped(f"A imagem {image} não foi criada:\n{result.stderr[-3000:]}")
