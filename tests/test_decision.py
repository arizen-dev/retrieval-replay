"""Reproduce the guide comparison through the actual FTS5 producer and diff."""

import json
import subprocess
import sys
from pathlib import Path

from support import CliCase


class Decision(CliCase):
    def test_floor_and_protection_are_independent(self):
        script = Path(__file__).resolve().parents[1] / "benchmarks/decision.py"
        root = self.root / "captures"
        result = subprocess.run(
            [sys.executable, "-B", script, root],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        cases = {r["case"]: r for r in map(json.loads, result.stdout.splitlines())}
        plan = json.loads((root / "plan.json").read_text())
        self.assertEqual((plan["k"], plan["protect_k"]), (1, 1))
        self.assertEqual(len({q["text"] for q in plan["questions"]}), 20)
        for left, right in [("full", "restore"), ("headings", "repeat")]:
            self.assertEqual(
                (root / f"{left}.jsonl").read_bytes(),
                (root / f"{right}.jsonl").read_bytes(),
            )
        changed = cases["changed"]
        self.assertEqual(changed["gain"], ["q3", "q4", "q5", "q7", "q8", "q9", "q16"])
        self.assertEqual(changed["loss"], ["q12"])
        self.assertEqual(changed["miss"], ["q17"])
        self.assertEqual(changed["new_empty"], ["q12", "q17"])
        expected = {
            "changed": (18, "PASS", "HOLD", "HOLD"),
            "restored": (12, "HOLD", "PASS", "HOLD"),
            "repeat": (18, "PASS", "PASS", "PASS"),
            "unknown": (17, "PASS", "INCONCLUSIVE", "UNKNOWN"),
            "conflict": (17, "PASS", "INCONCLUSIVE", "HOLD"),
        }
        for name, row in expected.items():
            case = cases[name]
            self.assertEqual(
                tuple(case[k] for k in ("covered", "floor", "diff", "decision")), row
            )
            self.assertEqual(
                case["unknown"], ["q0"] if name in ("conflict", "unknown") else []
            )
        self.assertEqual(cases["conflict"]["loss"], ["q12"])
        self.run_cli(
            1,
            "q12 lost first result",
            "diff",
            root / "full.jsonl",
            root / "headings.jsonl",
            "--plan",
            root / "plan.json",
            "--plain",
        )
