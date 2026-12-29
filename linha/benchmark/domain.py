"""Decides whether an instruction for agents earns its place. No I/O."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from math import comb

RULE = re.compile(r"^- .*(?:\n  .*)*", re.MULTILINE)
# Above this, the difference may well be luck.
MAX_CHANCE = 0.05


class Decision(StrEnum):
    KEEP = "MANTER: melhora comprovada."
    REMOVE = "RETIRAR: sem melhora comprovada."
    UNKNOWN = "INCONCLUSIVO: nada passou. Confira a ferramenta e a fatia."


@dataclass(frozen=True)
class Outcome:
    passed: bool
    tokens: int | None = None


@dataclass(frozen=True)
class Verdict:
    decision: Decision
    passed_with: int
    passed_without: int
    chance: float


def rules_of(template: str) -> list[str]:
    """Each item of the list is one instruction, with its continuation lines."""
    return [match.group() for match in RULE.finditer(template)]


def without_rule(instructions: str, rule: str) -> str:
    if instructions.count(rule) != 1:
        raise ValueError("a instrução precisa aparecer exatamente uma vez")
    return instructions.replace(f"{rule}\n", "")


def chance_of(passed_with: int, passed_without: int, times: int) -> float:
    """Fisher's exact test, one-sided: luck alone giving a result at least this good."""
    passed = passed_with + passed_without
    ways = sum(
        comb(times, k) * comb(times, passed - k)
        for k in range(passed_with, min(times, passed) + 1)
        if passed - k <= times
    )
    return ways / comb(2 * times, passed)


def judge(with_rule: Sequence[Outcome], without: Sequence[Outcome]) -> Verdict:
    if len(with_rule) != len(without):
        raise ValueError("os dois lados precisam do mesmo número de execuções")
    better, worse = (sum(o.passed for o in side) for side in (with_rule, without))
    chance = chance_of(better, worse, len(without))
    decision = Decision.KEEP if chance <= MAX_CHANCE else Decision.REMOVE
    if not better and not worse:
        decision = Decision.UNKNOWN
    return Verdict(decision, better, worse, chance)


def average_tokens(outcomes: Sequence[Outcome]) -> int | None:
    """Unknown when any run did not say how much it used."""
    known = [o.tokens for o in outcomes if o.tokens is not None]
    return round(sum(known) / len(known)) if known and len(known) == len(outcomes) else None
