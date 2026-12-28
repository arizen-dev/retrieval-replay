"""Pipe this example into python -m retrieval_replay replay /dev/stdin (Linux).

Capture requires haystack-ai==2.21.0. By default the index loses a page.
With --context only the final prompt budget shrinks. Use --repaired to
restore the missing page or the original budget. No model is called.
"""

import argparse
import json
import os
import sys
from importlib.metadata import version

PAGES = {
    "permit": "Renew a harbor permit at the marina desk with your boat registration.",
    "parking": "Buy a parking permit at the car park kiosk.",
    "tides": "Check tide tables at the harbor office.",
}
QUERY = "How do I renew a harbor permit?"
CONTEXT_PAGES = {
    "permit": "Renew a harbor permit at the marina desk.",
    "fee": "The harbor permit renewal fee is 18 credits.",
    "tides": PAGES["tides"],
}
CONTEXT_QUERY = "Where do I renew a harbor permit and what fee must I pay?"


def pack_context(query, ranked, budget):
    """Pack whole passages in rank order, counting characters including headers."""
    prompt = f"{query}\n"
    included = []
    for doc in ranked:
        block = f"[{doc.id}] {doc.content}\n"
        if len(prompt) + len(block) > budget:
            break
        prompt += block
        included.append(doc.id)
    return included


def capture(repaired, context=False):
    # Disable instrumentation before importing any Haystack modules.
    os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "false"
    os.environ["HAYSTACK_AUTO_TRACE_ENABLED"] = "false"
    os.environ["HAYSTACK_CONTENT_TRACING_ENABLED"] = "false"
    if version("haystack-ai") != "2.21.0":
        raise SystemExit("This example requires haystack-ai==2.21.0")

    from haystack import Document
    from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
    from haystack.document_stores.in_memory import InMemoryDocumentStore

    sides = ("before", "after")
    pages = CONTEXT_PAGES if context else PAGES
    query = CONTEXT_QUERY if context else QUERY
    required = ["permit", "fee"] if context else ["permit"]
    plan = {
        "k": 2,
        "allowed": {side: list(pages) for side in sides},
        "questions": [
            {
                "id": "renew",
                "text": query,
                "valid": {side: list(required) for side in sides},
            }
        ],
    }
    if context:
        plan["protect_k"] = 2
        plan["questions"][0].update(match="all", require_context=True)
    pair = {"plan": plan}
    for side in sides:
        docs = [
            Document(id=key, content=text)
            for key, text in pages.items()
            if context or side == "before" or repaired or key != "permit"
        ]
        store = InMemoryDocumentStore()
        store.write_documents(docs)
        retriever = InMemoryBM25Retriever(document_store=store, top_k=plan["k"])
        ranked = retriever.run(query=query)["documents"]
        pair[side] = {
            "renew": {
                "hits": [doc.id for doc in ranked],
                "stages": {"bm25": [[doc.id, doc.score] for doc in ranked]},
            }
        }
        if context:
            budget = 120 if side == "after" and not repaired else 200
            pair[side]["renew"]["context_ids"] = pack_context(query, ranked, budget)
    return pair


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repaired", action="store_true")
    parser.add_argument("--context", action="store_true")
    args = parser.parse_args()
    json.dump(capture(args.repaired, args.context), sys.stdout, allow_nan=False)
    print()
