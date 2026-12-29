"""Git side of the gatekeeper. Runs outside the container, with Patricia's permissions.

The agent works on a copy. Its folder is untrusted: git would execute programs named in the
configuration of a repository it controls, so git never runs there. Only plain files are
copied back into a clean clone, which is where branches and commits are made.
"""

import hashlib
import shutil
import stat
import subprocess
from pathlib import Path

from linha.assembly.application import LineStopped
from linha.assembly.domain import TESTS, Change, ChangeKind, matches

MAX_FILE_BYTES = 1_000_000
IGNORED = {".git", "node_modules", "__pycache__", "dist", ".venv"}


def git(folder: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(folder), "-c", "core.quotePath=false", *arguments],
        capture_output=True,
        check=False,
    )
    if result.returncode:
        reason = result.stderr.decode(errors="replace").strip()
        raise LineStopped(f"git {arguments[0]} falhou: {reason}")
    # Decoded here because text mode would turn every carriage return into a line break.
    return result.stdout.decode()


class GitWorkspace:
    def __init__(self, service: Path, runs: Path) -> None:
        self._service = service
        self._runs = runs
        self.clone = runs
        self.agent_dir = runs

    def open(self, name: str) -> None:
        """Create the clone and the agent's copy, or reuse those of an interrupted run."""
        folder = self._runs / name
        self.clone, self.agent_dir = folder / "clone", folder / "trabalho"
        if (folder / "pronto").exists():
            return
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        git(self._service, "clone", "--quiet", "--branch", "main", self._source(), str(self.clone))
        git(self.clone, "switch", "--quiet", "--create", self.branch)
        shutil.copytree(self.clone, self.agent_dir, ignore=shutil.ignore_patterns(".git"))
        (folder / "pronto").touch()

    def _source(self) -> str:
        """GitHub when it exists, because that is where the merged slices are."""
        if "origin" in git(self._service, "remote").split():
            return git(self._service, "remote", "get-url", "origin").strip()
        return str(self._service)

    def discard(self) -> None:
        shutil.rmtree(self.clone.parent)

    @property
    def branch(self) -> str:
        return f"fatia/{self.clone.parent.name}"

    def collect(self) -> list[Change]:
        """Replace the clone's files with the agent's and list what differs from the last commit."""
        files = self._safe_files()
        for tracked in git(self.clone, "ls-files", "-z").split("\0"):
            if tracked and Path(tracked) not in files:
                (self.clone / tracked).unlink(missing_ok=True)
        for relative in files:
            target = self.clone / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.agent_dir / relative, target)
            target.chmod(0o755 if (self.agent_dir / relative).stat().st_mode & 0o100 else 0o644)
        # Forced, so that a file hidden by .gitignore is inspected like any other.
        git(self.clone, "add", "--all", "--force", ".")
        return self._changes()

    def _safe_files(self) -> set[Path]:
        files = set()
        for folder, folders, names in self.agent_dir.walk():
            folders[:] = [name for name in folders if name not in IGNORED]
            for name in [*names, *folders]:
                path = folder / name
                mode = path.lstat().st_mode
                relative = path.relative_to(self.agent_dir)
                if stat.S_ISDIR(mode):
                    continue
                # A link could make this program read or publish files from outside the folder.
                if not stat.S_ISREG(mode):
                    raise LineStopped(f"O agente criou um link ou arquivo especial: {relative}")
                if path.stat().st_size > MAX_FILE_BYTES:
                    raise LineStopped(f"O agente criou um arquivo grande demais: {relative}")
                if name not in IGNORED and not name.endswith(".pyc"):
                    files.add(relative)
        return files

    def _changes(self) -> list[Change]:
        kinds = {"A": ChangeKind.ADDED, "D": ChangeKind.DELETED}
        fields = git(self.clone, "diff", "--cached", "--no-renames", "--name-status", "-z").split(
            "\0"
        )
        changes = []
        for status, path in zip(fields[::2], fields[1::2], strict=False):
            diff = git(self.clone, "diff", "--cached", "--unified=0", "--", f":(literal){path}")
            _, _, body = diff.partition("\n@@ ")
            # Not splitlines(): what follows an unusual line break would lose its sign and vanish.
            _, *lines = body.split("\n")  # The first line is the rest of the header.
            added, removed = (
                "\n".join(line[1:] for line in lines if line.startswith(sign)) for sign in "+-"
            )
            changes.append(Change(path, kinds.get(status, ChangeKind.MODIFIED), added, removed))
        return changes

    def added_tests(self) -> list[str]:
        return [
            c.added_text
            for c in self._changes()
            if c.kind is ChangeKind.ADDED and matches(c.path, TESTS)
        ]

    def fingerprint(self, paths: tuple[str, ...]) -> str:
        literal = [f":(literal){path}" for path in paths]
        diff = git(self.clone, "diff", "--cached", "--binary", "--no-renames", "--", *literal)
        return hashlib.sha256(diff.encode()).hexdigest()

    def seal(self) -> str:
        """Identify the exact content of the work folder, committed or not."""
        digest = hashlib.sha256()
        for relative in sorted(self._safe_files()):
            content = (self.agent_dir / relative).read_bytes()
            digest.update(f"{relative}\0{len(content)}\0".encode())
            digest.update(content)
        return digest.hexdigest()

    def commit(self, message: str) -> None:
        git(self.clone, "commit", "--quiet", "--no-verify", "--message", message)

    def diff(self) -> str:
        return git(self.clone, "diff", "--cached", "--no-ext-diff", "--no-renames")
