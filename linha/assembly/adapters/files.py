"""State and measurements in plain files, so that an interruption loses nothing."""

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from linha.assembly.adapters.workspace import GitWorkspace, git
from linha.assembly.application import LineStopped, Task
from linha.assembly.domain import Approval, Presented, Progress, Run, Slice, Station
from linha.intake.adapters import JsonSchemaChecker

TASKS = Path(__file__).resolve().parents[1] / "tarefas"
MAX_ANSWER_BYTES = 1_000_000
ANSWER, CONSUMPTION = "resposta.json", "consumo.json"


class FileState:
    def __init__(self, folder: Path) -> None:
        self._state = folder / "estado.json"
        self._log = folder / "registro.jsonl"

    def load(self) -> Run | None:
        if not self._state.exists():
            return None
        try:
            return _read_run(json.loads(self._state.read_text(encoding="utf-8")))
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            raise LineStopped(f"Estado ilegível em {self._state}: {error!r}") from error

    def save(self, run: Run) -> None:
        self._state.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._state.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(asdict(run), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporary, self._state)

    def record(
        self, station: str, slice_id: str | None, result: str, tokens: int | None = None
    ) -> None:
        self._log.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "quando": datetime.now(UTC).isoformat(timespec="seconds"),
            "estacao": station,
            "fatia": slice_id,
            "resultado": result,
            "tokens": tokens,
        }
        with self._log.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def entries(self) -> list[dict[str, Any]]:
        if not self._log.exists():
            return []
        return [json.loads(line) for line in self._log.read_text(encoding="utf-8").splitlines()]


def _read_run(content: dict[str, Any]) -> Run:
    slices = {id_: _read_progress(progress) for id_, progress in content["slices"].items()}
    return Run(content["plan"], content["approved"], slices)


def _read_progress(content: dict[str, Any]) -> Progress:
    presented = content["presented"]
    approvals = {key: Approval(**approval) for key, approval in content["approvals"].items()}
    typed: dict[str, Any] = {
        "station": Station(content["station"]),
        "presented": Presented(**presented) if presented else None,
        "approvals": approvals,
    }
    return Progress(**content | typed)


class TaskFolders:
    """What a tool receives and returns. The format is the same for every tool, or person."""

    def __init__(self, root: Callable[[], Path]) -> None:
        self._root = root

    def folder(self, task: Task) -> Path:
        return self._root() / "tarefas" / f"{task.station}-{task.attempt}"

    def open(self, task: Task) -> None:
        entry, output = self.folder(task) / "entrada", self.folder(task) / "saida"
        entry.mkdir(parents=True, exist_ok=True)
        output.mkdir(exist_ok=True)
        (entry / "TAREFA.md").write_text(task.instructions, encoding="utf-8")
        if task.schema:
            shutil.copyfile(TASKS / f"{task.schema}.json", entry / "esquema.json")

    def answer(self, task: Task) -> dict[str, Any]:
        text = self._read(self._path(task))
        if text is None:
            raise LineStopped(f"Falta a resposta da tarefa em {self._path(task)}")
        try:
            content = json.loads(text)
        except (ValueError, RecursionError) as error:
            raise LineStopped(f"A resposta não é um JSON válido: {error}") from error
        violations = JsonSchemaChecker(TASKS / f"{task.schema}.json").check(content)
        if violations:
            lines = [f"{v.path or 'resposta'}: {v.message}" for v in violations]
            raise LineStopped("A resposta está fora do padrão:\n- " + "\n- ".join(lines))
        return dict(content)

    def seal(self, task: Task) -> str:
        return self._read(self._path(task)) or "" if task.schema else ""

    def tokens(self, task: Task) -> int | None:
        """What the tool says it used. Optional, and only a measurement: nothing trusts it."""
        text = self._read(self._path(task, CONSUMPTION))
        if text is None:
            return None
        try:
            value = json.loads(text)["tokens"]
        except (ValueError, KeyError, TypeError, RecursionError):
            value = None
        if type(value) is not int or value < 0:
            raise LineStopped(f'{CONSUMPTION} precisa ser {{"tokens": <número inteiro>}}.')
        return value

    def close(self, task: Task) -> None:
        shutil.rmtree(self.folder(task), ignore_errors=True)

    def _path(self, task: Task, name: str = ANSWER) -> Path:
        return self.folder(task) / "saida" / name

    @staticmethod
    def _read(path: Path) -> str | None:
        # A link could make the line read a file from outside the folder.
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise LineStopped("A resposta precisa ser um arquivo comum.")
        if not path.exists():
            return None
        if path.stat().st_size > MAX_ANSWER_BYTES:
            raise LineStopped("A resposta é grande demais.")
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            raise LineStopped("A resposta não está em UTF-8.") from error


class GitHubDelivery:
    def __init__(self, service: Path, workspace: GitWorkspace) -> None:
        self._service = service
        self._workspace = workspace

    def open_pull_request(self, item: Slice, body: str) -> str:
        clone, branch = self._workspace.clone, self._workspace.branch
        remote = git(self._service, "remote", "get-url", "origin").strip()
        # Explicit destination: this program never pushes to main.
        git(clone, "push", "--quiet", remote, f"HEAD:refs/heads/{branch}")
        command = ["gh", "pr", "create", "--repo", remote, "--base", "main", "--head", branch]
        command += ["--title", f"feat: {item.title}", "--body-file", "-"]
        result = subprocess.run(command, input=body, capture_output=True, text=True, check=False)
        if result.returncode:
            raise LineStopped(f"A branch foi enviada, mas o PR não abriu: {result.stderr.strip()}")
        return result.stdout.strip().splitlines()[-1]


def render(name: str, **values: Any) -> str:
    """Fill {{name}} in a text. Structured values become JSON."""
    text = (TASKS / f"{name}.md").read_text(encoding="utf-8")
    for key, value in values.items():
        content = value if isinstance(value, str) else None
        if name == "pr" and key == "criterios":
            content = "\n".join(f"- **{id_}:** {criterion}" for id_, criterion in value.items())
        elif name == "pr" and key == "fatia":
            text = text.replace("{{roteiro}}", value["roteiro_de_teste"])
            content = value["objetivo"]
        elif content is None:
            content = json.dumps(value, ensure_ascii=False, indent=2)
        text = text.replace(f"{{{{{key}}}}}", content)
    return text
