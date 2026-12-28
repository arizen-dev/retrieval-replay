"""Public CLI acceptance for per-question evidence windows."""

import json

from support import CliCase


def pair(before="abcx", after="abxc"):
    question = {
        "id": "handover",
        "text": "Which records establish the handover?",
        "match": "all",
        "valid": {"before": list("abc"), "after": list("abc")},
    }
    return {
        "plan": {
            "k": 4,
            "protect_k": 3,
            "allowed": {side: list("abcx") for side in ("before", "after")},
            "questions": [question],
        },
        "before": {"handover": {"hits": list(before)}},
        "after": {"handover": {"hits": list(after)}},
    }


class MultiEvidence(CliCase):
    def replay(self, data, code, reason):
        self.path.write_text(json.dumps(data))
        for opts in ([], ["--plain"]):
            with self.subTest(mode=opts or "detailed"):
                output = self.run_cli(code, reason, "replay", self.path, *opts)
                self.assertIn(("PASS", "HOLD", "INCONCLUSIVE")[code] + " |", output)
                self.assertNotIn("DO_NOT_PRINT", output)

    def test_loss_with_unchanged_first(self):
        self.replay(pair(), 1, "lost required evidence")

    def test_partial_swap_keeps_count_but_loses_one_id(self):
        # Both windows contain two required IDs. Gaining c cannot replace b.
        self.replay(pair("abxc", "axcb"), 1, "lost required evidence")

    def test_repair_and_reordered_set(self):
        data = pair("abxc", "acbx")
        data["plan"]["questions"][0]["valid"]["after"] = list("cab")
        self.replay(data, 0, "PASS | no new loss")

    def test_missing_ranks(self):
        data = pair()
        data["after"]["handover"]["hits"] = None
        self.replay(data, 2, "missing ranks for after/handover")

    def test_scope(self):
        data = pair()
        data["after"]["handover"]["hits"][-1] = "DO_NOT_PRINT"
        self.replay(data, 1, "after/handover: source outside allowlist")
        data = pair()
        data["plan"]["allowed"]["after"].remove("c")
        self.replay(data, 2, "required IDs outside plan scope")

    def test_invalid_configuration(self):
        for match, old, new, window in [
            ("all", "", "", 3),
            ("all", "abc", "abx", 3),
            ("all", "abc", "abc", 2),
            ("all", "ab", "ab", None),
            ("all", "abc", "abc", 5),
            ("some", "abc", "abc", 3),
        ]:
            with self.subTest(match=match, old=old, new=new, window=window):
                data = pair()
                plan = data["plan"]
                if window is None:
                    del plan["protect_k"]
                else:
                    plan["protect_k"] = window
                plan["questions"][0].update(
                    match=match, valid={"before": list(old), "after": list(new)}
                )
                self.replay(data, 2, "INCONCLUSIVE |")

    def test_single_required_id_fits_default_window(self):
        data = pair()
        del data["plan"]["protect_k"]
        data["plan"]["questions"][0]["valid"] = {"before": ["a"], "after": ["a"]}
        self.replay(data, 0, "PASS | no new loss")

    def test_legacy_alternatives(self):
        data = pair()
        question = data["plan"]["questions"][0]
        del question["match"]
        self.replay(data, 0, "PASS | no new loss")
        question["match"] = "any"
        self.replay(data, 0, "PASS | no new loss")
