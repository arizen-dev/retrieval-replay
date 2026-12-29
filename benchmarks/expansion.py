"""Predeclared expansion policies on the README navigation split."""

import argparse
import hashlib
import io
import json
import re
import sqlite3
from contextlib import closing, redirect_stdout
from fractions import Fraction
from pathlib import Path

from compare import TARGETS, index_guides, search

from retrieval_replay.cli import main

SPLIT = "2c201124f86e2ec35e08ebfc99b304747430c7dd9b4c3cf31f5e72d50133b865"
STOP = {"and", "the", "a", "an", "to", "of", "when", "is", "its"}


def normalize(text):
    return " ".join(t for t in re.findall("[a-z0-9]+", text.lower()) if t not in STOP)


def split():
    readme = Path(__file__).resolve().parents[1] / "README.md"
    links = re.findall(
        r"\[([^\]\n]+)\]\(docs/([a-z-]+)\.md(?:#[^)]*)?\)",
        readme.read_text(encoding="utf-8"),
    )
    seen = {normalize(q) for qs in TARGETS.values() for q in qs}
    rows = []
    for text, destination in links:
        query = normalize(text)
        if query and query not in seen:
            rows.append((text, destination))
            seen.add(query)
    raw = json.dumps(rows, separators=(",", ":")).encode()
    if hashlib.sha256(raw).hexdigest() != SPLIT:
        raise ValueError(
            "navigation split changed; review the source links before ranking"
        )
    return rows


def retrieve(db, headings, query):
    """Reuse the first search in both routes. No destination is passed here."""
    first = search(db, query, True, limit=1)
    if first and set(query.split()) <= headings[first[0]]:
        return first, None
    return first, search(db, query, False, limit=1)


def score(links, observations, costs):
    """One observed search can serve several policies. Charge each route separately."""
    wrong, blank, lookup = costs
    table = {}
    for route in ("cheap", "empty_only", "selective"):
        calls = misses = blanks = losses = 0
        for (_, target), (first, retry) in zip(links, observations, strict=True):
            expand = (route == "empty_only" and not first) or (
                route == "selective" and retry is not None
            )
            if expand and retry is None:
                raise ValueError("missing retry observation")
            calls += 1 + expand
            hits = (retry or first) if expand else first
            blanks += not hits
            misses += bool(hits) and hits != [target]
            losses += first == [target] and hits != first
        table[route] = {
            "calls": calls,
            "blank": blanks,
            "wrong": misses,
            "correct": len(links) - blanks - misses,
            "losses": losses,
            "cost": misses * wrong + blanks * blank + calls * lookup,
        }
    base = table["cheap"]
    for row in table.values():
        extra = row["wrong"] - base["wrong"]
        saved = (base["blank"] - row["blank"]) * blank - (
            row["calls"] - base["calls"]
        ) * lookup
        row["saving"] = base["cost"] - row["cost"]
        row["wrong_break_even"] = str(Fraction(saved, extra)) if extra else None
        row["cheaper_when_wrong"] = (
            "below" if extra > 0 else "above" if extra < 0 else "independent"
        )
    eligible = [name for name, row in table.items() if not row["losses"]]
    return table, min(eligible, key=lambda name: table[name]["cost"])


def run(root, costs=(20, 10, 1)):
    links = split()
    root.mkdir(mode=0o700)
    declaration = {
        "split": SPLIT,
        "policies": ["cheap", "empty_only", "selective"],
        "correct": 0,
        "wrong": costs[0],
        "blank": costs[1],
        "lookup": costs[2],
    }
    (root / "costs.json").write_text(json.dumps(declaration, indent=2))
    with closing(sqlite3.connect(":memory:")) as db:
        index_guides(db)
        headings = {
            name: set(normalize(text).split())
            for name, text in db.execute("SELECT source, headings FROM guides")
        }
        observations = [retrieve(db, headings, normalize(text)) for text, _ in links]

    plan = {
        "k": 1,
        "protect_k": 1,
        "allowed": {side: sorted(headings) for side in ("before", "after")},
        "questions": [],
    }
    counts = {
        "gain": [],
        "loss": [],
        "displaced": [],
        "new_empty": [],
        "retried": [],
        "before_empty": [],
        "after_empty": [],
    }
    before_total = after_total = 0
    with (
        (root / "before.jsonl").open("x") as left,
        (root / "after.jsonl").open("x") as right,
        (root / "calls.jsonl").open("x") as trace,
    ):
        for i, ((text, target), (before, retry)) in enumerate(
            zip(links, observations, strict=True)
        ):
            key = f"q{i}"
            after = retry or before
            plan["questions"].append(
                {
                    "id": key,
                    "text": text,
                    "valid": {s: [target] for s in ("before", "after")},
                }
            )
            for stream, hits in ((left, before), (right, after)):
                print(json.dumps({"id": key, "hits": hits}), file=stream)
            print(
                json.dumps(
                    {
                        "id": key,
                        "query": normalize(text),
                        "first": before,
                        "retry": retry,
                    }
                ),
                file=trace,
            )
            old, new = before == [target], after == [target]
            before_total += old
            after_total += new
            for name, condition in {
                "gain": new and not old,
                "loss": old and not new,
                "displaced": before and before != after,
                "new_empty": before and not after,
                "retried": retry is not None,
                "before_empty": not before,
                "after_empty": not after,
            }.items():
                if condition:
                    counts[name].append(key)

    (root / "plan.json").write_text(json.dumps(plan, indent=2))
    with redirect_stdout(io.StringIO()) as output:
        code = main(
            [
                "diff",
                str(root / "before.jsonl"),
                str(root / "after.jsonl"),
                "--plan",
                str(root / "plan.json"),
            ]
        )
    (root / "diff.txt").write_text(output.getvalue())
    if code != int(bool(counts["loss"] or counts["new_empty"])):
        raise RuntimeError("inspect diff.txt for an unexpected comparison")
    table, choice = score(links, observations, costs)
    n = len(links)
    print(
        json.dumps(
            {
                "questions": n,
                "cheap_calls": n,
                "selective_calls": n + len(counts["retried"]),
                "cheap_correct": before_total,
                "selective_correct": after_total,
                **counts,
                "diff": "HOLD" if code else "PASS",
                "costs": declaration,
                "matrix": table,
                "choice": choice,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--costs",
        nargs=3,
        type=int,
        default=(20, 10, 1),
        metavar=("WRONG", "BLANK", "LOOKUP"),
        help="nonnegative integer units, default 20 10 1",
    )
    args = parser.parse_args()
    if min(args.costs) < 0:
        parser.error("costs must be nonnegative")
    run(args.directory, args.costs)
