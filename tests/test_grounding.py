"""Use independent UTF-8 bytes and the installed command."""

import json
from hashlib import sha256

from support import CliCase


class Grounding(CliCase):
    def setUp(self):
        super().setUp()
        self.capture = self.root / "capture.jsonl"
        self.text = "Fee €3"
        self.digest = sha256(self.text.encode()).hexdigest()
        self.row = {
            "id": "q",
            "chunks": [{"id": "fee", "text": self.text}],
            "citation": {"id": "fee", "sha256": self.digest},
        }
        self.path.write_text(
            json.dumps(
                {
                    "q": {
                        "approved": {"fee": self.digest, "a": self.digest},
                        "required": "fee",
                        "max_position": 1,
                    }
                }
            )
        )
        self.args = ("ground", self.capture, "--plan", self.path)

    def check(self, code, rule):
        self.capture.write_text(json.dumps(self.row) + "\n")
        report = json.loads(self.run_cli(code, rule, *self.args))
        self.assertEqual(report["exit"], code)
        return report["issues"]

    def test_exact_control_position_and_citation(self):
        self.assertEqual(self.check(0, "PASS"), [])
        self.row["chunks"].insert(0, {"id": "a", "text": self.text})
        self.assertEqual(
            self.check(1, "position-drop"), [{"line": 1, "rule": "position-drop"}]
        )
        self.row["chunks"].pop(0)
        self.row["citation"]["id"] = "a"
        self.check(1, "citation-drift")
        self.row["citation"] = None
        self.check(2, "unobserved")

    def test_malformed_missing_empty_and_poison(self):
        original = self.row["chunks"][0]
        for chunk in (None, {}, {"id": "fee", "text": 7}, {"id": "fee", "text": ""}):
            self.row["chunks"] = [chunk]
            self.check(1, "malformed-chunk")
        self.row["chunks"] = [original, original]
        self.check(1, "malformed-chunk")
        self.row["chunks"] = None
        self.check(2, "unobserved")
        self.row["chunks"] = []
        self.check(1, "source-absent")
        self.row["chunks"] = [dict(original, text=self.text + " ")]
        self.check(1, "context-poisoning")
        self.row["chunks"] = [original, dict(original, id="PRIVATE")]
        self.row["citation"] = None
        self.check(1, "context-poisoning")
        out = self.run_cli(1, "2.1.0", *self.args, "--format", "sarif")
        self.assertNotIn("PRIVATE", out)
        self.assertNotIn("Fee", out)
        result = json.loads(out)["runs"][0]["results"][0]
        self.assertEqual(result["ruleId"], "context-poisoning")
        self.assertEqual(
            result["locations"][0]["physicalLocation"]["region"]["startLine"], 1
        )

    def test_duplicate_and_invalid_json(self):
        for raw in (
            "",
            '{"id":"q","id":"q"}',
            json.dumps(self.row) + "\n" + json.dumps(self.row),
        ):
            self.capture.write_text(raw)
            self.run_cli(2, "INCONCLUSIVE", *self.args)
