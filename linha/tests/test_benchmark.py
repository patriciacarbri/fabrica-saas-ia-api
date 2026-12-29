import tempfile
import unittest
from pathlib import Path

from linha.assembly.adapters.files import TASKS, TaskFolders
from linha.assembly.application import LineStopped, Task
from linha.assembly.domain import Station
from linha.benchmark.domain import (
    Decision,
    Outcome,
    average_tokens,
    chance_of,
    judge,
    rules_of,
    without_rule,
)


def outcomes(passed: int, total: int) -> list[Outcome]:
    return [Outcome(number < passed) for number in range(total)]


class JudgeTest(unittest.TestCase):
    def test_keeps_only_what_is_clearly_better(self) -> None:
        keep, remove, unknown = Decision.KEEP, Decision.REMOVE, Decision.UNKNOWN
        for better, worse, decision in ((5, 0, keep), (5, 1, keep), (5, 2, remove), (5, 5, remove),
                                        (0, 5, remove), (0, 1, remove), (1, 0, remove),
                                        (0, 0, unknown)):  # fmt: skip
            with self.subTest(better=better, worse=worse):
                verdict = judge(outcomes(better, 5), outcomes(worse, 5))
                self.assertEqual(verdict.decision, decision)
                self.assertEqual((verdict.passed_with, verdict.passed_without), (better, worse))

    def test_chance_matches_the_exact_values(self) -> None:
        self.assertAlmostEqual(chance_of(5, 0, 5), 1 / 252)
        self.assertAlmostEqual(chance_of(5, 1, 5), 5 / 210)
        self.assertAlmostEqual(chance_of(4, 1, 5), 26 / 252)
        self.assertEqual(chance_of(0, 5, 5), 1)

    def test_the_limit_itself_is_enough(self) -> None:
        verdict = judge(outcomes(3, 3), outcomes(0, 3))
        self.assertEqual((verdict.decision, verdict.chance), (Decision.KEEP, 0.05))

    def test_sides_must_have_the_same_size(self) -> None:
        with self.assertRaisesRegex(ValueError, "^os dois lados precisam do mesmo número"):
            judge(outcomes(1, 2), outcomes(1, 3))

    def test_tokens_are_unknown_when_any_run_did_not_say(self) -> None:
        self.assertEqual(average_tokens([Outcome(True, 10), Outcome(False, 21)]), 16)
        self.assertIsNone(average_tokens([Outcome(True, 10), Outcome(True)]))
        self.assertIsNone(average_tokens([]))


class RulesTest(unittest.TestCase):
    def test_finds_each_instruction_with_its_continuation(self) -> None:
        text = "Faça.\n\n- um\n  continua\n- dois\n\nFim: {{x}}\n"
        self.assertEqual(rules_of(text), ["- um\n  continua", "- dois"])
        self.assertEqual(without_rule(text, "- um\n  continua"), "Faça.\n\n- dois\n\nFim: {{x}}\n")
        for wrong in ("- três", "- "):
            with self.assertRaisesRegex(ValueError, "^a instrução .* exatamente uma vez$"):
                without_rule(text, wrong)

    def test_every_real_instruction_can_be_removed(self) -> None:
        text = (TASKS / "construir.md").read_text(encoding="utf-8")
        rules = rules_of(text)
        self.assertGreater(len(rules), 5)
        for rule in rules:
            self.assertNotIn("{{", rule)
            self.assertNotIn(rule, without_rule(text, rule))


class TokensTest(unittest.TestCase):
    def test_reads_what_the_tool_declared_and_nothing_else(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            tasks, task = TaskFolders(lambda: Path(folder)), Task(Station.BUILD, 1, "")
            tasks.open(task)
            self.assertIsNone(tasks.tokens(task))
            path = tasks.folder(task) / "saida" / "consumo.json"
            path.write_text('{"tokens": 1200}')
            self.assertEqual(tasks.tokens(task), 1200)
            for wrong in ("x", "[]", "{}", '{"tokens": -1}', '{"tokens": true}', '{"tokens": "9"}'):
                path.write_text(wrong)
                with self.subTest(wrong=wrong), self.assertRaisesRegex(LineStopped, "consumo"):
                    tasks.tokens(task)


if __name__ == "__main__":
    unittest.main()
