"""State and measurements in plain files, so that an interruption loses nothing."""

import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from linha.assembly.adapters.workspace import GitWorkspace, git
from linha.assembly.application import LineStopped
from linha.assembly.domain import Slice

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"


class FileState:
    def __init__(self, folder: Path) -> None:
        self._state = folder / "estado.json"
        self._log = folder / "registro.jsonl"

    def load(self) -> dict[str, Any]:
        return json.loads(self._state.read_text(encoding="utf-8")) if self._state.exists() else {}

    def save(self, state: dict[str, Any]) -> None:
        self._state.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._state.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, self._state)

    def record(self, station: str, slice_id: str | None, cost: float, result: str) -> None:
        self._log.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "quando": datetime.now(UTC).isoformat(timespec="seconds"),
            "estacao": station,
            "fatia": slice_id,
            "custo_usd": cost,
            "resultado": result,
        }
        with self._log.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def entries(self) -> list[dict[str, Any]]:
        if not self._log.exists():
            return []
        return [json.loads(line) for line in self._log.read_text(encoding="utf-8").splitlines()]

    def spent(self, slice_id: str | None = None) -> float:
        entries = self.entries()
        return sum(e["custo_usd"] for e in entries if slice_id in (None, e["fatia"]))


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
        result = subprocess.run(command, input=body, capture_output=True, text=True)
        if result.returncode:
            raise LineStopped(f"A branch foi enviada, mas o PR não abriu: {result.stderr.strip()}")
        return result.stdout.strip().splitlines()[-1]


def render(name: str, **values: Any) -> str:
    """Fill {{name}} in a prompt. Structured values become JSON."""
    text = (PROMPTS / f"{name}.md").read_text(encoding="utf-8")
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
