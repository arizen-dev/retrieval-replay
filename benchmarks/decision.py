"""One fixed navigation target per query, one hit, one search per route."""

import argparse
import io
import json
import sqlite3
from contextlib import closing, redirect_stdout
from pathlib import Path

from compare import TARGETS, index_guides, search

from retrieval_replay.cli import main

FLOOR = 16


def produce(root):
    queries = [(q, name) for name, qs in TARGETS.items() for q in qs]
    plan = {
        "k": 1,
        "protect_k": 1,
        "allowed": {s: list(TARGETS) for s in ("before", "after")},
        "questions": [
            {"id": f"q{i}", "text": q, "valid": {"before": [name], "after": [name]}}
            for i, (q, name) in enumerate(queries)
        ],
    }
    (root / "plan.json").write_text(json.dumps(plan, indent=2))
    with closing(sqlite3.connect(":memory:")) as db:
        index_guides(db)
        for name, headings in (
            ("full", False),
            ("headings", True),
            ("restore", False),
            ("repeat", True),
        ):
            with (root / f"{name}.jsonl").open("x") as stream:
                for q in plan["questions"]:
                    hits = search(db, q["text"], headings, limit=1)
                    print(json.dumps({"id": q["id"], "hits": hits}), file=stream)
    for name in ("headings", "repeat"):
        lines = (root / f"{name}.jsonl").read_text().splitlines(keepends=True)
        (root / f"{name}-gap.jsonl").write_text("".join(lines[1:]))


def read(path):
    hits = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if row["id"] in hits:
            raise ValueError("duplicate observation")
        hits[row["id"]] = row["hits"]
    return hits


def direct(plan, before, after):
    """For the fixed producer only. Missing rows leave a range for coverage."""
    pairs = {"gain": [], "loss": [], "miss": [], "kept": [], "unknown": []}
    empty = []
    covered = unseen = 0
    for q in plan["questions"]:
        key, target = q["id"], q["valid"]["after"]
        old, new = before.get(key), after.get(key)
        covered += new == target
        unseen += new is None
        if old is None or new is None:
            pairs["unknown"].append(key)
            continue
        if old and not new:
            empty.append(key)
        if old == target:
            bucket = "kept" if new == target else "loss"
        else:
            bucket = "gain" if new == target else "miss"
        pairs[bucket].append(key)
    floor = (
        "PASS"
        if covered >= FLOOR
        else "HOLD"
        if covered + unseen < FLOOR
        else "UNKNOWN"
    )
    protection = (
        "HOLD" if pairs["loss"] or empty else "UNKNOWN" if pairs["unknown"] else "PASS"
    )
    decision = "HOLD" if "HOLD" in (floor, protection) else protection
    return dict(
        **pairs,
        new_empty=empty,
        covered=covered,
        unseen=unseen,
        floor=floor,
        protection=protection,
        decision=decision,
    )


def run(root):
    root.mkdir(mode=0o700)
    produce(root)
    plan = root / "plan.json"
    cases = [
        ("changed", "full", "headings"),
        ("restored", "full", "restore"),
        ("repeat", "headings", "repeat"),
        ("unknown", "headings", "repeat-gap"),
        ("conflict", "full", "headings-gap"),
    ]
    for name, left, right in cases:
        before, after = (root / f"{side}.jsonl" for side in (left, right))
        result = direct(json.loads(plan.read_text()), read(before), read(after))
        with redirect_stdout(io.StringIO()) as output:
            code = main(["diff", str(before), str(after), "--plan", str(plan)])
        (root / f"{name}.txt").write_text(output.getvalue())
        result["diff"] = ["PASS", "HOLD", "INCONCLUSIVE"][code]
        print(json.dumps({"case": name, **result}))
        expected = "INCONCLUSIVE" if result["unknown"] else result["protection"]
        if result["diff"] != expected:
            raise RuntimeError(f"unexpected diff result for {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    run(parser.parse_args().directory)
