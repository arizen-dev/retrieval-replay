"""Check an ordered final context against independently pinned editions."""

import io
import json
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote

from .evidence import LIMIT, decode, fields, load, require, token

RULES = {
    "context-poisoning": "Unapproved source or changed chunk bytes",
    "position-drop": "Required source moved beyond the approved position",
    "source-absent": "Required source absent from captured context",
    "citation-drift": "Citation differs from the required edition",
    "malformed-chunk": "Invalid or duplicate chunk",
    "unobserved": "Missing context or citation evidence",
    "invalid-input": "Check the approved manifest and JSONL structure",
}
UNKNOWN = {"unobserved", "invalid-input"}


def validate(plan):
    require(isinstance(plan, dict) and 1 <= len(plan) <= 5000, "invalid manifest")
    for key, spec in plan.items():
        fields(spec, ("approved", "required", "max_position"), "manifest")
        docs = spec["approved"]
        pos = spec["max_position"]
        require(
            token(key)
            and isinstance(docs, dict)
            and token(spec["required"])
            and spec["required"] in docs
            and type(pos) is int
            and pos > 0
            and all(
                token(doc)
                and isinstance(digest, str)
                and re.fullmatch("[0-9a-f]{64}", digest)
                for doc, digest in docs.items()
            ),
            "invalid manifest",
        )


def check(spec, row):
    expected = spec["required"]
    docs = spec["approved"]
    flags = set()
    chunks = row.get("chunks")
    if chunks is None:
        flags.add("unobserved")
    elif not isinstance(chunks, list):
        flags.add("malformed-chunk")
    else:
        seen = set()
        for position, chunk in enumerate(chunks, 1):
            if (
                not isinstance(chunk, dict)
                or set(chunk) != {"id", "text"}
                or not token(chunk["id"])
                or not isinstance(chunk["text"], str)
                or not chunk["text"].strip()
                or "\0" in chunk["text"]
            ):
                flags.add("malformed-chunk")
                continue
            doc = chunk["id"]
            if doc in seen:
                flags.add("malformed-chunk")
            seen.add(doc)
            if doc == expected and position > spec["max_position"]:
                flags.add("position-drop")
            try:
                digest = sha256(chunk["text"].encode("utf-8")).hexdigest()
            except UnicodeEncodeError:
                flags.add("malformed-chunk")
                continue
            if docs.get(doc) != digest:
                flags.add("context-poisoning")
        if expected not in seen and "malformed-chunk" not in flags:
            flags.add("source-absent")
    cited = row.get("citation")
    if cited is None:
        flags.add("unobserved")
    elif cited != {"id": expected, "sha256": docs[expected]}:
        flags.add("citation-drift")
    return sorted(flags)


def scan(plan_path, capture):
    plan = load(plan_path)
    validate(plan)
    issues: list[dict] = []
    with capture.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT, "oversized capture")
    for number, line in enumerate(io.BytesIO(raw), 1):
        if number > 5000:
            issues.append({"line": number, "rule": "invalid-input"})
            break
        try:
            row = decode(line)
            require(
                isinstance(row, dict)
                and token(row.get("id"))
                and row["id"] in plan
                and row.keys() <= {"id", "chunks", "citation"},
                "invalid row",
            )
            flags = check(plan.pop(row["id"]), row)
        except (ValueError, RecursionError, OverflowError):
            flags = ["invalid-input"]
        issues.extend({"line": number, "rule": flag} for flag in flags)
    if plan:
        issues.append({"line": None, "rule": "unobserved"})
    return issues


def sarif(issues, capture):
    try:
        uri = quote(capture.resolve().relative_to(Path.cwd()).as_posix())
    except (ValueError, OSError, RuntimeError):
        uri = "capture.jsonl"
    results = []
    for issue in issues:
        rule = issue["rule"]
        location: dict = {"artifactLocation": {"uri": uri}}
        if issue["line"] is not None:
            location["region"] = {"startLine": issue["line"]}
        results.append(
            {
                "ruleId": rule,
                "level": "warning" if rule in UNKNOWN else "error",
                "message": {"text": RULES[rule]},
                "locations": [{"physicalLocation": location}],
            }
        )
    rules = [
        {"id": key, "shortDescription": {"text": description}}
        for key, description in RULES.items()
    ]
    return {
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": {"name": "Retrieval Replay", "rules": rules}},
                "results": results,
            }
        ],
    }


def run(args):
    try:
        issues = scan(args.plan, args.capture)
    except (ValueError, OSError, OverflowError, RecursionError):
        issues = [{"line": None, "rule": "invalid-input"}]
    code = 1 if any(i["rule"] not in UNKNOWN for i in issues) else 2 if issues else 0
    data = (
        sarif(issues, args.capture)
        if args.format == "sarif"
        else {
            "exit": code,
            "verdict": ("PASS", "HOLD", "INCONCLUSIVE")[code],
            "issues": issues,
        }
    )
    print(json.dumps(data, sort_keys=True))
    return code
