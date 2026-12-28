"""Compare two whole-passage packers on the same synthetic rankings.

Run python3 -ESB examples/packing.py NEW_DIR. Both pairs start from prefix
packing. The .txt files are exact evidence bytes, without a trailing newline.
"""

import argparse
import json
from pathlib import Path

BUDGET = 112
PAGES = {
    "return": "Return items within 30 days.",
    "hours": "The café opens every day from 08:00 to 18:00 except bank holidays.",
    "engraved": "Engraved items are final sale.",
    "refund": "Refunds over €50 require a signed receipt from the original shop.",
    "gift": "Gifts are exempt.",
    "pickup": "Collect parcels at counter B.",
    "photo": "Bring photo ID.",
}
# Question, ordered hits and independent evidence requirements.
CASES = {
    "returns": (
        "Can I return an engraved item after ten days?",
        ["return", "hours", "engraved"],
        ["return", "engraved"],
    ),
    "gifts": (
        "What receipt rule covers a €60 refund and how do gifts differ?",
        ["hours", "refund", "gift"],
        ["refund", "gift"],
    ),
    "parcels": (
        "Where do I collect a parcel and what ID do I need?",
        ["pickup", "photo"],
        ["pickup", "photo"],
    ),
}


def pack(hits, policy):
    """Count the ID header, UTF-8 body and one LF between retained blocks."""
    if policy not in ("prefix", "skip"):
        raise ValueError("unknown packing policy")
    evidence = b""
    for doc in hits:
        block = f"[{doc}] {PAGES[doc]}".encode()
        candidate = evidence + (b"\n" if evidence else b"") + block
        if len(candidate) > BUDGET:
            if policy == "prefix":
                break
            continue
        evidence = candidate
    return evidence


def context_ids(evidence):
    # Match complete serialized blocks, so a clipped body cannot earn its ID.
    blocks = {f"[{doc}] {body}".encode(): doc for doc, body in PAGES.items()}
    return [blocks[line] for line in evidence.split(b"\n")] if evidence else []


def export(directory):
    directory.mkdir()
    plan = {
        "k": 3,
        "protect_k": 3,
        "context_budget_bytes": BUDGET,
        "allowed": {side: list(PAGES) for side in ("before", "after")},
        "questions": [],
    }
    captures = {"prefix": {}, "skip": {}}
    for key, (question, hits, required) in CASES.items():
        plan["questions"].append(
            {
                "id": key,
                "text": question,
                "match": "all",
                "require_context": True,
                "valid": {"before": required, "after": required},
            }
        )
        for policy, rows in captures.items():
            evidence = pack(hits, policy)
            (directory / f"{policy}-{key}.txt").write_bytes(evidence)
            rows[key] = {"hits": hits, "context_ids": context_ids(evidence)}
    for policy, rows in captures.items():
        pair = {"plan": plan, "before": captures["prefix"], "after": rows}
        with (directory / f"{policy}.json").open("x", encoding="utf-8") as file:
            json.dump(pair, file, indent=2, ensure_ascii=False)
            file.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    try:
        export(parser.parse_args().directory)
    except FileExistsError:
        parser.error("choose a new directory")
