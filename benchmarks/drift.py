"""Measure what stable local IDs hide when a guide or a cache partition changes."""

import io
import json
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing, redirect_stdout
from pathlib import Path
from time import perf_counter

from retrieval_replay.cli import main

if __package__:
    from .compare import TARGETS
else:
    from compare import TARGETS

TENANTS = ("east", "west")
QUERIES = [(text, doc) for doc, texts in TARGETS.items() for text in texts]


def index(db, tenant, docs):
    db.execute("DELETE FROM guides WHERE tenant=?", (tenant,))
    for name, body in docs.items():
        headings = "\n".join(
            line for line in body.decode().splitlines() if line.startswith("#")
        )
        db.execute("INSERT INTO guides VALUES(?,?,?,?)", (tenant, name, headings, body))


def lookup(db, tenant, text):
    return db.execute(
        "SELECT tenant,source,body FROM guides WHERE guides MATCH ? AND tenant=? "
        "ORDER BY rank,source LIMIT 1",
        (" OR ".join(text.split()), tenant),
    ).fetchone()


def deliver(tenant, hit, current):
    """A complete current mapping is the permitted source set. None is unavailable."""
    if hit is None:
        return "empty", []
    owner, name, body = hit
    if owner != tenant:
        return "wrong_tenant", []
    if current is None:
        return "unknown", []
    if name not in current:
        return "withdrawn", []
    if current[name] != body:
        return "stale", []
    return "current", [name]


def snapshot(db, shared=False):
    cache = {}
    rows = {}
    calls = 0
    for tenant in TENANTS:
        for i, (query, _) in enumerate(QUERIES):
            key = query if shared else (tenant, query)
            if key not in cache:
                cache[key] = lookup(db, tenant, query)
                calls += 1
            rows[tenant, i] = cache[key]
    return rows, calls


def rank_control(root, baseline, candidate):
    """Run real diff per reader on local IDs only. Suppress all raw reports."""
    codes = []
    for tenant in TENANTS:
        for filename, rows in (("before", baseline), ("after", candidate)):
            with (root / filename).open("w") as out:
                for i in range(len(QUERIES)):
                    row = rows[tenant, i]
                    print(
                        json.dumps({"id": f"q{i}", "hits": [row[1]] if row else []}),
                        file=out,
                    )
        with redirect_stdout(io.StringIO()):
            code = main(
                [
                    "diff",
                    str(root / "before"),
                    str(root / "after"),
                    "--plan",
                    str(root / "plan"),
                ]
            )
        codes.append(("PASS", "HOLD", "INCONCLUSIVE")[code])
    return codes


def benchmark(root):
    docs = Path(__file__).resolve().parents[1] / "docs"
    original = {key: (docs / f"{key}.md").read_bytes() for key in TARGETS}
    live = {tenant: original.copy() for tenant in TENANTS}
    plan = {
        "k": 1,
        "allowed": {s: list(original) for s in ("before", "after")},
        "questions": [
            {
                "id": f"q{i}",
                "text": text,
                "valid": {s: [target] for s in ("before", "after")},
            }
            for i, (text, target) in enumerate(QUERIES)
        ],
    }
    (root / "plan").write_text(json.dumps(plan))
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            "CREATE VIRTUAL TABLE guides USING fts5(tenant UNINDEXED, source UNINDEXED, headings, body UNINDEXED)"
        )
        for tenant in TENANTS:
            index(db, tenant, live[tenant])
        baseline, _ = snapshot(db)
        for case in (
            "clean",
            "missed_update",
            "rebuilt",
            "shared_cache",
            "partitioned",
            "withdrawn",
            "unavailable",
        ):
            if case == "missed_update":
                sentence = b"A missing ID contributes zero."
                if original["search"].count(sentence) != 1:
                    raise ValueError("review the source paragraph")
                live["east"]["search"] = original["search"].replace(sentence, b"")
            elif case == "rebuilt":
                index(db, "east", live["east"])
            elif case == "withdrawn":
                del live["east"]["search"]
            start = perf_counter()
            rows, calls = snapshot(db, shared=case == "shared_cache")
            counts = Counter()
            failures = {}
            for (tenant, i), hit in rows.items():
                current = (
                    None if case == "unavailable" and tenant == "east" else live[tenant]
                )
                status, _ = deliver(tenant, hit, current)
                counts[status] += 1
                if status not in ("empty", "current"):
                    failures[f"{tenant}/q{i}"] = status
            elapsed = perf_counter() - start
            yield {
                "case": case,
                "requests": len(rows),
                "fts_calls": calls,
                "rank_only": rank_control(root, baseline, rows),
                "delivery": "HOLD"
                if set(failures.values()) - {"unknown"}
                else "INCONCLUSIVE"
                if failures
                else "PASS",
                "counts": counts,
                "failures": failures,
                "lookup_check_ms": round(elapsed * 1000, 3),
            }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        for result in benchmark(Path(folder)):
            print(json.dumps(result))
