import json
import subprocess
import sys
from pathlib import Path

from support import CliCase

SCRIPT = Path(__file__).resolve().parents[1] / "examples/swap.py"


class Swap(CliCase):
    def setUp(self):
        super().setUp()
        self.out = self.root / "pairs"
        subprocess.run(
            [sys.executable, "-ESB", SCRIPT, self.out], check=True, timeout=10
        )

    def test_matched_questions_and_observations(self):
        cases = {p.stem: json.loads(p.read_bytes()) for p in self.out.iterdir()}
        self.assertEqual(set(cases), {"switch", "restore", "clip", "unknown"})
        switch = cases["switch"]
        required = {
            "night": {"gate", "exception"},
            "returns": {"desk"},
            "fee": {"rate"},
        }

        def complete(rows):
            return {q for q, ids in required.items() if ids <= set(rows[q]["hits"][:2])}

        self.assertEqual(complete(switch["before"]), {"night", "fee"})
        self.assertEqual(complete(switch["after"]), {"returns", "fee"})
        restored = cases["restore"]["after"]
        self.assertEqual(complete(restored), set(required))
        for name, pair in cases.items():
            self.assertEqual(pair["plan"], switch["plan"])
            self.assertEqual(pair["before"], switch["before"])
            self.assertEqual(pair["after"]["fee"], pair["before"]["fee"])
            self.assertEqual(pair["after"]["returns"], restored["returns"])
            if name != "switch":
                self.assertEqual(
                    pair["after"]["night"]["hits"], restored["night"]["hits"]
                )
        self.assertEqual(restored["night"]["context_ids"], ["gate", "exception"])
        self.assertEqual(cases["clip"]["after"]["night"]["context_ids"], ["gate"])
        self.assertNotIn("context_ids", cases["unknown"]["after"]["night"])

    def test_replay_and_same_baseline_repair(self):
        for flags in (["--plain"], []):
            for name, code, reason in (
                ("switch", 1, "lost required evidence in top 2: exception"),
                ("restore", 0, "PASS"),
                ("clip", 1, "context missing: exception"),
                ("unknown", 2, "missing context for after/night"),
            ):
                with self.subTest(case=name, flags=flags):
                    self.run_cli(
                        code, reason, "replay", self.out / f"{name}.json", *flags
                    )
        original = self.out / "switch.json"
        self.run_cli(
            0, "REPAIR VERIFIED", "repair", original, self.out / "restore.json"
        )
        self.run_cli(
            1, "context missing: exception", "repair", original, self.out / "clip.json"
        )
        self.run_cli(2, "INCONCLUSIVE", "repair", original, self.out / "unknown.json")
