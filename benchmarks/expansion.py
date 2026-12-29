"""One predeclared expansion policy on the README navigation split."""

import argparse
import hashlib
import io
import json
import re
import sqlite3
from contextlib import closing, redirect_stdout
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


def run(root):
    links = split()
    root.mkdir(mode=0o700)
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
                "choice": "selective"
                if not code and after_total > before_total
                else "cheap",
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    run(parser.parse_args().directory)
