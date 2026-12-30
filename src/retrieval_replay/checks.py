"""Relative release decisions for alternative or jointly required evidence."""

from statistics import mean as average

from .evidence import SIDES
from .garage import typed_result
from .plain import checklist


def signals(row, k):
    """Describe the returned slots only. A candidate stage cannot stand in for final scores."""
    hits = row["hits"]
    scale = row.get("score_scale")
    scores = [value for _, value in row["stages"]["final"]] if scale else []
    top = mean = usage = "unavailable"
    if scores:
        top = f"{max(scores):.6g}"
        head = scores[:3]
        mean = f"{average(head):.6g}"
    if hits is not None:
        usage = f"{len(hits)}/{k}"
    flag = row.get("conflicting_passages")
    marker = "unavailable" if flag is None else str(flag).lower()
    return (
        f"scale={scale or 'unavailable'} top_score={top} mean_top3={mean} "
        f"slot_utilization={usage} fallback_penalty={row.get('fallback_penalty', 'unavailable')}"
        + (f" conflicting_passages={marker}" if "conflicting_passages" in row else "")
    )


def rank(hits, valid):
    return next((i for i, doc in enumerate(hits, 1) if doc in valid), None)


def context_gap(q, row):
    """Check the final assembled evidence independently of rank movement."""
    if not q.get("require_context") or row.get("context_ids") is None:
        return ""
    valid = set(q["valid"]["after"])
    sent = set(row["context_ids"])
    if not valid:
        return "expected empty context" if sent else ""
    if q.get("match") == "all":
        missing = valid - sent
        return "context missing: " + ", ".join(sorted(missing)) if missing else ""
    if not valid.intersection(sent):
        return "context requires one of: " + ", ".join(sorted(valid))
    return ""


def context_label(row):
    ids = row.get("context_ids")
    return "context IDs: " + (
        "unobserved" if ids is None else ", ".join(ids) or "empty"
    )


def inspect(pair):
    lines = []
    if "context_budget_bytes" in pair["plan"]:
        lines.append(
            f"Declared evidence budget | {pair['plan']['context_budget_bytes']} bytes"
        )
    for q in pair["plan"]["questions"]:
        key = q["id"]
        for side in SIDES:
            row = pair[side][key]
            hits = row["hits"]
            valid = q["valid"][side]
            actual = "missing" if hits is None else ", ".join(hits) or "empty"
            target = ", ".join(valid) or "empty"
            lines.append(f"{key} {side} | required {target} | hits {actual}")
            if q.get("require_context"):
                lines.append("  " + context_label(row))
            stages = row.get("stages")
            if not stages:
                lines.append("  intermediate stages unobserved | cause unknown")
            for name, scores in (stages or {}).items():
                detail = ", ".join(f"{doc} ({score})" for doc, score in scores)
                lines.append(f"  {name} | {detail or 'empty'}")
                if hits is None:
                    continue
                ids = [doc for doc, _ in scores]
                first = rank(ids, valid)
                final = rank(hits, valid)
                if first == 1 and final != 1:
                    lines.append(
                        f"  {name} ranked required evidence first, final output did not"
                        " | inspect ranking and selection"
                    )
                if len(hits) < min(len(ids), pair["plan"]["k"]):
                    lines.append(
                        f"  REVIEW | {name} count {len(ids)},"
                        f" output count {len(hits)} | check filters and result limit"
                    )
    return lines


