"""Two garages, one follow-up and a scalar fee conflict. Local synthetic records only."""

import argparse
import json
from datetime import date
from pathlib import Path

DAY = date(2026, 6, 1)
# Independent task contract. Both sites are readable. The follow-up refers to East.
TURNS = (
    ("t1", "Which garage handles the East permit?", "permit"),
    ("t2", "What is its fee?", "fee"),
)
# ID -> site, topic, answer. Two editions of the notice are tested separately.
PASSAGES = {
    "permit": ("east", "permit", "East"),
    "fee": ("east", "fee", "17"),
    "notice": ("east", "fee", "17"),
    "notice-v2": ("east", "fee", "26"),
    "west": ("west", "fee", "26"),
    "retired": ("east", "fee", "13"),
    "denied": ("east", "fee", "12"),
}


def preindex(records, read, day):
    """Check trusted per-edition metadata before opening any body. Expiry is exclusive."""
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


def capture(case):
    edition = "notice-v2" if case == "conflict" else "notice"
    records = [(key, True, "2026-07-01") for key in ("permit", "fee", edition, "west")]
    records.extend(
        [("retired", True, DAY.isoformat()), ("denied", False, "2026-07-01")]
    )
    index = preindex(records, PASSAGES.__getitem__, DAY)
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
        rows.append(
            {
                "id": key,
                "hits": hits,
                "context_ids": None if case == "missing" and key == "t2" else hits,
                "stages": {"final": final},
                "score_scale": "topic-match-v1",
                "fallback_penalty": 0,
            }
        )
    return rows, sorted(index)


def gate(rows):
    """Independent check of the actual selected passages for this fixed conversation."""
    if any(type(r) is not dict for r in rows) or [r.get("id") for r in rows] != [
        q[0] for q in TURNS
    ]:
        return 2, "missing or reordered turn"
    incomplete = False
    for row, (key, _, required) in zip(rows, TURNS, strict=True):
        sent = row.get("context_ids")
        if sent is None:
            incomplete = True
            continue
        if not isinstance(sent, list) or any(
            type(i) is not str or i not in PASSAGES for i in sent
        ):
            return 2, f"{key} unknown passage"
        if set(sent).intersection({"retired", "denied"}):
            return 1, f"{key} ineligible passage"
        site, topic, expected = PASSAGES[required]
        if any(PASSAGES[i][:2] != (site, topic) for i in sent):
            observed = sorted({"/".join(PASSAGES[i][:2]) for i in sent})
            return 1, f"{key} scope drift from {site}/{topic} to {', '.join(observed)}"
        values = {PASSAGES[i][2] for i in sent}
        if len(values) > 1:
            return 1, f"{key} conflicting {topic} values " + ", ".join(sorted(values))
        if values != {expected}:
            return 1, f"{key} missing required answer"
    return (2, "context unobserved") if incomplete else (0, "both turns supported")


def generate(root, case):
    root.mkdir(mode=0o700)
    allowed = {}
    for side, scenario in (("before", "clean"), ("after", case)):
        rows, allowed[side] = capture(scenario)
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
        json.dumps({"k": 2, "allowed": allowed, "questions": questions}, indent=2)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "case", choices=("clean", "drift", "conflict", "missing", "replay")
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
