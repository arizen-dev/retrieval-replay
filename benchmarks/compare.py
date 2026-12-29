"""Measure two local checks against the same freshly retrieved document IDs."""

import argparse
import io
import json
import resource
import sqlite3
import sys
import tempfile
from collections import Counter
from contextlib import closing, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import UUID

from retrieval_replay.cli import main

# Fixed navigation targets, independent of either ranking.
TARGETS = {
    "chunking": ("section boundary", "split overlap"),
    "cross-encoders": ("cross encoder scorer", "ordering assembly"),
    "field-guide": ("decision worksheet", "same score different questions"),
    "map": ("learn baseline", "diagnose failure"),
    "operations": ("trace exact lines", "rejudge source"),
    "optimization": ("comparison experiment", "recipe constraints"),
    "paths": ("vehicle bulletin", "traversal lookup"),
    "query-planning": ("rewrite constraints", "budget operation"),
    "search": ("fusion decision", "embedding migration"),
    "usage": ("jsonl plan", "haystack capture"),
}


def search(db, query, headings_only, limit=3):
    terms = " OR ".join(query.split())
    match = f"headings : ({terms})" if headings_only else terms
    rows = db.execute(
        "SELECT source FROM guides WHERE guides MATCH ? ORDER BY rank, source LIMIT ?",
        (match, limit),
    )
    return [row[0] for row in rows]


def index_guides(db):
    docs = Path(__file__).resolve().parents[1] / "docs"
    db.execute(
        "CREATE VIRTUAL TABLE guides USING fts5(source UNINDEXED, headings, body)"
    )
    for name in TARGETS:
        lines = (docs / f"{name}.md").read_text(encoding="utf-8").splitlines()
        headings = [line for line in lines if line.startswith("#")]
        body = [line for line in lines if not line.startswith("#")]
        db.execute(
            "INSERT INTO guides VALUES(?,?,?)",
            (name, "\n".join(headings), "\n".join(body)),
        )


def produce(root):
    queries = [(q, name) for name, qs in TARGETS.items() for q in qs]
    batches = []
    with closing(sqlite3.connect(":memory:")) as db:
        index_guides(db)
        for start in range(0, 10000, 100):
            questions = []
            captures = {"before": [], "after": []}
            for i in range(start, start + 100):
                text, target = queries[i % len(queries)]
                key = f"q{i}"
                questions.append(
                    {"id": key, "text": text, "valid": {s: [target] for s in captures}}
                )
                for side, records in captures.items():
                    candidate = side == "after"
                    started = datetime.now(UTC).isoformat()
                    hits = search(db, text, candidate)
                    uid = str(UUID(int=2 * i + 1 + candidate))
                    records.append(
                        json.dumps(
                            {
                                "id": uid,
                                "trace_id": uid,
                                "name": "fts5",
                                "start_time": started,
                                "end_time": datetime.now(UTC).isoformat(),
                                "run_type": "retriever",
                                "status": "success",
                                "inputs": {"query": text},
                                "extra": {"metadata": {"question_id": key}},
                                "outputs": {"documents": [{"id": hit} for hit in hits]},
                            }
                        )
                    )
            plan = root / f"{start}.json"
            plan.write_text(
                json.dumps(
                    {
                        "k": 3,
                        "protect_k": 3,
                        "allowed": {s: list(TARGETS) for s in captures},
                        "questions": questions,
                    }
                )
            )
            before, after = (root / f"{start}-{side}.jsonl" for side in captures)
            for path, rows in zip((before, after), captures.values()):
                path.write_text("\n".join(rows) + "\n")
            batches.append((plan, before, after))
    return batches


