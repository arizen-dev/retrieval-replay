"""Generate offline replay pairs with simulated orders and real fusion and packing.

Run python3 -ESB examples/compare.py NEW_DIR. The repair rolls back reranking.
"""

import argparse
import json
from copy import deepcopy
from pathlib import Path

BUDGET = 112
SEPARATOR = "\n\n"
PAGES = {
    "dock": "Hire boats at dock seven.",
    "permit": "Bring a boating permit.",
    "weather": "Wind may delay departures.",
    "bike": "Bike parking is beside the café.",
    "fee": "Bike lockers cost €3 per day.",
    "hours": "Café hours vary during festivals. See the notice board for holiday opening times.",
    "keys": "Return keys to reception.",
    "map": "Maps are free at reception.",
    "bus": "The last bus leaves at six.",
}
# Question, required IDs, simulated lexical, dense and reranked orders.
CASES = {
    "rank": (
        "Where do I hire a boat and what must I bring?",
        ["dock", "permit"],
        ["dock", "permit", "weather"],
        ["dock", "weather", "permit"],
        ["dock", "weather", "permit"],
    ),
    "pack": (
        "What is the daily bike locker fee?",
        ["fee"],
        ["bike", "hours", "fee"],
        ["bike", "fee", "hours"],
        ["hours", "fee", "bike"],
    ),
    "stable": (
        "Where do I return keys?",
        ["keys"],
        ["keys", "map", "bus"],
        ["keys", "bus", "map"],
        ["keys", "bus", "map"],
    ),
}


def rrf(lexical, dense):
    scores = {}
    for order in (lexical, dense):
        for rank, doc in enumerate(order, 1):
            scores[doc] = scores.get(doc, 0) + 1 / (60 + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def pack(hits):
    """Stop before the first overflowing whole page. Count two LF between pages."""
    context = []
    used = 0
    for doc in hits:
        used += len(PAGES[doc].encode("utf-8")) + (
            len(SEPARATOR.encode()) if context else 0
        )
        if used > BUDGET:
            break
        context.append(doc)
    return context


def capture(lexical, dense, reranked=None):
    # Simulated stages expose ordinal scores, never model confidence.
    def ordinal(order):
        return [(doc, len(order) - i) for i, doc in enumerate(order)]

    fusion = rrf(lexical, dense)
    stages = {
        "lexical": ordinal(lexical),
        "dense": ordinal(dense),
        "rrf": fusion,
    }
    hits = [doc for doc, _ in fusion]
    if reranked is not None:
        if sorted(hits) != sorted(reranked):
            raise ValueError("reranking changed the pool")
        stages["rerank"] = ordinal(reranked)
        hits = reranked
    return {"hits": hits, "context_ids": pack(hits), "stages": stages}


def pairs():
    questions, before, after = [], {}, {}
    for key, (text, required, lexical, dense, reranked) in CASES.items():
        questions.append(
            {
                "id": key,
                "text": text,
                "match": "all",
                "require_context": True,
                "valid": {"before": required, "after": required},
            }
        )
        before[key] = capture(lexical, dense)
        after[key] = capture(lexical, dense, reranked)
    plan = {
        "k": 3,
        "context_budget_bytes": BUDGET,
        "protect_k": 2,
        "allowed": {"before": list(PAGES), "after": list(PAGES)},
        "questions": questions,
    }
    changed = {"plan": plan, "before": before, "after": after}
    repaired = {"plan": plan, "before": before, "after": deepcopy(before)}
    missing = deepcopy(repaired)
    del missing["after"]["pack"]["context_ids"]
    negative = deepcopy(repaired)
    # A different baseline can pass alone but cannot verify this repair.
    negative["before"]["stable"] = capture(
        ["keys", "map", "bus"], ["keys", "map", "bus"]
    )
    return {
        "changed": changed,
        "repaired": repaired,
        "missing": missing,
        "negative": negative,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--budget",
        type=int,
        default=BUDGET,
        help="evidence bytes per question on both sides (default 112)",
    )
    args = parser.parse_args()
    if args.budget < 1:
        parser.error("budget must be positive")
    BUDGET = args.budget
    directory = args.directory
    try:
        directory.mkdir()
    except FileExistsError:
        parser.error("choose a new directory")
    for name, pair in pairs().items():
        with (directory / f"{name}.json").open("x", encoding="utf-8") as output:
            json.dump(pair, output, indent=2)
            output.write("\n")
