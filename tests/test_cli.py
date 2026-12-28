import itertools
import json
import socket
from pathlib import Path
from unittest.mock import patch

from support import CliCase

from retrieval_replay.checks import evaluate
from retrieval_replay.demo import fixture
from retrieval_replay.evidence import validate_pair


class Commands(CliCase):
    def test_protected_window(self):
        source = Path(__file__).resolve().parents[1] / "examples/window.json"
        pair = json.loads(source.read_text())
        self.replay(pair, 1, "lost top-5 evidence")
        self.run_cli(1, "rank 4 -> 6", "replay", self.path)
        del pair["plan"]["protect_k"]
        self.replay(pair, 0, "PASS | no new loss")
        for invalid in [True, 0, 7, "5", None]:
            pair["plan"]["protect_k"] = invalid
            self.replay(pair, 2, "protect_k must")
        pair["plan"]["protect_k"] = 5
        pair["after"]["window"]["hits"] = list("abcedf")
        self.replay(pair, 0, "PASS | no new loss")
        pair["before"]["window"]["hits"] = list("dabcef")
        self.replay(pair, 1, "HOLD |")
        pair["after"]["window"]["hits"] = None
        self.replay(pair, 2, "missing ranks")

    def test_short_output_retains_first_but_needs_review(self):
        pair = fixture("repaired")
        pair["after"]["badge"]["hits"] = ["badge-v2"]
        self.path.write_text(json.dumps(pair))
        self.run_cli(
            0, "REVIEW | candidates count 2, output count 1", "inspect", self.path
        )
        self.run_cli(0, "stages unobserved | cause unknown", "diagnose", self.path)
        self.path.write_text(json.dumps(fixture("broken")))
        self.run_cli(1, "inspect ranking and selection", "diagnose", self.path)
        self.path.write_text(json.dumps(fixture("missing")))
        output = self.run_cli(2, "missing ranks", "diagnose", self.path)
        self.assertNotIn("inspect ranking and selection", output)

    def replay(self, pair, code, reason):
        self.path.write_text(json.dumps(pair))
        for opts in ([], ["--plain"]):
            result = self.run_cli(code, reason, "replay", self.path, *opts)
            self.assertNotIn("DO_NOT_PRINT", result)

    def test_demo_and_replay(self):
        broken = self.run_cli(
            1, "HOLD | badge / lost top-1 evidence", "demo", "--export", self.path
        )
        self.assertIn("1/2 -> 1/2", broken)
        self.assertIn("need badge-v2 | rank 1 -> 2", broken)
        self.assertIn("GAIN fee", broken)
        self.assertEqual(
            json.loads(self.path.read_text())["report"]["lines"], broken.splitlines()
        )
        self.assertEqual(self.path.stat().st_mode & 0o077, 0)
        self.assertEqual(broken, self.run_cli(1, "HOLD |", "replay", self.path))
        self.run_cli(1, "badge lost first result", "replay", self.path, "--plain")
        self.run_cli(1, "candidates | badge-v2 (0.9)", "inspect", self.path)
        self.run_cli(1, "hits visitors, badge-v2", "diagnose", self.path)
        self.run_cli(0, "PASS | no new loss", "demo", "repaired")
        self.run_cli(
            2, "INCONCLUSIVE | missing ranks for after/badge", "demo", "missing"
        )
        self.run_cli(
            2, "choose a new export file", "demo", "repaired", "--export", self.path
        )
        self.assertEqual(broken, self.run_cli(1, "HOLD |", "replay", self.path))

    def test_version_change_and_forged_report(self):
        pair = fixture("repaired")
        pair["after"]["badge"]["hits"] = ["badge-v1", "badge-v2"]
        pair["report"] = {"exit": 0, "lines": ["PASS"]}
        self.replay(pair, 1, "HOLD | badge")
        self.run_cli(
            1, "badge-v1 -> badge-v1 | need badge-v2 | rank 1 -> 2", "replay", self.path
        )

    def test_completed_empty_missing_and_persistent_miss(self):
        pair = fixture("repaired")
        pair["before"]["badge"]["hits"] = ["visitors"]
        pair["after"]["badge"]["hits"] = []
        self.replay(pair, 1, "new false refusal")
        pair["before"]["badge"]["hits"] = []
        self.replay(pair, 0, "PASS | no new loss")
        pair["after"]["badge"] = None
        self.replay(pair, 2, "missing ranks for after/badge")
        del pair["after"]["badge"]
        self.replay(pair, 2, "after: wrong fields")

    def test_correct_refusal(self):
        pair = fixture("broken")
        pair["plan"]["questions"][0]["valid"] = {"before": [], "after": []}
        pair["before"]["badge"]["hits"] = []
        self.replay(pair, 1, "lost correct refusal")

    def test_bad_evidence(self):
        for row, reason in [
            ({"hits": ["visitors", "visitors"]}, "duplicate ID"),
            ({"hits": "DO_NOT_PRINT"}, "invalid IDs"),
            ({"hits": [], "stages": {"a": [["deposit", True]]}}, "invalid score"),
            (
                {"hits": [], "stages": {"a": [["deposit", float("inf")]]}},
                "invalid score",
            ),
            (
                {"hits": [], "stages": {"a": [["deposit", 2], ["deposit", 1]]}},
                "duplicate ID",
            ),
            ({"stages": {}}, "expected hits"),
        ]:
            with self.subTest(row=row):
                pair = fixture("repaired")
                pair["after"]["badge"] = row
                self.replay(pair, 2, reason)
        self.path.write_text('{"plan": {}, "plan": "DO_NOT_PRINT"}')
        self.run_cli(2, "duplicate JSON field", "replay", self.path)

    def test_plan_problems(self):
        pair = fixture("broken")
        pair["plan"]["k"] = True
        self.replay(pair, 2, "k must be an integer")
        pair["plan"]["k"] = 2
        pair["plan"]["questions"][0]["valid"]["after"] = ["DO_NOT_PRINT"]
        self.replay(pair, 2, "required IDs outside plan scope")
        pair = fixture("broken")
        pair["plan"]["questions"].append(pair["plan"]["questions"][0])
        self.replay(pair, 2, "duplicate ID")

    def test_side_specific_scope_at_every_stage(self):
        for hit in ("unknown", "lower", "stage"):
            pair = fixture("repaired")
            pair["plan"]["allowed"]["after"] = [
                "badge-v2",
                "visitors",
                "deposit",
                "lockers",
            ]
            row = pair["after"]["badge"]
            if hit == "stage":
                row["stages"]["candidates"].append(["DO_NOT_PRINT", 0])
            elif hit == "lower":
                row["hits"][1] = "badge-v1"
            else:
                row["hits"][0] = "DO_NOT_PRINT"
            self.replay(pair, 1, "HOLD | after/badge: source outside allowlist")

    def test_checklist_parity_and_offline(self):
        values = [None, [], ["visitors"], ["badge-v1"], ["badge-v2"]]
        with patch.object(
            socket.socket, "connect", side_effect=AssertionError("network")
        ):
            for a, b, answerable in itertools.product(values, values, (True, False)):
                pair = fixture("repaired")
                if not answerable:
                    pair["plan"]["questions"][0]["valid"] = {"before": [], "after": []}
                pair["before"]["badge"]["hits"] = a
                pair["after"]["badge"]["hits"] = b
                validate_pair(pair)
                self.assertEqual(
                    evaluate(pair)[0], evaluate(pair, plain=True)[0], (a, b, answerable)
                )
