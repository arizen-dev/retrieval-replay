"""Two garages, one follow-up and a scalar fee conflict. Local synthetic records only."""

import argparse
import json
from datetime import date
from pathlib import Path

from retrieval_replay.garage import PASSAGES, TURNS, conflict, gate

DAY = date(2026, 6, 1)


def preindex(records, read, day):
    """Check trusted per-edition metadata before opening any body. Expiry is exclusive."""
    records = tuple(records)
    if len({key for key, _, _ in records}) != len(records):
        raise ValueError("ambiguous edition")
    index = {}
    for key, approved, expires in records:
        if approved is not True or type(expires) is not str:
            continue
        try:
            until = date.fromisoformat(expires)
        except ValueError:
            continue
        if until.isoformat() == expires and day < until:
            index[key] = read(key)
    return index


def capture(case, *, show_admission=False):
    edition = {"conflict": "notice-v2", "recovered": "notice-v3"}.get(case, "notice")
    records = [(key, True, "2026-07-01") for key in ("permit", "fee", edition, "west")]
    records.extend(
        [("retired", True, DAY.isoformat()), ("denied", False, "2026-07-01")]
    )
    opened = []

    def read(key):
        opened.append(key)
        return PASSAGES[key]

    index = preindex(records, read, DAY)
    if show_admission:
        print(
            f"Pre-index {DAY} | opened {len(opened)}/{len(records)} bodies"
            f" | denied reads {opened.count('denied')} | expiry-day reads {opened.count('retired')}"
        )
    rows = []
    site = None
    for key, text, _ in TURNS:
        words = text.lower().rstrip("?").split()
        if "east" in words:
            site = "east"
        elif case == "drift":
            site = "west"
        # Score topic overlap within the resolved site. Never rank by the expected answer.
        final = sorted(
            [
                [doc, 1]
                for doc, (garage, topic, _) in index.items()
                if garage == site and topic in words
            ],
            key=lambda item: item[0],
        )
        hits = [doc for doc, _ in final]
        sent = None if case == "missing" and key == "t2" else hits
        rows.append(
            {
                "id": key,
                "hits": hits,
                "context_ids": sent,
                "conflicting_passages": conflict(sent),
                "stages": {"final": final},
                "score_scale": "topic-match-v1",
                "fallback_penalty": 0,
            }
        )
    return rows, sorted(index)


def generate(root, case):
    root.mkdir(mode=0o700)
    allowed = {}
    for side, scenario in (("before", "clean"), ("after", case)):
        rows, allowed[side] = capture(scenario, show_admission=side == "after")
        (root / f"{side}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    questions = [
        {
            "id": key,
            "text": text,
            "require_context": True,
            "valid": {s: [doc] for s in allowed},
        }
        for key, text, doc in TURNS
    ]
    (root / "plan.json").write_text(
        json.dumps(
            {
                "k": 2,
                "allowed": allowed,
                "questions": questions,
                "typed_evidence": "garage-fees-v1",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "case", choices=("clean", "drift", "conflict", "missing", "recovered", "replay")
    )
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    from retrieval_replay.evidence import decode

    try:
        if args.case != "replay":
            generate(args.directory, args.case)
        code, reason = gate(
            [
                decode(line)
                for line in (args.directory / "after.jsonl").read_bytes().splitlines()
            ]
        )
    except (OSError, ValueError):
        code, reason = 2, "check directory and turn capture"
    print(("PASS", "HOLD", "INCONCLUSIVE")[code], reason)
    raise SystemExit(code)
