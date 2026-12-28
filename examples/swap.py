"""Write four synthetic replay pairs to a new directory. No search service needed."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

QUESTIONS = {
    "night": (
        "Which gate takes night deliveries and what is the exception?",
        ["gate", "exception"],
    ),
    "returns": ("Where do I return a delivery?", ["desk"]),
    "fee": ("What is the delivery fee?", ["rate"]),
}


def observed(*hits):
    """The fictional application normally includes the first two passages."""
    return {"hits": list(hits), "context_ids": list(hits[:2])}


def pairs():
    before = {
        "night": observed("gate", "exception", "map"),
        "returns": observed("lobby", "map", "desk"),
        "fee": observed("rate", "map", "lobby"),
    }
    allowed = sorted({doc for row in before.values() for doc in row["hits"]})
    plan = {
        "k": 3,
        "protect_k": 2,
        "allowed": {"before": allowed, "after": allowed},
        "questions": [
            {
                "id": key,
                "text": text,
                "match": "all",
                "require_context": True,
                "valid": {"before": required, "after": required},
            }
            for key, (text, required) in QUESTIONS.items()
        ],
    }
    restored = {**before, "returns": observed("desk", "lobby", "map")}
    for name in ("switch", "restore", "clip", "unknown"):
        after = deepcopy(restored)
        if name == "switch":
            after["night"] = observed("gate", "map", "exception")
        elif name == "clip":
            after["night"]["context_ids"] = ["gate"]
        elif name == "unknown":
            del after["night"]["context_ids"]
        yield name, {"plan": plan, "before": before, "after": after}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    try:
        directory.mkdir()
    except FileExistsError:
        parser.error("choose a new directory")
    for name, pair in pairs():
        with (directory / f"{name}.json").open("x", encoding="utf-8") as output:
            json.dump(pair, output, indent=2)
            output.write("\n")
