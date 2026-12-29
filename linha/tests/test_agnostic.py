"""The factory sets the standard, and any tool conforms to it. So it cannot name one."""

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FACTORY = ("linha", "oficina", "moldes", "pedidos", "painel")
IGNORED = {"package-lock.json", "uv.lock", Path(__file__).name}
TOOLS = re.compile(
    r"claude|anthropic|openai|chatgpt|\bgpt|gemini|copilot|codex|\bllama|mistral|squad"
    r"|sonnet|\bopus\b|haiku|\bllm\b|api_key",
    re.IGNORECASE,
)
# The gatekeeper's tests prove that configuration files of a tool are refused.
ACCEPTED = ('".claude/settings.json"', '"CLAUDE.md"')


def mentions(text: str) -> list[str]:
    for accepted in ACCEPTED:
        text = text.replace(accepted, "")
    return TOOLS.findall(text)


class AgnosticTest(unittest.TestCase):
    def test_factory_does_not_name_a_tool_or_vendor(self) -> None:
        command = ["git", "-c", f"safe.directory={ROOT}", "-C", str(ROOT), "ls-files", "-z"]
        command += ["--cached", "--others", "--exclude-standard", "--", *FACTORY]
        listed = subprocess.run(command, capture_output=True, text=True, check=True).stdout
        paths = [ROOT / name for name in listed.split("\0") if name]
        self.assertGreater(len(paths), 50)
        for path in paths:
            if path.name in IGNORED or not path.is_file():
                continue
            with self.subTest(path=path.relative_to(ROOT)):
                found = mentions(path.read_text(encoding="utf-8")) + mentions(path.name)
                self.assertEqual(found, [])

    def test_detects_a_mention(self) -> None:
        for text in ("data-squad:qa-engineer", "ANTHROPIC_API_KEY", "teto de gasto com LLM"):
            with self.subTest(text=text):
                self.assertTrue(mentions(text))


if __name__ == "__main__":
    unittest.main()
