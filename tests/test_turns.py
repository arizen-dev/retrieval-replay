"""Cross-check the diagnostic and the separate fixed-conversation gate."""

import json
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
            if action != "replay":
                self.assertIn(
                    "opened 4/6 bodies | denied reads 0 | expiry-day reads 0",
                    result.stdout,
                )
            else:
                self.assertNotIn("Pre-index", result.stdout)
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
                gate, ("PASS", "HOLD", "INCONCLUSIVE")[gate], *args, "--html", page
            )
            self.run_cli(gate, ("PASS", "HOLD", "INCONCLUSIVE")[gate], *args, "--plain")
            if case in ("clean", "conflict"):
                note = "top_score=1 mean_top3=1 slot_utilization=2/2 fallback_penalty=0"
                self.assertEqual(out.count(note), 2)
                self.assertEqual(page.read_text().count(note), 2)
            verdicts = ("PASS", "HOLD", "INCONCLUSIVE")
            marker = {
                "clean": "false",
                "drift": "false",
                "conflict": "true",
                "missing": "unavailable",
            }[case]
            for view in (out, page.read_text()):
                self.assertIn(f"Rank protection {verdicts[rank]}", view)
                self.assertIn(f"Typed evidence {verdicts[gate]}", view)
                self.assertIn(f"conflicting_passages={marker}", view)
                self.assertIn(reason, view)
            if case == "conflict":
                html = page.read_text()
                self.assertIn("notice-v2", html)
                headline = html.split("<h1", 1)[1].split("</h1>", 1)[0]
                self.assertIn("Rank protection PASS", headline)
                self.assertIn("Typed evidence HOLD", headline)
                self.assertIn('href="#row-2"', html)
                self.assertIn('id="row-2"', html)
            self.assertNotIn("retired", page.read_text())

    def test_recovery_replaces_the_disputed_edition_only(self):
        broken = self.generate("conflict", 1, "17, 26")
        fixed = self.generate("recovered", 0, "both turns supported")
        self.assertEqual(
            (broken / "before.jsonl").read_bytes(),
            (fixed / "before.jsonl").read_bytes(),
        )
        self.assertEqual(
            (broken / "plan.json").read_text().replace("notice-v2", "notice-v3"),
            (fixed / "plan.json").read_text(),
        )
        first, second = map(
            json.loads, (fixed / "after.jsonl").read_text().splitlines()
        )
        self.assertEqual(
            first, json.loads((broken / "after.jsonl").read_text().splitlines()[0])
        )
        self.assertEqual(second["context_ids"], ["fee", "notice-v3"])
        self.assertIs(second["conflicting_passages"], False)
        self.run_cli(
            0,
            "Typed evidence PASS",
            "diff",
            fixed / "before.jsonl",
            fixed / "after.jsonl",
            "--plan",
            fixed / "plan.json",
        )

    def test_stale_marker_does_not_clear_conflicting_editions(self):
        root = self.generate("conflict", 1, "17, 26")
        after = root / "after.jsonl"
        rows = [json.loads(line) for line in after.read_text().splitlines()]
        rows[1]["conflicting_passages"] = False
        after.write_text("".join(json.dumps(row) + "\n" for row in rows))
        page = root / "stale.html"
        out = self.run_cli(
            1,
            "Rank protection PASS",
            "diff",
            root / "before.jsonl",
            after,
            "--plan",
            root / "plan.json",
            "--html",
            page,
        )
        for view in (out, page.read_text()):
            self.assertIn("Typed evidence HOLD", view)
            self.assertIn("17, 26", view)
            self.assertIn("flag disagrees", view)
        self.assertEqual(lab["gate"](rows)[0], 1)

    def test_absent_and_malformed_flags(self):
        root = self.generate("clean", 0, "both turns supported")
        after = root / "after.jsonl"
        rows = [json.loads(line) for line in after.read_text().splitlines()]
        del rows[1]["conflicting_passages"]
        args = ("diff", root / "before.jsonl", after, "--plan", root / "plan.json")
        after.write_text("".join(json.dumps(row) + "\n" for row in rows))
        out = self.run_cli(2, "Typed evidence INCONCLUSIVE", *args)
        self.assertIn("conflicting_passages=unavailable", out)
        for value in (0, 1, "false", []):
            rows[1]["conflicting_passages"] = value
            after.write_text("".join(json.dumps(row) + "\n" for row in rows))
            page = root / "malformed.html"
            self.run_cli(2, "invalid conflicting_passages flag", *args, "--html", page)
            self.assertFalse(page.exists())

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

    def test_admission_checks_entire_feed_before_opening_bodies(self):
        row = ("fee", True, "2026-06-02")
        opened = []
        with self.assertRaisesRegex(ValueError, "ambiguous edition"):
            lab["preindex"]([row, row], opened.append, lab["DAY"])
        self.assertEqual(opened, [])
        # A body callback cannot append an unchecked duplicate to the metadata batch.
        records = [row]

        def read(key):
            opened.append(key)
            if len(opened) == 1:
                records.append(row)
            return "17"

        self.assertEqual(lab["preindex"](records, read, lab["DAY"]), {"fee": "17"})
        self.assertEqual(opened, ["fee"])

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

    def test_conflict_survives_export_repair_and_missing_rank(self):
        root = self.generate("conflict", 1, "17, 26")
        args = (
            "diff",
            root / "before.jsonl",
            root / "after.jsonl",
            "--plan",
            root / "plan.json",
        )
        out = self.run_cli(
            1, "HOLD | Rank protection PASS", *args, "--export", self.path
        )
        pair = json.loads(self.path.read_text())
        self.assertEqual(pair["report"], {"exit": 1, "lines": out.splitlines()})
        self.run_cli(1, "Typed evidence HOLD", "repair", self.path, self.path)
        for action in ("report", "verify"):
            self.run_cli(1, "| HOLD |", action, self.path, root / "bundle")
        report = json.loads((root / "bundle/report.json").read_text())
        self.assertEqual((report["rank_verdict"], report["verdict"]), ("PASS", "HOLD"))
        pair["before"]["t1"] = None
        self.path.write_text(json.dumps(pair))
        self.run_cli(1, "HOLD | Rank protection INCONCLUSIVE", "replay", self.path)
        self.run_cli(1, "HTML write failed", *args, "--html", self.path)

    def test_unknown_first_turn_cannot_hide_fee_conflict(self):
        for case, expected in (("conflict", 1), ("clean", 2)):
            root = self.generate(
                case,
                1 if case == "conflict" else 0,
                "t2" if case == "conflict" else "supported",
            )
            plan = json.loads((root / "plan.json").read_text())
            plan["allowed"]["after"].append("other")
            pair = {"plan": plan}
            for side in ("before", "after"):
                pair[side] = {}
                for line in (root / f"{side}.jsonl").read_text().splitlines():
                    row = json.loads(line)
                    key = row.pop("id")
                    pair[side][key] = row
            first = pair["after"]["t1"]
            for field in ("hits", "context_ids"):
                first[field].append("other")
            first["stages"]["final"].append(["other", 1])
            self.path.write_text(json.dumps(pair))
            for flags in ([], ["--plain"]):
                self.run_cli(
                    expected,
                    "17, 26" if expected == 1 else "unknown passage",
                    "replay",
                    self.path,
                    *flags,
                )
            if expected == 1:
                self.run_cli(1, "17, 26", "repair", self.path, self.path)
