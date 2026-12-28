import json
import runpy
import subprocess
import sys
from pathlib import Path

from support import CliCase

SCRIPT = Path(__file__).resolve().parents[1] / "examples/packing.py"


class Packing(CliCase):
    def generate(self, expected=0):
        result = subprocess.run(
            [sys.executable, "-ESB", SCRIPT, self.root / "packs"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result)
        return self.root / "packs"

    def test_exact_bytes_and_no_overwrite(self):
        directory = self.generate()
        original = {p.name: p.read_bytes() for p in directory.iterdir()}
        self.generate(2)
        self.assertEqual(
            original, {p.name: p.read_bytes() for p in directory.iterdir()}
        )
        prefix, skip = [
            json.loads(original[f"{name}.json"]) for name in ("prefix", "skip")
        ]
        self.assertEqual(prefix["plan"], skip["plan"])
        self.assertEqual(prefix["before"], skip["before"])
        self.assertEqual(prefix["before"], prefix["after"])
        self.assertEqual(prefix["plan"]["context_budget_bytes"], 112)
        pages = runpy.run_path(str(SCRIPT))["PAGES"]
        for key, expected in {
            "returns": (["return"], ["return", "engraved"]),
            "gifts": (["hours"], ["hours", "gift"]),
            "parcels": (["pickup", "photo"], ["pickup", "photo"]),
        }.items():
            first, second = prefix["after"][key], skip["after"][key]
            self.assertEqual(first["hits"], second["hits"])
            self.assertEqual(
                first["context_ids"], second["context_ids"][: len(first["context_ids"])]
            )
            for policy, row, ids in zip(
                ("prefix", "skip"), (first, second), expected, strict=True
            ):
                raw = original[f"{policy}-{key}.txt"]
                self.assertEqual(row["context_ids"], ids)
                self.assertEqual(
                    raw, "\n".join(f"[{i}] {pages[i]}" for i in ids).encode()
                )
                self.assertLessEqual(len(raw), 112)

    def test_utf8_boundary_and_clipped_body(self):
        example = runpy.run_path(str(SCRIPT))
        pack, ids = example["pack"], example["context_ids"]
        first, second = pack(["return"], "prefix"), pack(["hours"], "prefix")
        full = first + b"\n" + second
        self.assertEqual((len(full.decode()), len(full)), (112, 113))
        self.assertEqual(pack(["return", "hours"], "prefix"), first)
        with self.assertRaises(KeyError):
            ids(first[:-1])
        example["PAGES"]["hours"] = example["PAGES"]["hours"].replace("é", "e")
        self.assertEqual(len(pack(["return", "hours"], "prefix")), 112)

    def test_plain_then_detailed(self):
        directory = self.generate()
        for flags in (["--plain"], []):
            for policy in ("prefix", "skip"):
                output = self.run_cli(
                    1, "HOLD", "replay", directory / f"{policy}.json", *flags
                )
                if policy == "prefix":
                    self.assertIn("context missing: gift, refund", output)
                    self.assertIn("context missing: engraved", output)
                else:
                    self.assertNotIn("context missing: engraved", output)
                    self.assertIn("context missing: refund", output)
                if not flags:
                    self.assertIn("Complete evidence in top 3 | 3/3 -> 3/3", output)
                    self.assertIn("OK parcels", output)
