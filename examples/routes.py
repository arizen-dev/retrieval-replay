"""Compare four ways to supply evidence from this checkout. No model or network."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# A supplied record key is optional. Search phrases are quoted by the caller.
REQUESTS = {
    "format": ("jsonl", "file"),
    "empty": (None, "hits"),
    "scale": (None, "named scale"),
}
# Used only after each route has built its packet.
REQUIRED = {
    "format": {"jsonl"},
    "empty": {"hits"},
    "scale": {"scores", "calibration"},
}
ROUTES = ("key", "whole", "rank", "follow")
LINK = "(../ARCHITECTURE.md#retrieval-signals)"


def paragraph(path, start):
    parts = (ROOT / path).read_text(encoding="utf-8").split("\n\n")
    (found,) = [p for p in parts if p.startswith(start)]
    return found.strip()


def permitted(include_scale=True):
    guide = "docs/usage.md"
    records = {
        "jsonl": paragraph(guide, "Each file may contain"),
        "hits": paragraph(guide, 'Use `"hits": null`'),
        "scores": paragraph(guide, "[Final scores]"),
        "signals": paragraph(guide, "Add `--signals`"),
    }
    if include_scale:
        records["calibration"] = paragraph("ARCHITECTURE.md", "Native rows can name")
    return records


def retrieve(db, records, route, key, phrase, calls):
    if route == "key":
        if key is None:
            return [], 0
        return [key] if key in records else [], 1
    if route == "whole":
        return list(records), 1

    row = db.execute(
        "SELECT id FROM passages WHERE passages MATCH ? ORDER BY rank, id LIMIT 1",
        ('"' + phrase.replace('"', '""') + '"',),
    ).fetchone()
    if row is None:
        return [], 1
    hit = row[0]
    # Only this exact local reference has a tool mapping. Never open arbitrary URLs.
    if route == "follow" and calls >= 2 and LINK in records[hit]:
        return [hit, "calibration"] if "calibration" in records else [hit], 2
    return [hit], 1


def compare(records, budget, calls):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE passages USING fts5(id UNINDEXED, body)")
        db.executemany("INSERT INTO passages VALUES (?, ?)", records.items())
        for name, (key, phrase) in REQUESTS.items():
            for route in ROUTES:
                ids, used = retrieve(db, records, route, key, phrase, calls)
                size = len("\n".join(records[i] for i in ids).encode("utf-8"))
                # Refuse the packet intact rather than clipping a rule.
                sent = ids if size <= budget else []
                found = len(REQUIRED[name].intersection(sent))
                total = len(REQUIRED[name])
                if size > budget:
                    status = "OVER"
                elif found == total:
                    status = "COMPLETE"
                else:
                    status = "MISSING"
                yield (
                    name,
                    route,
                    used,
                    size,
                    f"{found}/{total}",
                    status,
                    ",".join(sent) or "-",
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bytes", type=int, default=800, help="packet budget per request"
    )
    parser.add_argument("--calls", type=int, choices=(1, 2), default=2)
    parser.add_argument(
        "--without-scale", action="store_true", help="exclude the calibration record"
    )
    args = parser.parse_args()
    if args.bytes < 0:
        parser.error("--bytes must be nonnegative")
    print("request route calls proposed_bytes evidence status delivered")
    rows = list(compare(permitted(not args.without_scale), args.bytes, args.calls))
    for row in rows:
        print(*row)
    print("Simplest complete option per request in this replay")
    for name in REQUESTS:
        pick = next(
            (
                route
                for request, route, _, _, _, status, _ in rows
                if request == name and status == "COMPLETE"
            ),
            "abstain",
        )
        print(name, pick)


if __name__ == "__main__":
    main()
