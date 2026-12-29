"""Reconcile selective search with saved calls, frozen links and plain diff."""

import json
import subprocess
import sys
from pathlib import Path

from support import CliCase


class Expansion(CliCase):
    def test_existing_navigation_links(self):
        script = Path(__file__).resolve().parents[1] / "benchmarks/expansion.py"
        root = self.root / "links"
        result = subprocess.run(
            [sys.executable, "-B", script, root],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        report = json.loads(result.stdout)
        matrix = report["matrix"]
        self.assertEqual(
            [matrix[r]["cost"] for r in ("cheap", "empty_only", "selective")],
            [360, 397, 374],
        )
        self.assertEqual(matrix["empty_only"]["wrong_break_even"], "63/5")
        self.assertEqual(matrix["selective"]["wrong_break_even"], "46/3")
        plan = json.loads((root / "plan.json").read_text())

        def rows(file):
            return [json.loads(line) for line in (root / file).read_text().splitlines()]

        calls = rows("calls.jsonl")
        self.assertEqual(len({r["query"] for r in calls}), 30)
        extra = sum(r["retry"] is not None for r in calls)
        self.assertEqual(extra, 24)
        self.assertEqual(report["cheap_calls"], len(calls))
        self.assertEqual(report["selective_calls"], len(calls) + extra)
        correct = [0, 0]
        losses = []
        displaced = []
        for q, call, a, b in zip(
            plan["questions"],
            calls,
            rows("before.jsonl"),
            rows("after.jsonl"),
            strict=True,
        ):
            self.assertEqual({q["id"], call["id"], a["id"], b["id"]}, {q["id"]})
            self.assertEqual(a["hits"], call["first"])
            self.assertEqual(b["hits"], call["retry"] or call["first"])
            target = q["valid"]["before"]
            self.assertEqual(target, q["valid"]["after"])
            correct[0] += a["hits"] == target
            correct[1] += b["hits"] == target
            if a["hits"] and a["hits"] != b["hits"]:
                displaced.append(q["id"])
                if a["hits"] == target:
                    losses.append(q["id"])
        self.assertEqual(correct, [10, 14])
        self.assertEqual(losses, ["q19", "q26"])
        self.assertEqual(report["loss"], losses)
        self.assertEqual(report["displaced"], displaced)
        self.assertEqual(len(displaced), 10)
        self.assertEqual(
            (len(report["before_empty"]), len(report["after_empty"])), (7, 0)
        )
        self.assertEqual((report["choice"], report["diff"]), ("cheap", "HOLD"))
        output = self.run_cli(
            1,
            "HOLD",
            "diff",
            root / "before.jsonl",
            root / "after.jsonl",
            "--plan",
            root / "plan.json",
            "--plain",
        )
        for key in losses:
            self.assertIn(f"{key} lost first result", output)

    def test_predeclared_prices_and_tie(self):
        script = Path(__file__).resolve().parents[1] / "benchmarks/expansion.py"
        for wrong, choice in ((13, "empty_only"), (14, "cheap"), (15, "cheap")):
            root = self.root / str(wrong)
            result = subprocess.run(
                [sys.executable, "-B", script, root, "--costs", str(wrong), "10", "0"],
                check=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            report = json.loads(result.stdout)
            self.assertEqual(
                report["costs"], json.loads((root / "costs.json").read_text())
            )
            self.assertEqual(report["choice"], choice)
            row = report["matrix"]["empty_only"]
            self.assertEqual(
                (row["calls"], row["wrong"], row["blank"], row["correct"]),
                (37, 18, 0, 12),
            )
            self.assertEqual(row["wrong_break_even"], "14")
            self.assertEqual(row["saving"], 70 - 5 * wrong)
            self.assertEqual(report["matrix"]["selective"]["losses"], 2)

    def test_negative_cost_stops_before_capture(self):
        script = Path(__file__).resolve().parents[1] / "benchmarks/expansion.py"
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                script,
                self.root / "bad",
                "--costs",
                "1",
                "1",
                "-1",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / "bad").exists())
