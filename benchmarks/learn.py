"""Generate offline captures from the checked-out guides. No provider clients."""

import argparse
import json
import re
import sqlite3
import time
from collections import Counter
from contextlib import closing
from math import hypot
from pathlib import Path
from uuid import uuid4

from compare import index_guides, search

ROOT = Path(__file__).resolve().parents[1]
QUOTE = "A missing ID contributes zero."
QUERY = "reciprocal rank fusion"


def save(path, data):
    path.write_text(json.dumps(data) + "\n", encoding="utf-8")


def formats(root, side, hits, started):
    """Serialize actual local results in the adapter input layouts."""
    ended = time.time_ns()
    metadata = {"question_id": "map"}
    save(root / f"{side}.jsonl", {"id": "map", "hits": hits})
    save(
        root / f"{side}-llamaindex.jsonl",
        {
            "class_name": "RetrievalEndEvent",
            "tags": metadata,
            "str_or_query_bundle": "system map",
            "nodes": [{"node": {"id_": hit}} for hit in hits],
        },
    )
    uid = uuid4()
    save(
        root / f"{side}-langsmith.jsonl",
        {
            "id": str(uid),
            "trace_id": str(uid),
            "name": "fts5",
            "run_type": "retriever",
            "start_time": started / 1e9,
            "end_time": ended / 1e9,
            "status": "success",
            "extra": {"metadata": metadata},
            "outputs": {"documents": [{"id": x} for x in hits]},
        },
    )
    save(
        root / f"{side}-openai.jsonl",
        {
            "object": "response",
            "id": "resp_" + side,
            "model": "local-fts5",
            "created_at": started / 1e9,
            "tool_choice": "auto",
            "tools": [],
            "parallel_tool_calls": False,
            "metadata": metadata,
            "status": "completed",
            "output": [
                {
                    "type": "file_search_call",
                    "id": "fs_" + side,
                    "queries": ["system map"],
                    "status": "completed",
                    "results": [{"file_id": x} for x in hits],
                }
            ],
        },
    )
    values = {"openinference.span.kind": "RETRIEVER", "metadata": json.dumps(metadata)}
    values.update(
        {f"retrieval.documents.{i}.document.id": x for i, x in enumerate(hits)}
    )
    attrs = [{"key": k, "value": {"stringValue": v}} for k, v in values.items()]
    span = {
        "name": "fts5",
        "traceId": uid.hex,
        "spanId": uid.hex[:16],
        "startTimeUnixNano": str(started),
        "endTimeUnixNano": str(ended),
        "attributes": attrs,
    }
    save(
        root / f"{side}-otlp.jsonl",
        {"resourceSpans": [{"scopeSpans": [{"spans": [span]}]}]},
    )


def cosine(text, query):
    def grams(s):
        return Counter(s[i : i + 3] for i in range(len(s) - 2))

    a, b = grams(text.lower()), grams(query)
    return sum(a[k] * v for k, v in b.items()) / (
        hypot(*a.values()) * hypot(*b.values())
    )


def hybrid(db, docs):
    bm25 = search(db, QUERY, False)
    scores = {name: cosine(text, QUERY) for name, text in docs.items()}
    vector = sorted(scores, key=lambda x: (-scores[x], x))[:3]
    fused: Counter[str] = Counter()
    for order in (bm25, vector):
        for i, key in enumerate(order, 1):
            fused[key] += 1 / (60 + i)
    pool = sorted(fused, key=lambda x: (-fused[x], x))
    counts = {
        key: sum(docs[key].lower().count(term) for term in QUERY.split())
        for key in pool
    }
    moved = sorted(pool, key=lambda key: -counts[key])
    stages = {
        "bm25_rank": [[k, i] for i, k in enumerate(bm25, 1)],
        "trigrams": [[k, scores[k]] for k in vector],
        "rrf": [[k, fused[k]] for k in pool],
    }
    return {"id": "fusion", "hits": pool, "stages": stages}, {
        "id": "fusion",
        "hits": moved,
        "stages": {**stages, "count": [[k, counts[k]] for k in moved]},
    }


def prepare(root):
    root.mkdir(mode=0o700)
    with closing(sqlite3.connect(":memory:")) as db:
        index_guides(db)
        docs = {
            key: (ROOT / "docs" / f"{key}.md").read_text(encoding="utf-8")
            for (key,) in db.execute("SELECT source FROM guides")
        }
        for side in ("before", "after"):
            started = time.time_ns()
            formats(root, side, search(db, "system map", side == "before"), started)
        fused, moved = hybrid(db, docs)

    def plan(key, text, target, k, context=False):
        q = {
            "id": key,
            "text": text,
            "valid": {s: [target] for s in ("before", "after")},
        }
        if context:
            q["require_context"] = True
        return {
            "k": k,
            "protect_k": 1,
            "allowed": {s: sorted(docs) for s in ("before", "after")},
            "questions": [q],
        }

    save(root / "plan.json", plan("map", "System map", "map", 3))
    save(root / "fusion.json", plan("fusion", QUERY, "search", 6))
    save(root / "fused.jsonl", fused)
    save(root / "moved.jsonl", moved)
    save(
        root / "quote.json",
        plan("quote", "What does a missing ID contribute?", "search", 1, True),
    )
    paragraph = next(line for line in docs["search"].splitlines() if QUOTE in line)
    for name, body in [
        ("whole", paragraph),
        ("clip", paragraph[: paragraph.index("zero.")]),
    ]:
        (root / f"{name}.txt").write_text(body, encoding="utf-8")
        save(
            root / f"{name}.jsonl",
            {
                "id": "quote",
                "hits": ["search"],
                "context_ids": ["search"] if body else [],
            },
        )


def cite(path):
    if not path.exists():
        print("INCONCLUSIVE | capture missing")
        return 2
    supported = QUOTE in path.read_text(encoding="utf-8") and QUOTE in (
        ROOT / "docs/search.md"
    ).read_text(encoding="utf-8")
    print(
        "PASS | exact sentence present"
        if supported
        else "HOLD | exact sentence missing"
    )
    return 0 if supported else 1


def hops():
    pages = {
        p.stem: p.read_text(encoding="utf-8") for p in (ROOT / "docs").glob("*.md")
    }
    start = (ROOT / "README.md").read_text(encoding="utf-8")
    for omit in (None, "search", "cross-encoders", None):
        text = start
        path = []
        for label, expected in (
            ("Reciprocal rank fusion", "search"),
            ("Reranking", "cross-encoders"),
        ):
            link = re.search(r"\[" + label + r"\]\((?:docs/)?([\w-]+)\.md", text)
            if (
                not link
                or link[1] != expected
                or link[1] == omit
                or link[1] not in pages
            ):
                break
            path.append(link[1])
            text = pages[link[1]]
        print(
            "omit",
            omit,
            "| reached",
            path,
            "|",
            "PASS" if len(path) == 2 else f"HOLD hop {len(path) + 1}",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("prepare").add_argument("root", type=Path)
    commands.add_parser("cite").add_argument("path", type=Path)
    commands.add_parser("hops")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.root)
    elif args.action == "cite":
        raise SystemExit(cite(args.path))
    else:
        hops()
