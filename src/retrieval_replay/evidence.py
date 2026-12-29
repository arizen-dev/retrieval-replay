"""Shared input boundary for both checkers. Errors omit untrusted values."""

import json
import math
import re

SIDES = ("before", "after")
LIMIT = 4 * 1024 * 1024
TOKEN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./:@+-]{0,127}")


class ScopeViolation(Exception):
    """An observed source was outside the declared reader scope."""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(items):
    obj = dict(items)
    require(len(items) == len(obj), "duplicate JSON field")
    return obj


def decode(raw):
    require(len(raw) <= LIMIT, "input exceeds 4 MiB")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (json.JSONDecodeError, UnicodeError, RecursionError):
        raise ValueError("invalid UTF-8 JSON") from None


def load(path):
    with path.open("rb") as f:
        return decode(f.read(LIMIT + 1))


def load_jsonl(path, plan, format_name="native"):
    """Read one bounded capture and return its observations in validated plan order."""
    from .adapters import adapt

    rows: dict[str, dict | None] = {q["id"]: None for q in plan["questions"]}
    remaining = LIMIT
    with path.open("rb") as stream:
        while raw := stream.readline(remaining + 1):
            remaining -= len(raw)
            require(remaining >= 0, "capture exceeds 4 MiB")
            for row in adapt(decode(raw), format_name):
                require(
                    isinstance(row, dict)
                    and {"id", "hits"}
                    <= row.keys()
                    <= {
                        "id",
                        "hits",
                        "context_ids",
                        "stages",
                        "score_scale",
                        "fallback_penalty",
                        "conflicting_passages",
                    },
                    "expected id, hits and optional context_ids or stages",
                )
                key = row.pop("id")
                require(token(key) and key in rows, "unexpected question ID")
                require(rows[key] is None, "duplicate question ID")
                rows[key] = row
    require(None not in rows.values(), "missing question ID")
    return rows


def token(value):
    return isinstance(value, str) and TOKEN.fullmatch(value)


def ids(values, where):
    require(
        isinstance(values, list) and all(map(token, values)), f"{where}: invalid IDs"
    )
    result = set(values)
    require(len(result) == len(values), f"{where}: duplicate ID")
    return result


def fields(obj, keys, where):
    require(isinstance(obj, dict) and set(obj) == set(keys), f"{where}: wrong fields")


def validate_plan(plan):
    require(isinstance(plan, dict), "expected plan object")
    plan.setdefault("k", 5)
    keys = {"questions", "allowed", "k"}
    if "typed_evidence" in plan:
        keys.add("typed_evidence")
        require(
            plan["typed_evidence"] == "garage-fees-v1", "unknown typed evidence check"
        )
    if "protect_k" in plan:
        keys.add("protect_k")
    if "context_budget_bytes" in plan:
        keys.add("context_budget_bytes")
        budget = plan["context_budget_bytes"]
        require(type(budget) is int and budget > 0, "expected a positive byte budget")
    fields(plan, keys, "plan")
    k = plan["k"]
    require(type(k) is int and 1 <= k <= 100, "k must be an integer from 1 to 100")
    protected = plan.get("protect_k", 1)
    require(
        type(protected) is int and 1 <= protected <= k,
        "protect_k must be an integer from 1 to k",
    )
    fields(plan["allowed"], SIDES, "allowed")
    scope = {s: ids(plan["allowed"][s], s) for s in SIDES}
    questions = plan["questions"]
    require(
        isinstance(questions, list) and 1 <= len(questions) <= 100,
        "expected 1–100 questions",
    )
    for q in questions:
        keys = {"id", "text", "valid"}
        if isinstance(q, dict) and "match" in q:
            keys.add("match")
        if isinstance(q, dict) and "require_context" in q:
            keys.add("require_context")
            require(
                q["require_context"] is True, "require_context must be true or omitted"
            )
        fields(q, keys, "question")
        match = q.get("match", "any")
        require(match in ("any", "all"), "question match must be any or all")
        require(token(q["id"]), "invalid question ID")
        text = q["text"]
        require(
            isinstance(text, str)
            and text.strip()
            and text.isprintable()
            and len(text) <= 4096,
            "invalid question text",
        )
        fields(q["valid"], SIDES, "valid")
        for s in SIDES:
            valid = ids(q["valid"][s], f"{s}/{q['id']}")
            require(
                valid <= scope[s], f"{s}/{q['id']}: required IDs outside plan scope"
            )
        if match == "all":
            required = set(q["valid"]["before"])
            require(
                required and required == set(q["valid"]["after"]),
                f"{q['id']}: match=all requires the same nonempty set on both sides",
            )
            require(
                len(required) <= protected,
                f"{q['id']}: match=all requires at most protect_k IDs",
            )
        require(
            bool(q["valid"]["before"]) == bool(q["valid"]["after"]),
            "answerability changed",
        )
    ids([q["id"] for q in questions], "questions")
    return scope


