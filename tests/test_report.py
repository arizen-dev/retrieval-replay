import csv
import json
import tomllib
from pathlib import Path

from support import CliCase

from retrieval_replay.demo import fixture
from retrieval_replay.evidence import validate_pair
from retrieval_replay.report import build

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/handover.json"


class Reports(CliCase):
    def test_require_the_same_baseline_and_requirements(self):
        broken = self.root / "broken.json"
        broken.write_text(json.dumps(fixture("broken")))
        good = fixture("repaired")
        self.path.write_text(json.dumps(good))
        self.run_cli(0, "REPAIR VERIFIED", "repair", broken, self.path)
        self.run_cli(1, "lost top-1", "repair", broken, broken)
        self.run_cli(2, "must reproduce a HOLD", "repair", self.path, self.path)
        self.path.write_text(json.dumps(fixture("missing")))
        self.run_cli(2, "missing ranks", "repair", broken, self.path)
        good["before"]["badge"]["hits"].reverse()
        self.path.write_text(json.dumps(good))
        self.run_cli(2, "baseline changed", "repair", broken, self.path)
        good["plan"]["questions"][0]["valid"]["after"] = ["visitors"]
        self.path.write_text(json.dumps(good))
        self.run_cli(2, "plan changed", "repair", broken, self.path)

    def test_first_hit_can_improve_while_a_required_page_is_lost(self):
        result = self.run_cli(1, "HOLD | renewal", "diagnose", EXAMPLE)
        self.assertIn("Questions with a valid first hit | 1/2 -> 2/2", result)
        self.assertIn("Complete evidence in top 2 | 2/2 -> 1/2", result)
        self.assertNotIn("Required evidence at rank 1", result)

    def test_missing_ranks_do_not_shrink_the_planned_denominator(self):
        pair = json.loads(EXAMPLE.read_text())
        pair["after"]["renewal"] = None
        self.path.write_text(json.dumps(pair))
        folder = self.root / "audit"
        self.run_cli(2, "EXPORTED | INCONCLUSIVE", "report", self.path, folder)
        report = json.loads((folder / "report.json").read_text())
        self.assertEqual(report["coverage"]["after"], {"complete": 1, "observed": 1})
        self.assertEqual(report["planned"], {"before": 2, "after": 2})
        self.assertIn("1/1 observed · 1/2 planned · 1 missing", report["summary"])
        self.assertIn(report["summary"], (folder / "index.html").read_text())
        self.run_cli(2, "VERIFIED | INCONCLUSIVE", "verify", self.path, folder)

    def test_all_unobserved_and_refusal_only_have_no_success_rate(self):
        pair = json.loads(EXAMPLE.read_text())
        pair["after"]["renewal"] = pair["after"]["location"] = None
        report = build(validate_pair(pair))
        self.assertIn("no observations · 0/2 planned · 2 missing", report["summary"])
        pair["plan"]["questions"] = [pair["plan"]["questions"][-1]]
        for side in ["before", "after"]:
            pair[side] = {"restricted": pair[side]["restricted"]}
        refusal = build(validate_pair(pair))
        self.assertEqual(refusal["verdict"], "PASS")
        self.assertIn("no answerable questions", refusal["summary"])

    def test_pair_and_report(self):
        pair = json.loads(EXAMPLE.read_text())
        plan, before, after = [
            self.root / (s + ".json") for s in ("plan", "before", "after")
        ]
        for path, key in zip((plan, before, after), ("plan", "before", "after")):
            path.write_text(json.dumps(pair[key]))
        self.run_cli(0, "up to 6 requests", "plan", plan)
        self.run_cli(
            1,
            "lost required evidence",
            "pair",
            plan,
            before,
            after,
            "--export",
            self.path,
        )
        directory = self.root / "audit"
        self.run_cli(1, "EXPORTED | HOLD", "report", self.path, directory)
        self.run_cli(1, "VERIFIED | HOLD", "verify", EXAMPLE, directory)
        self.run_cli(2, "choose a new", "report", self.path, directory)
        self.assertEqual(directory.stat().st_mode & 0o077, 0)
        report = json.loads((directory / "report.json").read_text())
        version = tomllib.loads((EXAMPLE.parents[1] / "pyproject.toml").read_text())[
            "project"
        ]["version"]
        self.assertEqual(report["version"], version)
        self.run_cli(0, "retrieval-replay " + version, "--version")
        self.assertEqual(report["coverage"]["after"], {"complete": 1, "observed": 2})
        with (directory / "cases.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["status"] for r in rows], ["HOLD", "PASS", "PASS"])
        self.assertIn("Lost permit", rows[0]["finding"])
        self.assertIn("candidates", rows[0]["finding"])
        self.assertIn("Unobserved", rows[1]["after_stages"])
        html = (directory / "index.html").read_text()
        self.assertIn("Content-Security-Policy", html)
        self.assertNotIn("<script", html)
        self.assertIn(report["digest"], html)
        for path in directory.iterdir():
            saved = path.read_bytes()
            path.write_bytes(saved + b"!")
            self.run_cli(2, "report differs", "verify", self.path, directory)
            path.write_bytes(saved)
        (directory / "extra").touch()
        self.run_cli(2, "file set changed", "verify", self.path, directory)

    def test_missing_and_no_untrusted_text(self):
        pair = fixture("missing")
        pair["plan"]["questions"][0]["text"] = "<script>PRIVATE_QUESTION</script>"
        pair["report"] = {"lines": ["PASS PRIVATE_QUESTION"], "exit": 0}
        self.path.write_text(json.dumps(pair))
        out = self.root / "review"
        self.run_cli(2, "EXPORTED | INCONCLUSIVE", "report", self.path, out)
        self.run_cli(2, "VERIFIED | INCONCLUSIVE", "verify", self.path, out)
        for path in out.iterdir():
            self.assertNotIn(b"PRIVATE_QUESTION", path.read_bytes())
        pair["after"]["badge"]["hits"] = ["DO_NOT_PRINT"]
        self.path.write_text(json.dumps(pair))
        denied = self.root / "denied"
        text = self.run_cli(1, "outside allowlist", "report", self.path, denied)
        self.assertFalse(denied.exists())
        self.assertNotIn("DO_NOT_PRINT", text)

    def test_opaque_miss_and_repair(self):
        pair = fixture("broken")
        pair["after"]["badge"] = {"hits": ["visitors"]}
        report = build(validate_pair(pair))
        self.assertEqual(report["rows"][0]["finding"], "Cause unknown")
        pair["before"]["badge"]["hits"] = ["visitors"]
        report = build(pair)
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["rows"][0]["status"], "MISS")
        self.path.write_text(json.dumps(fixture("repaired")))
        out = self.root / "review"
        self.run_cli(0, "EXPORTED | PASS", "report", self.path, out)
        self.run_cli(0, "VERIFIED | PASS", "verify", self.path, out)
        self.path.write_text(json.dumps(fixture("broken")))
        self.run_cli(2, "report differs", "verify", self.path, out)

    def test_joint_loss_shows_where_each_required_source_disappeared(self):
        pair = json.loads(EXAMPLE.read_text())
        row = pair["after"]["renewal"]
        row["hits"] = ["hours", "map"]
        row["stages"] = {"reranked": [["handbook", 1], ["map", 0.1]]}
        data = build(validate_pair(pair))["rows"][0]
        self.assertEqual(data["status"], "HOLD")
        self.assertIn("Seen in reranked: handbook", data["finding"])
        self.assertIn("Absent from reported stages: permit", data["finding"])
        self.assertIn("candidate", data["action"])
        row["hits"].append("handbook")
        data = build(validate_pair(pair))["rows"][0]
        self.assertIn("Below cutoff: handbook", data["finding"])
        self.assertIn("Absent from reported stages: permit", data["finding"])

    def test_window(self):
        pair = json.loads(EXAMPLE.with_name("window.json").read_text())
        data = build(validate_pair(pair))
        self.assertIn("Below cutoff", data["rows"][0]["finding"])
        self.assertFalse(data["rows"][0]["after_covered"])

    def test_short_output_is_reviewable_even_when_first_place_survives(self):
        pair = fixture("repaired")
        pair["after"]["badge"]["hits"] = ["badge-v2"]
        report = build(validate_pair(pair))
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["rows"][0]["status"], "REVIEW")
        # A persistent miss must not hide a second signal about truncation.
        pair["before"]["badge"]["hits"] = ["visitors"]
        pair["after"]["badge"]["hits"] = ["visitors"]
        row = build(pair)["rows"][0]
        self.assertEqual(row["status"], "MISS")
        self.assertIn("Short output", row["finding"])
        self.assertEqual(row["short_output"], "after")
