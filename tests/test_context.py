"""A repaired ranking need not repair the assembled model input."""

import json
from pathlib import Path

from support import CliCase

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/context.json"


class Context(CliCase):
    def setUp(self):
        super().setUp()
        self.pair = json.loads(EXAMPLE.read_text())
        self.q = self.pair["plan"]["questions"][0]
        self.before = self.pair["before"]["returns"]
        self.after = self.pair["after"]["returns"]

    def replay(self, code, message):
        self.path.write_text(json.dumps(self.pair))
        for opts in ([], ["--plain"]):
            line = self.run_cli(code, message, "replay", self.path, *opts)
            self.assertNotIn("DO_NOT_PRINT", line)

    def test_equal_ranks_different_input(self):
        self.assertEqual(self.before["hits"], self.after["hits"])
        self.replay(1, "context missing: exception")
        self.run_cli(1, "context IDs: rule", "inspect", self.path)
        self.after["context_ids"] = ["exception", "rule"]
        self.replay(0, "PASS")
        self.before["context_ids"] = self.after["context_ids"] = ["rule"]
        self.replay(1, "context missing: exception")

    def test_rank_only_repair_is_insufficient(self):
        broken = self.root / "broken.json"
        self.after["hits"] = ["rule", "hours", "exception"]
        broken.write_text(json.dumps(self.pair))
        self.after["hits"] = self.before["hits"]
        self.path.write_text(json.dumps(self.pair))
        self.run_cli(1, "context missing: exception", "repair", broken, self.path)
        self.after["context_ids"] = ["rule", "exception"]
        self.path.write_text(json.dumps(self.pair))
        self.run_cli(0, "final context checked for 1/1", "repair", broken, self.path)
        self.before["context_ids"] = ["rule"]
        self.path.write_text(json.dumps(self.pair))
        self.run_cli(2, "baseline changed", "repair", broken, self.path)

    def test_rank_and_context_checks_are_independent(self):
        self.after["context_ids"] = ["rule", "exception"]
        self.after["hits"] = ["rule", "hours", "exception"]
        self.replay(1, "lost required evidence")
        self.before.pop("context_ids")
        self.replay(1, "missing context for before/returns")
        self.after["hits"] = self.before["hits"]
        self.replay(2, "missing context for before/returns")

    def test_context_loss_with_no_rank_still_blocks_repair(self):
        broken = self.root / "broken"
        broken.write_text(json.dumps(self.pair))
        self.after["hits"] = None
        self.replay(1, "context missing: exception")
        self.run_cli(1, "missing ranks", "repair", broken, self.path)
        folder = self.root / "bundle"
        self.run_cli(1, "EXPORTED | HOLD", "report", self.path, folder)
        self.assertIn("context missing: exception", (folder / "index.html").read_text())
        self.after["context_ids"] = ["rule", "exception"]
        self.replay(2, "missing ranks")
        self.run_cli(2, "missing ranks", "repair", broken, self.path)
        self.after["hits"] = self.before["hits"]
        self.replay(0, "PASS")
        self.run_cli(0, "REPAIR VERIFIED", "repair", broken, self.path)

    def test_unknown_empty_and_invalid(self):
        self.after.pop("context_ids")
        self.replay(2, "missing context for after/returns")
        self.after["context_ids"] = None
        self.replay(2, "missing context")
        self.after["context_ids"] = []
        self.replay(1, "context missing: exception, rule")
        self.after["context_ids"] = ["rule", "rule"]
        self.replay(2, "duplicate ID")
        self.after["context_ids"] = ["hours"]
        self.after["hits"] = ["rule", "exception"]
        self.replay(2, "context outside captured hits")
        self.after["context_ids"] = ["DO_NOT_PRINT"]
        self.replay(1, "outside allowlist")
        self.run_cli(
            1,
            "outside allowlist",
            "replay",
            self.path,
            "--export",
            self.root / "blocked",
        )
        self.assertFalse((self.root / "blocked").exists())

    def test_alternatives_and_refusal(self):
        self.q["match"] = "any"
        self.replay(0, "PASS")
        self.after["context_ids"] = ["hours"]
        self.replay(1, "context requires one of")
        self.q["valid"] = {"before": [], "after": []}
        self.replay(1, "expected empty context")
        self.after["context_ids"] = []
        self.after["hits"] = []
        self.replay(0, "PASS")

    def test_contract_cannot_silently_disappear(self):
        self.q["require_context"] = 1
        self.replay(2, "require_context")
        del self.q["require_context"]
        self.replay(2, "require_context")
        for row in (self.before, self.after):
            row.pop("context_ids")
        self.replay(0, "PASS")

    def test_report_and_missing_record(self):
        for code, verdict, label in [
            (1, "HOLD", "context missing: exception"),
            (2, "INCONCLUSIVE", "Missing context"),
        ]:
            out = self.root / verdict
            self.path.write_text(json.dumps(self.pair))
            self.run_cli(code, verdict, "report", self.path, out)
            self.run_cli(code, verdict, "verify", self.path, out)
            for artifact in out.iterdir():
                body = artifact.read_text()
                self.assertIn(label, body)
                self.assertNotIn("First place lost", body)
                self.assertNotIn("engraved item", body)
            self.after["context_ids"] = None