def observation(row, scope, k, where):
    if row is None:
        return {"hits": None, "stages": None}
    require(isinstance(row, dict) and "hits" in row, f"{where}: expected hits")
    hits, stages = row["hits"], row.get("stages")

    def check(values):
        if not ids(values, where) <= scope:
            raise ScopeViolation(f"{where}: source outside allowlist")

    if hits is not None:
        check(hits)
        require(len(hits) <= k, f"{where}: more than k hits")
    if stages is not None:
        require(isinstance(stages, dict), f"{where}: invalid stages")
        for name, rows in stages.items():
            require(token(name) and isinstance(rows, list), f"{where}: invalid stage")
            for pair in rows:
                require(
                    isinstance(pair, list) and len(pair) == 2,
                    f"{where}: invalid score pair",
                )
                score = pair[1]
                require(
                    type(score) in (float, int) and math.isfinite(score),
                    f"{where}: invalid score",
                )
            check([pair[0] for pair in rows])
    clean = {"hits": hits, "stages": stages}
    if "score_scale" in row:
        scale = row["score_scale"]
        final = (stages or {}).get("final")
        require(
            token(scale) and final is not None and [doc for doc, _ in final] == hits,
            f"{where}: score_scale requires final scores in hit order",
        )
        clean["score_scale"] = scale
    if "conflicting_passages" in row:
        flag = row["conflicting_passages"]
        require(
            flag is None or type(flag) is bool,
            f"{where}: invalid conflicting_passages flag",
        )
        clean["conflicting_passages"] = flag
    if "fallback_penalty" in row:
        penalty = row["fallback_penalty"]
        require(
            type(penalty) in (float, int) and math.isfinite(penalty) and penalty >= 0,
            f"{where}: invalid fallback penalty",
        )
        clean["fallback_penalty"] = penalty
    if "context_ids" in row:
        context = row["context_ids"]
        if context is not None:
            check(context)
            require(
                hits is None or set(context) <= set(hits),
                f"{where}: context outside captured hits",
            )
        clean["context_ids"] = context
    return clean


def validate_pair(pair):
    require(isinstance(pair, dict), "expected pair object")
    pair.pop("report", None)  # Recompute the decision, even for an exported report.
    fields(pair, ("plan", *SIDES), "pair")
    plan = pair["plan"]
    scope = validate_plan(plan)
    keys = {q["id"]: q for q in plan["questions"]}
    for s in SIDES:
        fields(pair[s], keys, s)
        for key, q in keys.items():
            row = observation(pair[s][key], scope[s], plan["k"], f"{s}/{key}")
            require(
                "context_ids" not in row or q.get("require_context"),
                f"{s}/{key}: context_ids needs require_context in plan",
            )
            if "typed_evidence" in plan:
                row.setdefault("conflicting_passages", None)
            pair[s][key] = row
    return pair