def plain(plan, before, after):
    """Independent, limited to this producer's single-target top-three plans."""

    def read(path):
        result = {}
        for line in path.read_text().splitlines():
            row = json.loads(line)
            key = row["extra"]["metadata"]["question_id"]
            if key in result:
                raise ValueError("duplicate observation")
            result[key] = [d["id"] for d in row["outputs"]["documents"]]
        return result

    a, b = read(before), read(after)
    rows = {}
    for q in json.loads(plan.read_text())["questions"]:
        key = q["id"]
        (target,) = q["valid"]["before"]
        old, new = a[key], b[key]
        first = old[:1] == [target]
        now = new[:1] == [target]
        lost = (
            (first and not now)
            or (target in old and target not in new)
            or (old and not new)
        )
        label = (
            "HOLD" if lost else "GAIN" if now and not first else "OK" if now else "MISS"
        )
        rows[key] = (
            label,
            *(hits.index(target) + 1 if target in hits else 0 for hits in (old, new)),
        )
    return rows, int(any(row[0] == "HOLD" for row in rows.values()))


def replay(plan, before, after):
    with redirect_stdout(io.StringIO()) as out:
        code = main(
            [
                "diff",
                str(before),
                str(after),
                "--plan",
                str(plan),
                "--format",
                "langsmith",
            ]
        )
    rows = {}
    for line in out.getvalue().splitlines():
        if line.startswith(("OK q", "HOLD q", "GAIN q", "MISS q")):
            label, key = line.split(" | ")[0].split()
            ranks = line.rsplit(" | rank ", 1)[1].split(" -> ")
            if key in rows:
                raise ValueError("duplicate CLI observation")
            rows[key] = (label, *(0 if r == "-" else int(r) for r in ranks))
    return rows, code


def measure(root):
    start = perf_counter()
    batches = produce(root)
    times = {"producer": perf_counter() - start, "plain": 0.0, "replay": 0.0}
    labels = {"plain": Counter(), "replay": Counter()}
    mismatches = unresolved = batch_errors = held = 0
    ranks = Counter()
    for i, batch in enumerate(batches):
        outputs = {}
        for check in (plain, replay) if i % 2 == 0 else (replay, plain):
            start = perf_counter()
            rows, _code = outputs[check.__name__] = check(*batch)
            times[check.__name__] += perf_counter() - start
            labels[check.__name__].update(row[0] for row in rows.values())
        (control, expected), (actual, exit_code) = outputs["plain"], outputs["replay"]
        held += exit_code == 1
        batch_errors += expected != exit_code
        keys = {f"q{n}" for n in range(i * 100, i * 100 + 100)}
        unresolved += len(keys - (control.keys() & actual.keys()))
        mismatches += sum(
            control.get(k) != actual.get(k) for k in control.keys() | actual.keys()
        )
        for _, old, new in control.values():
            ranks["first_before"] += old == 1
            ranks["first_after"] += new == 1
            ranks["present_before"] += old > 0
            ranks["present_after"] += new > 0
            ranks["absent_both"] += old == new == 0
            ranks["lost_first"] += old == 1 and new != 1
            ranks["lost_membership"] += old > 0 and new == 0
    print(
        json.dumps(
            {
                "python": sys.version.split()[0],
                "sqlite": sqlite3.sqlite_version,
                "batches": len(batches),
                "held_batches": held,
                "pairs": len(batches) * 100,
                "unique_queries": len({q for qs in TARGETS.values() for q in qs}),
                "rows": labels,
                "ranks": ranks,
                "row_discrepancies": mismatches,
                "batch_discrepancies": batch_errors,
                "unresolved": unresolved,
                "seconds": {k: round(v, 4) for k, v in times.items()},
                "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            }
        )
    )
    if mismatches or unresolved or batch_errors:
        raise SystemExit(1)


if __name__ == "__main__":
    if not sys.platform.startswith("linux"):
        raise SystemExit("Peak RSS units here require Linux")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--save", type=Path, help="retain plans and captures in a new directory"
    )
    args = parser.parse_args()
    if args.save:
        args.save.mkdir(mode=0o700)
        measure(args.save)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            measure(Path(tmp))
