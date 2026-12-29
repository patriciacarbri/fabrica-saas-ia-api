import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from linha.secret_store import Refused, main, store

SCRIPT = Path(__file__).resolve().parents[2] / "moldes" / "src" / "segredos.sh"
VALUE = "valor-de-teste-com-tamanho"


class SecretStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_only_the_owner_reads_it(self) -> None:
        for value in (VALUE, f"{VALUE}-novo"):
            file = store(self.folder, "token", f"{value}\n")
            self.assertEqual(file.read_text(), value)
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(file.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual([f.name for f in file.parent.iterdir()], ["token"])

    def test_refuses_repository_bad_name_and_short_value(self) -> None:
        for name, value in (("../fora", VALUE), ("Token", VALUE), ("token", "curto")):
            with self.subTest(name=name), self.assertRaises(Refused):
                store(self.folder, name, value)
        (self.folder / ".git").mkdir()
        inside = self.folder / "a" / "b"
        inside.mkdir(parents=True)
        with self.assertRaisesRegex(Refused, "repositório Git"):
            store(inside, "token", VALUE)

    def test_never_prints_the_value(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.folder), "token", "--gerar"]), 0)
        value = (self.folder / "segredos" / "token").read_text()
        self.assertGreater(len(value), 50)
        self.assertNotIn(value, output.getvalue())


@unittest.skipUnless(shutil.which("docker"), "a busca usa Docker; no CI, roda no job molde")
class SecretScanTest(unittest.TestCase):
    """Plants fake secrets, built at run time so that this file has none."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.git("init", "-q")

    def git(self, *arguments: str) -> None:
        identity = ["-c", "user.name=Teste", "-c", "user.email=teste@example.com"]
        subprocess.run(["git", "-C", str(self.folder), *identity, *arguments], check=True)

    def scan(self, *options: str) -> subprocess.CompletedProcess[str]:
        command = ["sh", str(SCRIPT), *options, str(self.folder)]
        return subprocess.run(command, capture_output=True, text=True, check=False)

    def test_finds_staged_silenced_and_historical_secrets(self) -> None:
        token = "ghp_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zA5"
        file = self.folder / "a.py"
        file.write_text("x = 1\n")
        self.git("add", ".")
        self.assertEqual(self.scan("--preparado").returncode, 0)
        file.write_text(f'x = "{token}"  # gitleaks' + ":allow\n")
        self.git("add", ".")
        staged = self.scan("--preparado")
        self.assertEqual(staged.returncode, 1)
        self.assertNotIn(token, staged.stdout + staged.stderr)
        self.git("commit", "-qm", "a")
        file.write_text("x = 1\n")
        self.git("commit", "-qam", "b")
        result = self.scan()
        self.assertEqual(result.returncode, 1)
        self.assertIn("histórico", result.stdout)

    def test_refuses_files_that_hold_secrets(self) -> None:
        (self.folder / ".env.producao").write_text("A=1\n")
        self.git("add", ".")
        self.assertIn(".env.producao", self.scan("--preparado").stdout)


if __name__ == "__main__":
    unittest.main()
