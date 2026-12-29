import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "moldes" / "src" / "avisos-sonar.sh"


def check(folder: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(SCRIPT), str(folder)], capture_output=True, text=True, check=False
    )


class SonarWarningsTest(unittest.TestCase):
    """The first case of each rule is a line that SonarQube Cloud reported in PR #7 or #8."""

    def check_file(self, name: str, content: str) -> int:
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / name).write_text(content + "\n", encoding="utf-8")
            return check(Path(folder)).returncode

    def test_reports(self) -> None:
        for name, line in (
            ("settings.py", '    "account_reset_password": f"{PUBLIC_URL}/recuperar-senha",'),
            ("settings.py", 'DB_PASSWORD = "abc"'),
            ("Dockerfile", "RUN chmod a+rwx . node_modules/.vite"),
            ("Dockerfile", "RUN chmod -R 777 /app"),
            ("Dockerfile", "RUN chmod o+w /app"),
            ("ci.yml", "pip install --quiet --only-binary :all: -r linha/requirements.txt"),
            ("rede.py", 'for address in ("1.1.1.1", "host.docker.internal"):'),
            ("api.py", "Path(sys.argv[1]).write_text(port)"),
            ("Dockerfile", "FROM python:3.13-slim"),
            ("playwright.config.ts", "  outputDir: '/tmp/results',"),
        ):
            with self.subTest(line=line):
                self.assertEqual(self.check_file(name, line), 1)

    def test_accepts(self) -> None:
        for name, line in (
            ("settings.py", '"account_reset_password": RECOVERY_URL,'),
            ("settings.py", 'EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")'),
            ("settings.py", '{"NAME": "password_validation.NumericPasswordValidator"},'),
            ("Dockerfile", "RUN chmod -R a+rX,go-w /opt/fabrica"),
            ("Dockerfile", "RUN chmod 755 /app"),
            ("Dockerfile", "FROM python:3.13-slim\nUSER 1000:1000"),
            ("api.py", 'HTTPServer(("127.0.0.1", 0), Handler)'),
            ("settings.py", 'VERSION = "1.2.3"'),
            ("vite.config.ts", "outDir: 'dist/tmp/'"),
            ("ci.yml", "pip install --require-hashes -r linha/requirements.txt"),
        ):
            with self.subTest(line=line):
                self.assertEqual(self.check_file(name, line), 0)

    def test_repository_is_clean(self) -> None:
        result = check(ROOT)
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
