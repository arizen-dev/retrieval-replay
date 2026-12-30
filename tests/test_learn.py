"""Executable checks for the four local guide exercises."""

import json
import subprocess
import sys
from pathlib import Path

from support import CliCase

SCRIPT = Path(__file__).resolve().parents[1] / "benchmarks/learn.py"


class Learn(CliCase):
    def invoke(self, *args, code=0):
        proc = subprocess.run(
            [sys.executable, "-B", SCRIPT, *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual((proc.returncode, proc.stderr), (code, ""), proc)
        return proc.stdout

    def setUp(self):
        super().setUp()
        self.d = self.root / "run"
        self.invoke("prepare", self.d)

    def test_projected_ranks_match_local_rows(self):
        for fmt in ("native", "otlp", "langsmith", "llamaindex", "openai"):
            suffix = "" if fmt == "native" else "-" + fmt
            target = self.root / fmt
            self.run_cli(
                1,
                "lost top-1",
                "diff",
                self.d / f"before{suffix}.jsonl",
                self.d / f"after{suffix}.jsonl",
                "--format",
                fmt,
                "--plan",
                self.d / "plan.json",
                "--export",
                target,
            )
            data = json.loads(target.read_text())
            for side in ("before", "after"):
                raw = json.loads((self.d / f"{side}.jsonl").read_text())
                self.assertEqual(data[side]["map"]["hits"], raw["hits"])
                self.assertNotIn("context_ids", data[side]["map"])

    def test_rerank_and_rollback(self):
        baseline = self.d / "fused.jsonl"
        changed = self.d / "moved.jsonl"
        first, second = (json.loads(p.read_text()) for p in (baseline, changed))
        self.assertCountEqual(first["hits"], second["hits"])
        self.assertEqual(first["hits"][0], "search")
        self.assertEqual(second["hits"][2], "search")
        bad, good = self.root / "bad", self.root / "good"
        for path, save, code, reason in [
            (changed, bad, 1, "HOLD"),
            (baseline, good, 0, "PASS"),
        ]:
            self.run_cli(
                code,
                reason,
                "diff",
                baseline,
                path,
                "--plan",
                self.d / "fusion.json",
                "--export",
                save,
            )
            result = json.loads(
                self.run_cli(code, reason, "ablate", save, "--format", "json")
            )
            self.assertEqual(result["slices"]["single"]["paired"], 1)
            self.assertEqual(
                result["clusters"], {"rerank_loss": ["fusion"]} if code else {}
            )
        self.run_cli(0, "REPAIR VERIFIED", "repair", bad, good)

    def test_quote_requires_text(self):
        self.run_cli(
            0,
            "PASS",
            "diff",
            self.d / "whole.jsonl",
            self.d / "clip.jsonl",
            "--plan",
            self.d / "quote.json",
        )
        for name, code, result in [
            ("whole", 0, "PASS"),
            ("clip", 1, "HOLD"),
            ("absent", 2, "INCONCLUSIVE"),
        ]:
            self.assertIn(
                result, self.invoke("cite", self.d / f"{name}.txt", code=code)
            )

    def test_first_broken_hop(self):
        rows = self.invoke("hops").splitlines()
        self.assertEqual(
            [r.split(" | ")[-1] for r in rows],
            ["PASS", "HOLD hop 1", "HOLD hop 2", "PASS"],
        )
        self.assertIn("reached []", rows[1])
        self.assertIn("reached ['search']", rows[2])