def diagnose(pair):
    lines, losses = [], []
    protected = pair["plan"].get("protect_k", 1)
    coverage = [0, 0]
    totals = [0, 0]
    count = 0
    for q in pair["plan"]["questions"]:
        key, valid = q["id"], q["valid"]
        a, b = (pair[s][key]["hits"] for s in SIDES)
        gap = context_gap(q, pair["after"][key])
        if a is None or b is None:
            if gap:
                losses.append(f"{key} / {gap}")
            continue
        old, new = rank(a, valid["before"]), rank(b, valid["after"])
        match_all = q.get("match") == "all"
        lost = set()
        if match_all:
            required = set(valid["before"])
            prior = required.intersection(a[:protected])
            current = required.intersection(b[:protected])
            lost = prior - current
            covered = prior == required, current == required
        else:
            covered = (
                old is not None and old <= protected,
                new is not None and new <= protected,
            )
        if valid["after"]:
            count += 1
            totals[0] += old == 1
            totals[1] += new == 1
            coverage[0] += covered[0]
            coverage[1] += covered[1]
        reasons = [gap] if gap else []
        if old == 1 and new != 1:
            reasons.append("lost top-1 evidence")
        elif not match_all and covered[0] and not covered[1]:
            reasons.append(f"lost top-{protected} evidence")
        if lost:
            names = ", ".join(sorted(lost))
            reasons.append(f"lost required evidence in top {protected}: {names}")
        if valid["after"] and a and not b:
            reasons.append("new false refusal")
        if not valid["after"] and not a and b:
            reasons.append("lost correct refusal")
        if reasons:
            losses.append(f"{key} / {', '.join(reasons)}")
        gain = (new == 1 and old != 1) or (not valid["after"] and a and not b)
        miss = new != 1 if valid["after"] else bool(b)
        if match_all:
            miss = not covered[1]
            gain = covered[1] and (not covered[0] or gain)
        label = "MISS" if miss else "OK"
        if reasons:
            label = "HOLD"
        elif gain:
            label = "GAIN"
        left, right = a[0] if a else "∅", b[0] if b else "∅"
        target = ", ".join(valid["after"]) or "empty"
        if match_all:
            target = f"all of {target} in top {protected}"
        lines.append(
            f"{label} {key} | {left} -> {right} | need {target} | rank {old or '-'} -> {new or '-'}"
        )
    if count:
        lines.append(
            f"Questions with a valid first hit | {totals[0]}/{count} -> {totals[1]}/{count}"
        )
        if protected > 1:
            lines.append(
                f"Complete evidence in top {protected} | {coverage[0]}/{count} -> {coverage[1]}/{count}"
            )
    if losses:
        return 1, lines + ["HOLD | " + "; ".join(losses) + " | restore and recheck"]
    return 0, lines + ["PASS | no new loss on these checks"]


def rank_result(pair, plain=False, detail=False):
    lines = inspect(pair) if detail else []
    missing = [
        f"{s}/{key}"
        for s in SIDES
        for key, row in pair[s].items()
        if row["hits"] is None
    ]
    missing_context = [
        f"{s}/{q['id']}"
        for q in pair["plan"]["questions"]
        if q.get("require_context")
        for s in SIDES
        if pair[s][q["id"]].get("context_ids") is None
    ]
    code, report = checklist(pair) if plain else diagnose(pair)
    gaps = []
    if missing:
        gaps.append("missing ranks for " + ", ".join(missing))
    if missing_context:
        gaps.append("missing context for " + ", ".join(missing_context))
    if gaps:
        # Keep the observed breach without presenting partial coverage as complete.
        if code == 1:
            return 1, lines + ["REVIEW | " + " | ".join(gaps), report[-1]]
        return 2, lines + ["INCONCLUSIVE | " + " | ".join(gaps)]
    return code, lines + report


STATUS = ("PASS", "HOLD", "INCONCLUSIVE")


def evaluate(pair, plain=False, detail=False):
    code, lines = rank_result(pair, plain, detail)
    typed = typed_result(pair)
    if typed is None:
        return code, lines
    status, reason = typed
    codes = (code, STATUS.index(status))
    decision = 1 if 1 in codes else max(codes)
    lines[-1] = "Rank check | " + lines[-1]
    lines.append(
        f"{STATUS[decision]} | Rank protection {STATUS[code]} | Typed evidence {status} | {reason}"
    )
    return decision, lines
