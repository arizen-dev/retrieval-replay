"""Fresh local captures, independent of the bundled examples."""

import json

from support import CliCase


class Diff(CliCase):
    def setUp(self):
        super().setUp()
        self.before = self.root / "before.jsonl"
        self.after = self.root / "after.jsonl"
        self.args = ("diff", self.before, self.after, "--plan", self.path)
        allowed = ["index", "linux", "mac"]
        questions = [
            {
                "id": key,
                "text": "PRIVATE_QUERY " + key,
                "valid": {"before": [key], "after": [key]},
                "require_context": True,
            }
            for key in ("mac", "linux")
        ]
        self.path.write_text(
            json.dumps(
                {
                    "k": 2,
                    "questions": questions,
                    "allowed": {"before": allowed, "after": allowed},
                }
            )
        )
        self.mac = {"id": "mac", "hits": ["mac"], "context_ids": ["mac"]}
        self.linux = {
            "id": "linux",
            "hits": ["linux", "index"],
            "context_ids": ["linux"],
            "stages": {"search": [["linux", 2], ["index", 1]]},
        }
        self.write_rows(self.before, self.linux, self.mac)

    def write_rows(self, path, *rows):
        path.write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
        )

    def test_context_loss_export_replay_and_repair(self):
        self.write_rows(self.after, self.mac, dict(self.linux, context_ids=["index"]))
        broken, fixed = self.root / "broken.json", self.root / "fixed.json"
        output = self.run_cli(
            1, "context requires one of: linux", *self.args, "--export", broken
        )
        self.assertNotIn("PRIVATE_QUERY", output)
        pair = json.loads(broken.read_text())
        self.assertEqual(list(pair["before"]), ["mac", "linux"])
        self.assertEqual(pair["before"]["linux"]["stages"], self.linux["stages"])
        self.assertEqual(output, self.run_cli(1, "HOLD", "replay", broken))
        self.write_rows(self.after, self.linux, self.mac)
        self.run_cli(0, "PASS", *self.args, "--plain", "--export", fixed)
        self.run_cli(0, "REPAIR VERIFIED", "repair", broken, fixed)

    def test_duplicate_key_cannot_hide_a_changed_list(self):
        self.after.write_text(
            json.dumps(self.mac) + '\n{"id":"linux","hits":[],"hits":["linux"],'
            '"context_ids":["linux"]}\n'
        )
        self.run_cli(2, "duplicate JSON field", *self.args)

    def test_missing_context_is_unknown(self):
        self.write_rows(self.after, {"id": "mac", "hits": ["mac"]}, self.linux)
        self.run_cli(2, "missing context for after/mac", *self.args)

    def test_denied_stage_overrides_missing_context(self):
        self.write_rows(
            self.after,
            {"id": "mac", "hits": ["mac"]},
            dict(self.linux, stages={"search": [["PRIVATE_SOURCE", 1]]}),
        )
        output = self.run_cli(1, "source outside allowlist", *self.args)
        self.assertNotIn("PRIVATE_SOURCE", output)
        self.assertNotIn("PRIVATE_QUERY", output)
