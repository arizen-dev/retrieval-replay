"""Constructed rankings. Each ID identifies one edition of a source."""


def fixture(case):
    allowed = ["badge-v1", "badge-v2", "visitors", "deposit", "lockers"]

    def question(key, text, before, after):
        return {
            "id": key,
            "text": text,
            "valid": {"before": [before], "after": [after]},
        }

    plan = {
        "k": 2,
        "allowed": {"before": allowed, "after": allowed},
        "questions": [
            question("badge", "Where do I replace a badge?", "badge-v1", "badge-v2"),
            question("fee", "What is the locker deposit?", "deposit", "deposit"),
        ],
    }
    hits = ["badge-v2", "visitors"] if case == "repaired" else ["visitors", "badge-v2"]
    return {
        "plan": plan,
        "before": {
            "badge": {"hits": ["badge-v1", "visitors"]},
            "fee": {"hits": ["lockers", "deposit"]},
        },
        "after": {
            "badge": {
                "hits": None if case == "missing" else hits,
                "stages": {"candidates": [["badge-v2", 0.9], ["visitors", 0.7]]},
            },
            "fee": {"hits": ["deposit", "lockers"]},
        },
    }
