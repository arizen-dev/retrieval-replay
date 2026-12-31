"""Run the architecture comparison against the real guide paragraphs."""

import runpy
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "examples/routes.py"


class EvidenceRoutes(unittest.TestCase):
    def replay(self, *args):
        lines = subprocess.check_output(
            [sys.executable, "-IB", SCRIPT, *args], text=True, timeout=10
        ).splitlines()
        rows = {}
        for line in lines[1:13]:
            name, route, calls, size, coverage, status, sent = line.split()
            rows[name, route] = (int(calls), int(size), coverage, status, sent)
        self.assertEqual(len(rows), 12)
        return rows, dict(line.split() for line in lines[-3:])

    def test_same_requests_different_routes(self):
        rows, choices = self.replay()
        self.assertEqual(choices, {"format": "key", "empty": "rank", "scale": "follow"})
        self.assertEqual(rows["format", "key"], (1, 408, "1/1", "COMPLETE", "jsonl"))
        self.assertEqual(rows["empty", "key"], (0, 0, "0/1", "MISSING", "-"))
        self.assertEqual(rows["empty", "rank"], (1, 363, "1/1", "COMPLETE", "hits"))
        self.assertEqual(rows["scale", "rank"], (1, 296, "1/2", "MISSING", "scores"))
        self.assertEqual(
            rows["scale", "follow"], (2, 668, "2/2", "COMPLETE", "scores,calibration")
        )
        for route, expected in {
            "key": (1, 1),
            "whole": (0, 3),
            "rank": (2, 3),
            "follow": (3, 4),
        }.items():
            subset = [v for (_, r), v in rows.items() if r == route]
            self.assertEqual(
                (sum(v[3] == "COMPLETE" for v in subset), sum(v[0] for v in subset)),
                expected,
            )

    def test_exact_budget_and_one_byte_short(self):
        rows, picks = self.replay("--bytes", "1914")
        self.assertEqual(picks, {"format": "key", "empty": "whole", "scale": "whole"})
        self.assertEqual(rows["scale", "whole"][:4], (1, 1914, "2/2", "COMPLETE"))
        rows, picks = self.replay("--bytes", "1913")
        self.assertEqual(rows["scale", "whole"], (1, 1914, "0/2", "OVER", "-"))
        self.assertEqual(picks["scale"], "follow")
        self.assertEqual(self.replay("--bytes", "668")[1]["scale"], "follow")
        rows, picks = self.replay("--bytes", "667")
        self.assertEqual(rows["scale", "follow"], (2, 668, "0/2", "OVER", "-"))
        self.assertEqual(picks["scale"], "abstain")

    def test_missing_linked_evidence_never_shrinks_the_requirement(self):
        for args, count in [(("--calls", "1"), 1), (("--without-scale",), 2)]:
            rows, picks = self.replay(*args)
            self.assertEqual(
                rows["scale", "follow"], (count, 296, "1/2", "MISSING", "scores")
            )
            self.assertEqual(
                picks, {"format": "key", "empty": "rank", "scale": "abstain"}
            )
        rows, picks = self.replay("--without-scale", "--bytes", "1914")
        self.assertEqual(picks["scale"], "abstain")
        self.assertTrue(all("calibration" not in row[-1] for row in rows.values()))

    def test_unrecognized_reference_does_not_trigger_a_read(self):
        lab = runpy.run_path(str(SCRIPT))
        records = lab["permitted"]()
        records["scores"] = records["scores"].replace(lab["LINK"], "(other.md)")
        rows = list(lab["compare"](records, 800, 2))
        self.assertIn(
            ("scale", "follow", 1, "1/2", "MISSING", "scores"),
            [r[:3] + r[4:] for r in rows],
        )
