"""Cross-check the diagnostic and the separate fixed-conversation gate."""

import runpy
import subprocess
import sys
from pathlib import Path

from support import CliCase

from retrieval_replay.checks import signals
from retrieval_replay.evidence import observation

SCRIPT = Path(__file__).resolve().parents[1] / "examples/turns.py"
lab = runpy.run_path(str(SCRIPT))


class Turns(CliCase):
    def generate(self, case, code, reason):
        root = self.root / case
        for action in (case, "replay"):
            result = subprocess.run(
                [sys.executable, "-B", SCRIPT, action, root],
                check=False,
                text=True,
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, code, result)
            self.assertIn(reason, result.stdout)
        return root

    def test_control_same_scores_conflict_drift_and_missing(self):
        for case, gate, reason, rank in (
            ("clean", 0, "both turns supported", 0),
            ("conflict", 1, "17, 26", 0),
            ("drift", 1, "east/fee to west/fee", 1),
            ("missing", 2, "unobserved", 2),
        ):
            root = self.generate(case, gate, reason)
            page = root / "diff.html"
            args = (
                "diff",
                root / "before.jsonl",
                root / "after.jsonl",
                "--plan",
                root / "plan.json",
            )
            out = self.run_cli(
                rank, ("PASS", "HOLD", "INCONCLUSIVE")[rank], *args, "--html", page
            )
            self.run_cli(rank, ("PASS", "HOLD", "INCONCLUSIVE")[rank], *args, "--plain")
            if case in ("clean", "conflict"):
                note = "top_score=1 mean_top3=1 slot_utilization=2/2 fallback_penalty=0"
                self.assertEqual(out.count(note), 2)
                self.assertEqual(page.read_text().count(note), 2)
            if case == "conflict":
                self.assertIn("notice-v2", page.read_text())
            self.assertNotIn("retired", page.read_text())

    def test_preindex_exclusive_day_and_approval_before_read(self):
        future = "2026-06-02"
        records = [
            ("old", True, "2026-05-31"),
            ("boundary", True, "2026-06-01"),
            ("denied", False, future),
            ("ambiguous", 1, future),
            ("missing", True, None),
            ("invalid", True, "2026-02-31"),
            ("active", True, future),
        ]
        opened = []
        preindex = lab["preindex"]
        self.assertEqual(preindex(records, opened.append, lab["DAY"]), {"active": None})
        self.assertEqual(opened, ["active"])
        with self.assertRaises(ValueError):
            preindex(records + [("active", False, future)], opened.append, lab["DAY"])
        self.assertEqual(opened, ["active"])

    def test_maximum_and_ordered_mean_are_separate(self):
        hits = list("abcd")
        final = [[i, n] for i, n in zip(hits, [1, 5, 3, 7], strict=True)]
        row = {
            "hits": hits,
            "stages": {"final": final},
            "score_scale": "lexical-v1",
            "fallback_penalty": 0.25,
        }

        def describe(r):
            return signals(observation(r, set(hits), 5, "test"), 5)

        self.assertEqual(
            describe(row),
            "scale=lexical-v1 top_score=7 mean_top3=3 slot_utilization=4/5 fallback_penalty=0.25",
        )
        for changed in (
            {"hits": hits[::-1]},
            {"score_scale": ""},
            {"fallback_penalty": True},
            {"fallback_penalty": -1},
        ):
            with self.assertRaises(ValueError):
                describe(row | changed)
        self.assertIn(
            "top_score=unavailable",
            describe({"hits": hits, "stages": {"final": final}}),
        )
        self.assertIn("slot_utilization=unavailable", describe({"hits": None}))
        self.assertIn(
            "slot_utilization=0/5 fallback_penalty=unavailable", describe({"hits": []})
        )

    def test_turn_order_is_evidence(self):
        rows, _ = lab["capture"]("clean")
        self.assertEqual(lab["gate"](rows[::-1])[0], 2)
        self.assertEqual(lab["gate"](rows[:1])[0], 2)
        rows[1]["context_ids"] = ["retired"]
        self.assertEqual(lab["gate"](rows)[0], 1)
