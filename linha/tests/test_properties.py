"""Rules that must hold for any input, not only for the examples someone thought of."""

import unittest

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from linha.assembly.domain import (
    SENSITIVE,
    WRITABLE,
    Change,
    ChangeKind,
    criteria_of,
    find_plan_problems,
    host_problems,
    inspect_changes,
    inspect_test_station,
    review_problems,
)

# The mutation tool runs each class again in the same process. No test here keeps state.
settings.register_profile(
    "linha",
    suppress_health_check=[HealthCheck.differing_executors],
    derandomize=True,  # The same code always gets the same verdict.
    database=None,
)
settings.load_profile("linha")

KINDS = st.sampled_from(ChangeKind)
WORD = st.from_regex(r"[a-z][a-z0-9_]{0,12}", fullmatch=True)
FOLDERS = ("backend/src/", "backend/tests/", "frontend/src/", "docs/", ".github/", "database/", "")
PATHS = st.builds(
    lambda folder, name, suffix: f"{folder}{name}{suffix}",
    st.sampled_from(FOLDERS),
    WORD,
    st.sampled_from([".py", ".tsx", ".md", ".sh", ".yml", ".pem", ".pth", ""]),
)
CHANGES = st.builds(Change, PATHS, KINDS, st.text(), st.text())
IDS = st.lists(st.sampled_from([f"F1-C{n}" for n in range(1, 8)]), max_size=10)


class GatekeeperPropertiesTest(unittest.TestCase):
    @given(st.text(min_size=1), KINDS, st.text())
    def test_only_the_list_of_writable_places_is_accepted(
        self, path: str, kind: ChangeKind, text: str
    ) -> None:
        roots = tuple(pattern.removesuffix("*") for pattern in WRITABLE)
        if not path.startswith(roots):
            self.assertTrue(inspect_changes([Change(path, kind, text)]).refusals)

    @given(st.lists(CHANGES, max_size=6), CHANGES)
    def test_one_more_change_never_hides_a_problem(
        self, changes: list[Change], extra: Change
    ) -> None:
        before, after = inspect_changes(changes), inspect_changes([*changes, extra])
        self.assertLessEqual(set(before.refusals), set(after.refusals))
        self.assertLessEqual(set(before.approvals), set(after.approvals))

    @given(st.lists(CHANGES, max_size=6))
    def test_a_sensitive_slice_always_asks_for_the_whole_approval(
        self, changes: list[Change]
    ) -> None:
        result = inspect_changes(changes, sensitive_slice=True)
        self.assertTrue(result.approvals)
        self.assertEqual(result.approval_paths, ())

    @given(st.sampled_from(sorted(SENSITIVE)), WORD, KINDS, st.text())
    def test_sensitive_files_never_pass_alone(
        self, pattern: str, name: str, kind: ChangeKind, text: str
    ) -> None:
        change = Change(pattern.replace("*", f"{name}.py"), kind, text, "x")
        result = inspect_changes([change])
        self.assertTrue(result.refusals or result.approvals)

    @given(st.text(), st.text(), st.sampled_from("\u200b\u202e\u2066\x00\x1b\r\ufeff"))
    def test_hidden_characters_are_refused_anywhere(
        self, before: str, after: str, hidden: str
    ) -> None:
        change = Change("backend/src/tasks/api.py", ChangeKind.ADDED, before + hidden + after)
        self.assertTrue(inspect_changes([change]).refusals)

    @given(PATHS, st.text())
    def test_test_station_never_accepts_an_existing_file(self, path: str, text: str) -> None:
        for kind in (ChangeKind.MODIFIED, ChangeKind.DELETED):
            self.assertTrue(inspect_test_station([Change(path, kind, text)]))


class ReviewAndPlanPropertiesTest(unittest.TestCase):
    @given(IDS, IDS)
    def test_review_is_complete_only_with_each_item_once(
        self, items: list[str], given_: list[str]
    ) -> None:
        items = sorted(set(items))
        problems = review_problems(items, [{"id": id_} for id_ in given_])
        self.assertEqual(problems == [], sorted(given_) == items)

    @given(st.integers(1, 7), IDS)
    def test_plan_is_accepted_only_with_each_criterion_once(
        self, total: int, assigned: list[str]
    ) -> None:
        item = {"dado": "a", "quando": "b", "entao": "c"}
        criteria = [item | {"id": f"C{number}"} for number in range(1, total + 1)]
        feature = {"id": "F1", "criterios_de_aceite": criteria, "casos_de_erro": []}
        order = {"funcionalidades": [feature]}
        slice_ = {"id": "S1", "titulo": "t", "criterios": assigned, "sensivel": False}
        accepted = find_plan_problems({"fatias": [slice_]}, order) == []
        self.assertEqual(accepted, sorted(assigned) == sorted(criteria_of(order)))


class NetworkPropertiesTest(unittest.TestCase):
    @given(st.ip_addresses().map(str) | st.text().map(lambda text: f"*{text}"))
    def test_addresses_and_wildcards_are_refused(self, host: str) -> None:
        self.assertTrue(host_problems([host]))

    @given(st.lists(WORD.map(lambda word: word.replace("_", "a")), max_size=3))
    def test_no_name_under_a_forbidden_host_is_accepted(self, labels: list[str]) -> None:
        self.assertTrue(host_problems([".".join([*labels, "github.com"])]))


if __name__ == "__main__":
    unittest.main()
