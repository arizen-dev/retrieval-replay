import json
import subprocess
import sys
from pathlib import Path

from support import CliCase

SCRIPT = Path(__file__).resolve().parents[1] / "examples/trial.py"


class Trial(CliCase):
    def setUp(self):
        super().setUp()
        self.output = self.root / "pair.json"
        self.case = {
            "pages": {"z": "map", "b": "bike", "c": "cycle"},
            "aliases": {"bike": "cycle", "cycle": "map"},
            "k": 2,
            "questions": [
                {"id": "ride", "text": "Bike, BIKE!", "required": ["b", "c"]},
                {"id": "walk", "text": "Map", "required": ["z"]},
            ],
        }

    def invoke(self, *flags, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", SCRIPT, self.path, self.output, *flags],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, expected, result)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def compare(self, choice, calls=4, minimum=2):
        self.path.write_text(json.dumps(self.case))
        text = self.invoke("--max-calls", str(calls), "--min-complete", str(minimum))
        self.assertEqual(text.splitlines()[-1].split()[0], choice, text)
        return text

    def test_ferry_limits_change_the_choice_without_changing_the_pair(self):
        self.case = json.loads(SCRIPT.with_name("ferry.json").read_text())
        captures = []
        for calls, minimum, choice in [(3, 2, "TRIAL"), (2, 2, "HOLD"), (2, 1, "KEEP")]:
            self.output = self.root / f"{calls}-{minimum}.json"
            text = self.compare(choice, calls, minimum)
            self.assertIn("Replay PASS", text)
            captures.append(self.output.read_bytes())
        self.assertEqual(len(set(captures)), 1)

    def test_gain_and_replayable_export(self):
        text = self.compare("TRIAL", calls=3)
        self.assertIn("baseline complete 1/2 calls 2", text)
        self.assertIn("expanded complete 2/2 calls 3", text)
        self.assertIn("gains ['ride'] losses []", text)
        self.assertIn("Replay PASS", text)
        pair = json.loads(self.output.read_text())
        self.assertEqual(pair["before"]["ride"]["hits"], ["b"])
        self.assertEqual(pair["after"]["ride"]["hits"], ["b", "c"])
        self.run_cli(0, "PASS", "replay", self.output, "--plain")
        self.run_cli(0, "PASS", "diagnose", self.output)
        original = self.output.read_bytes()
        self.invoke("--max-calls", "4", "--min-complete", "1", expected=2)
        self.assertEqual(self.output.read_bytes(), original)

    def test_limits_apply_to_whole_arm(self):
        for calls, minimum, choice in ((2, 1, "KEEP"), (2, 2, "HOLD"), (4, 3, "HOLD")):
            with self.subTest(calls=calls, minimum=minimum):
                self.compare(choice, calls, minimum)
                self.output.unlink()

    def test_first_hit_loss_blocks_net_gain_even_when_required_id_survives(self):
        self.case["pages"]["a"] = "atlas"
        self.case["aliases"]["map"] = "atlas"
        text = self.compare("KEEP", minimum=1)
        self.assertIn("expanded complete 2/2 calls 4", text)
        self.assertIn("Replay HOLD", text)
        self.run_cli(1, "walk / lost top-1 evidence", "replay", self.output)

    def test_complete_swap(self):
        self.case["pages"]["a"] = "atlas"
        self.case["pages"]["d"] = "atlas"
        self.case["aliases"]["map"] = "atlas"
        text = self.compare("KEEP", minimum=1)
        self.assertIn("gains ['ride'] losses ['walk']", text)
        self.run_cli(1, "lost required evidence", "diagnose", self.output)

    def test_no_new_terms_no_extra_call_or_trial_on_tie(self):
        self.case["questions"][0]["text"] = "Bike cycle MAP"
        self.assertIn("expanded complete 2/2 calls 2", self.compare("KEEP", calls=2))

    def test_add_before_cutoff_and_ignore_labels(self):
        self.case["pages"] = {"b": "bike", "a": "bike bike", "z": "bike cycle"}
        self.case["questions"] = [{"id": "q", "text": "BIKE", "required": ["a"]}]
        text = self.compare("KEEP", minimum=1)
        self.assertIn("baseline q hits ['a', 'b']", text)
        self.assertIn("expanded q hits ['z', 'a']", text)

    def test_colliding_aliases_never_depend_on_json_order(self):
        self.case["questions"][0]["text"] = "Straße"
        for aliases in (
            {"straße": "bike", "strasse": "map"},
            {"strasse": "map", "straße": "bike"},
        ):
            self.case["aliases"] = aliases
            self.path.write_text(json.dumps(self.case))
            self.invoke("--max-calls", "3", "--min-complete", "1", expected=2)
            self.assertFalse(self.output.exists())

    def test_invalid_inputs_never_export(self):
        flags = ("--max-calls", "4", "--min-complete", "2")
        self.invoke(*flags, expected=2)
        self.path.write_text(json.dumps(self.case))
        for args in (
            (),
            flags[:2],
            flags[2:],
            (*flags[:3], "0"),
            ("--max-calls", "-1", *flags[2:]),
        ):
            self.invoke(*args, expected=2)
        self.path.write_text('{"k":1,' + json.dumps(self.case)[1:])
        self.invoke(*flags, expected=2)
        q = self.case["questions"][0]
        for change in (
            {"k": True},
            {"extra": 1},
            {"pages": {"b": " ", "c": "c", "z": "map"}},
            {"aliases": {"Bike": "cycle"}},
            {"aliases": {"bike": "two words"}},
            {"questions": [q, q]},
            {"questions": [dict(q, extra=True)]},
            *(
                {"questions": [dict(q, required=r)]}
                for r in ([], ["b", "b"], ["bad"], ["b", "c", "z"])
            ),
        ):
            with self.subTest(change=change):
                self.path.write_text(json.dumps(self.case | change))
                self.invoke(*flags, expected=2)
        self.assertFalse(self.output.exists())
