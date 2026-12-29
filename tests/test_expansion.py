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
