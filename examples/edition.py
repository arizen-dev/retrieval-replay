"""A caller-side content check for one fictional returns policy, before export."""

from copy import deepcopy

from retrieval_replay.checks import evaluate
from retrieval_replay.evidence import validate_pair

APPROVED = "Return the item within 30 days."
ORDERS = {"hybrid": ["rule", "help"], "reranked": ["help", "rule"]}


def review(order, captured):
    """Compare each ranking to its own unchanged baseline. Only wording varies."""
    observation = {"hits": order, "context_ids": order}
    pair = validate_pair(
        {
            "plan": {
                "k": 2,
                "protect_k": 2,
                "allowed": {s: order for s in ("before", "after")},
                "questions": [
                    {
                        "id": "returns",
                        "text": "When does the return period end?",
                        "valid": {"before": ["rule"], "after": ["rule"]},
                        "require_context": True,
                    }
                ],
            },
            "before": {"returns": observation},
            "after": {"returns": deepcopy(observation)},
        }
    )
    # The replay sees source IDs. Only the application can check its actual text.
    status = evaluate(pair)[0]
    if captured is None:
        return status, "UNKNOWN"
    return status, "PASS" if captured == APPROVED else "HOLD"


if __name__ == "__main__":
    for method, hits in ORDERS.items():
        for label, clause in (
            ("approved", APPROVED),
            ("changed", APPROVED.replace("30", "90")),
            ("unrecorded", None),
            ("restored", APPROVED),
        ):
            code, wording = review(hits, clause)
            print(f"{method} {label} | replay exit {code} | wording {wording}")
