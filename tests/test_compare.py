"""Exercise the standalone example and the actual replay commands."""

import json
import runpy
import subprocess
import sys
from pathlib import Path

from support import CliCase

SCRIPT = Path(__file__).resolve().parents[1] / "examples/compare.py"


class Compare(CliCase):
    def generate(self, directory, expected=0, *flags):
        result = subprocess.run(
            [sys.executable, "-ESB", SCRIPT, directory, *flags],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, expected, result)
        return result.stderr

    def test_fusion_and_byte_boundary(self):
        example = runpy.run_path(str(SCRIPT))
        scores = example["rrf"](["c", "a", "b"], ["b", "a", "c"])
        self.assertEqual([doc for doc, _ in scores], ["b", "c", "a"])
        self.assertAlmostEqual(scores[0][1], 1 / 61 + 1 / 63)
        self.assertAlmostEqual(scores[2][1], 2 / 62)
        pages = example["PAGES"]
        text = pages["hours"] + "\n\n" + pages["fee"]
        self.assertEqual((len(text), len(text.encode())), (112, 115))
        self.assertEqual(example["pack"](["hours", "fee"]), ["hours"])
        pages.update(a="é" * 50, b="x" * 10)
        self.assertEqual(example["pack"](["a", "b"]), ["a", "b"])
        pages["b"] += "x"
        self.assertEqual(example["pack"](["a", "b"]), ["a"])

    def test_pairs_and_repair(self):
        out = self.root / "pairs"
        self.generate(out)
        files = {f.stem: f for f in out.iterdir()}
        self.assertEqual(set(files), {"changed", "repaired", "missing", "negative"})
        pair = json.loads(files["changed"].read_text())
        before, after = pair["before"], pair["after"]
        text = runpy.run_path(str(SCRIPT))["PAGES"]
        for key in ("rank", "pack", "stable"):
            self.assertCountEqual(before[key]["hits"], after[key]["hits"])
            for side in (before, after):
                row = side[key]
                used = "\n\n".join(text[i] for i in row["context_ids"])
                self.assertLessEqual(len(used.encode()), 112)
        self.assertEqual(before["rank"]["hits"][:2], ["dock", "permit"])
        self.assertEqual(after["rank"]["hits"][2], "permit")
        self.assertIn("permit", after["rank"]["context_ids"])
        self.assertIn("fee", before["pack"]["context_ids"])
        self.assertEqual(after["pack"]["hits"][:2], ["hours", "fee"])
        self.assertEqual(after["pack"]["context_ids"], ["hours"])
        for field in ("hits", "context_ids"):
            self.assertEqual(before["stable"][field], after["stable"][field])
        for flags in ([], ["--plain"]):
            line = self.run_cli(1, "HOLD", "replay", files["changed"], *flags)
            self.assertIn("lost required evidence in top 2: permit", line)
            self.assertIn("context missing: fee", line)
            self.run_cli(2, "missing context", "replay", files["missing"], *flags)
            for name in ("repaired", "negative"):
                self.run_cli(0, "PASS", "replay", files[name], *flags)
        self.run_cli(
            0, "REPAIR VERIFIED", "repair", files["changed"], files["repaired"]
        )
        self.run_cli(
            2, "baseline changed", "repair", files["changed"], files["negative"]
        )

    def test_same_ranks_different_budgets_are_separate_experiments(self):
        low, high = self.root / "low", self.root / "high"
        self.generate(low, 0, "--budget", "114")
        self.generate(high, 0, "--budget", "115")
        a, b = [json.loads((d / "changed.json").read_text()) for d in (low, high)]
        self.assertEqual(a["before"], b["before"])
        for key in a["after"]:
            self.assertEqual(a["after"][key]["hits"], b["after"][key]["hits"])
        self.assertEqual(a["after"]["pack"]["context_ids"], ["hours"])
        self.assertEqual(b["after"]["pack"]["context_ids"], ["hours", "fee"])
        for flags in ([], ["--plain"]):
            self.assertIn(
                "context missing: fee",
                self.run_cli(1, "permit", "replay", low / "changed.json", *flags),
            )
            self.assertNotIn(
                "context missing",
                self.run_cli(1, "permit", "replay", high / "changed.json", *flags),
            )
        self.run_cli(
            2, "plan changed", "repair", low / "changed.json", high / "repaired.json"
        )
        self.run_cli(
            1, "114 bytes", "report", low / "changed.json", self.root / "report"
        )
        for value in (True, 0, -1, 1.0, "114"):
            a["plan"]["context_budget_bytes"] = value
            self.path.write_text(json.dumps(a))
            self.run_cli(2, "positive byte budget", "replay", self.path)
        self.generate(self.root / "invalid", 2, "--budget", "0")

    def test_no_overwrite(self):
        marker = self.root / "changed.json"
        marker.write_text("keep")
        self.assertIn("new directory", self.generate(self.root, 2))
        self.assertEqual(list(self.root.iterdir()), [marker])
        self.assertEqual(marker.read_text(), "keep")

    def test_equal_length_clause_can_change_under_stable_ids(self):
        module = runpy.run_path(str(SCRIPT.with_name("edition.py")))
        approved = module["APPROVED"]
        changed = approved.replace("30", "90")
        self.assertEqual(len(approved.encode()), len(changed.encode()))
        for hits in module["ORDERS"].values():
            review = module["review"]
            self.assertEqual(review(hits, changed), (0, "HOLD"))
            self.assertEqual(review(hits, None), (0, "UNKNOWN"))
            self.assertEqual(review(hits, approved), (0, "PASS"))

    def test_ablation_slices_clusters_and_ci(self):
        folder = self.root / "pairs"
        self.generate(folder)
        changed = folder / "changed.json"
        slices = self.root / "slices.json"
        slices.write_text(
            json.dumps({"rank": "boat", "pack": "bike", "stable": "bike"})
        )
        args = ("ablate", changed, "--slices", slices, "--format", "json")
        out = self.run_cli(1, "HOLD", *args)
        result = json.loads(out)
        self.assertEqual(
            result["clusters"], {"rerank_loss": ["rank"], "context_gap": ["pack"]}
        )
        self.assertEqual(
            result["slices"]["boat"]["complete"],
            {"lexical": 1, "dense": 0, "hybrid": 1, "candidate": 0},
        )
        self.assertEqual(result["slices"]["boat"]["losses"], 1)
        self.assertEqual(result["slices"]["bike"]["paired"], 2)
        pair = json.loads(changed.read_text())
        pair["plan"]["questions"].reverse()
        changed.write_text(json.dumps(pair))
        self.assertEqual(out, self.run_cli(1, "HOLD", *args))
        self.run_cli(
            0, "## PASS", "ablate", folder / "repaired.json", "--format", "markdown"
        )
        self.run_cli(2, "missing_context", "ablate", folder / "missing.json")
        self.run_cli(2, "unpaired", "ablate", folder / "negative.json")
        slices.write_text("{}")
        self.assertEqual(json.loads(self.run_cli(2, "INCONCLUSIVE", *args))["exit"], 2)

    def test_unpaired_stage_and_scope_fail_closed(self):
        folder = self.root / "pairs"
        self.generate(folder)
        path = folder / "repaired.json"
        args = ("ablate", path, "--format", "json")
        pair = json.loads(path.read_text())
        pair["after"]["rank"]["stages"]["dense"].reverse()
        path.write_text(json.dumps(pair))
        self.assertEqual(
            json.loads(self.run_cli(2, "unpaired", *args))["clusters"],
            {"unpaired": ["rank"]},
        )
        pair["after"]["rank"]["hits"] = ["private-id"]
        path.write_text(json.dumps(pair))
        out = self.run_cli(1, "HOLD", *args)
        self.assertNotIn("private-id", out)
        self.assertEqual(json.loads(out)["exit"], 1)

    def test_gain_cannot_cancel_loss_even_with_missing_context(self):
        folder = self.root / "pairs"
        self.generate(folder)
        path = folder / "changed.json"
        pair = json.loads(path.read_text())
        for q in pair["plan"]["questions"]:
            if q["id"] == "pack":
                q["valid"] = {"before": ["hours"], "after": ["hours"]}
        del pair["after"]["rank"]["context_ids"]
        path.write_text(json.dumps(pair))
        result = json.loads(self.run_cli(1, "HOLD", "ablate", path, "--format", "json"))
        self.assertEqual(result["slices"]["single"]["gains"], 1)
        self.assertEqual(result["clusters"]["fusion_miss"], ["pack"])
        self.assertEqual(result["clusters"]["missing_context"], ["rank"])
        self.assertEqual(result["clusters"]["rerank_loss"], ["rank"])

    def test_truncated_fusion_and_exact_reranked_pool(self):
        lexical = list("abcdefghij")
        dense = list("kjihgfedcb")
        allowed = {side: lexical + ["k"] for side in ("before", "after")}
        args = ("ablate", self.path, "--format", "json")

        def check(code, label, *options):
            self.path.write_text(json.dumps(pair))
            return json.loads(self.run_cli(code, label, *args, *options))

        def rows(keys):
            return [[key, i] for i, key in enumerate(keys, 1)]

        for constant, names in [
            (60, ["lexical", "dense", "rrf", "rerank"]),
            (0, ["words", "vec", "union", "cross"]),
        ]:
            options = [] if constant else ["--stages", *names, "--rrf-constant", "0"]
            scores = {
                key: sum(
                    1 / (constant + branch.index(key) + 1)
                    for branch in (lexical, dense)
                    if key in branch
                )
                for key in allowed["before"]
            }
            fused = sorted(scores, key=lambda key: (-scores[key], key))
            pool = fused[:5]
            stages = {
                names[0]: rows(lexical),
                names[1]: rows(dense),
                names[2]: [[key, scores[key]] for key in fused],
            }
            valid = {side: pool[:2] for side in allowed}
            q = {"id": "q", "text": "two facts", "match": "all", "valid": valid}
            before = {"hits": pool, "stages": stages}
            after = {"hits": pool, "stages": {**stages, names[3]: rows(pool)}}
            pair = {
                "plan": {"allowed": allowed, "k": 5, "protect_k": 2, "questions": [q]},
                "before": {"q": before},
                "after": {"q": after},
            }
            self.assertEqual(check(0, "PASS", *options)["slices"]["multi"]["paired"], 1)
            if options:
                check(2, "unpaired", *options[:-2])
                check(2, "INCONCLUSIVE", "--stages", "words", "words", "union", "cross")
            after["hits"] = pool[::-1]
            after["stages"][names[3]] = rows(after["hits"])
            check(1, "rerank_loss", *options)
            after["hits"] = pool[:-1] + [fused[5]]
            after["stages"][names[3]] = rows(after["hits"])
            check(2, "unpaired", *options)
            before["hits"] = after["hits"]
            check(2, "unpaired", *options)
            before["hits"] = after["hits"] = pool
            after["stages"][names[3]] = rows(pool)
            stages[names[2]] = after["stages"][names[2]] = stages[names[2]][:5]
            check(0, "PASS", *options)
            stages[names[2]][-1][0] = fused[5]
            check(2, "unpaired", *options)

    def test_observed_rank_loss_survives_partial_capture(self):
        folder = self.root / "pairs"
        self.generate(folder)
        for key, field in [("rank", "context_ids"), ("stable", "hits")]:
            pair = json.loads((folder / "changed.json").read_text())
            # Isolate a rank loss from the separate packing violation.
            pair["after"]["pack"] = pair["before"]["pack"]
            pair["after"][key][field] = None
            self.path.write_text(json.dumps(pair))
            for flags in ([], ["--plain"]):
                result = self.run_cli(1, "missing", "replay", self.path, *flags)
                self.assertIn("lost required evidence", result)
            self.run_cli(1, "HOLD", "report", self.path, self.root / key)
