"""Recompute an offline report from validated observations. Omit request text."""

import csv
import json
from hashlib import sha256
from io import StringIO

from . import __version__
from .checks import (
    STATUS,
    context_gap,
    context_label,
    evaluate,
    rank,
    rank_result,
    signals,
)
from .evidence import SIDES, require
from .garage import typed_result
from .html_report import render


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()


def snapshot(row, valid, mode, cutoff):
    hits = row["hits"]
    stages = row.get("stages") or {}
    trace = (
        " · ".join(
            name + ": " + (", ".join(key for key, _ in items) or "empty")
            for name, items in sorted(stages.items())
        )
        or "Unobserved"
    )
    if hits is None:
        return "Missing observation", trace, None
    present = set(hits[:cutoff]).intersection(valid)
    if not valid:
        covered = not hits
    elif mode == "all":
        covered = len(present) == len(valid)
    else:
        covered = bool(present)
    ranks = ", ".join(f"{n}. {key}" for n, key in enumerate(hits, 1)) or "Empty"
    target = ", ".join(valid) or "refusal"
    return f"{ranks} · need {target}", trace, covered


def rank_advice(q, row, covered, cutoff, top_lost):
    valid = set(q["valid"]["after"])
    if not valid:
        if row["hits"]:
            return (
                "Unexpected answer",
                "Check refusal rules and reader scope before retrying.",
            )
        return "Refusal observed", "Verify the policy for this reader."
    if covered:
        if top_lost:
            return "First place lost", "Inspect ordering inside the protected window."
        return "Window covered", "Review first place and verify the source edition."
    hits = row["hits"]
    missing = valid.difference(hits[:cutoff])
    outside = missing.intersection(hits[cutoff:])
    stages = row.get("stages") or {}
    if q.get("match") == "all" and len(missing) > 1:
        # A visible candidate says nothing about a different missing link.
        findings = []
        if outside:
            findings.append("Below cutoff: " + ", ".join(sorted(outside)))
        unseen = missing - outside
        for name, scores in sorted(stages.items()):
            seen = (missing - outside).intersection(key for key, _ in scores)
            if seen:
                findings.append(f"Seen in {name}: " + ", ".join(sorted(seen)))
                unseen -= seen
        if unseen:
            prefix = "Absent from reported stages" if stages else "Cause unknown"
            findings.append(prefix + ": " + ", ".join(sorted(unseen)))
            action = "Check candidate coverage and visibility, then ordering and selection. Index absence is unproved."
        else:
            action = "Inspect ordering and context selection. Recheck all required IDs."
        return " · ".join(findings), action
    if outside:
        return (
            "Below cutoff: " + ", ".join(sorted(outside)),
            "Inspect ordering and context selection. Recheck all required IDs.",
        )
    observed = sorted(
        name
        for name, scores in stages.items()
        if any(key in missing for key, _ in scores)
    )
    if observed:
        return (
            "Seen upstream: " + ", ".join(observed),
            "Compare filtering, reranking and truncation with the same permissions.",
        )
    if stages:
        return (
            "Not found in reported stages",
            "Check candidate retrieval, source version and visibility. Index absence is unproved.",
        )
    return (
        "Cause unknown",
        "Capture a permitted candidate list before assigning a cause.",
    )


def advice(q, baseline, candidate, covered, cutoff, verdict):
    if verdict == 2:
        if baseline["hits"] is None or candidate["hits"] is None:
            return (
                "Missing observation",
                "Restore the missing trace and replay both sides.",
            )
        return (
            "Missing context · cause unknown",
            "Capture final context IDs on both sides and replay.",
        )
    if baseline["hits"] is None or candidate["hits"] is None:
        return (
            "Missing observation · " + context_gap(q, candidate),
            "Repair the observed context violation and restore the missing ranks.",
        )
    top_lost = (
        rank(baseline["hits"], q["valid"]["before"]) == 1
        and rank(candidate["hits"], q["valid"]["after"]) != 1
    )
    finding, action = rank_advice(q, candidate, covered, cutoff, top_lost)
    if q.get("require_context"):
        if candidate.get("context_ids") is None:
            return finding + " · Missing context", action
        gap = context_gap(q, candidate)
        finding += " · " + (gap or "Context requirement met")
        if gap and covered and not top_lost:
            action = "Inspect the assembled request and its budget. Verify the source IDs after packing."
    return finding, action


def build(pair):
    plan = pair["plan"]
    cutoff = plan.get("protect_k", 1)
    code = evaluate(pair)[0]
    require(evaluate(pair, plain=True)[0] == code, "checkers disagree")
    rows = []
    counts = [0, 0]
    observed = [0, 0]
    for q in plan["questions"]:
        key, mode = q["id"], q.get("match", "any")
        one = {s: {key: pair[s][key]} for s in SIDES}
        one["plan"] = dict(plan, questions=[q])
        verdict = rank_result(one)[0]
        require(rank_result(one, plain=True)[0] == verdict, "case checkers disagree")
        row = {
            "id": key,
            "match": mode,
            "status": ("PASS", "HOLD", "INCONCLUSIVE")[verdict],
        }
        for i, side in enumerate(SIDES):
            detail, stages, covered = snapshot(
                pair[side][key], q["valid"][side], mode, cutoff
            )
            if q.get("require_context"):
                detail += " · " + context_label(pair[side][key])
            stages += (
                " · Retrieval signals (descriptive, same scale only) · "
                + signals(pair[side][key], plan["k"])
            )
            row[side], row[side + "_stages"] = detail, stages
            row[side + "_covered"] = covered
            if q["valid"][side] and covered is not None:
                counts[i] += int(covered)
                observed[i] += 1
        finding, action = advice(
            q, pair["before"][key], pair["after"][key], covered, cutoff, verdict
        )
        if verdict == 0 and not covered:
            row["status"] = "MISS"
        # A rank loss or existing miss and a short output can coexist.
        short = []
        for side in SIDES:
            trace = pair[side][key]
            if trace["hits"] is not None and any(
                len(trace["hits"]) < min(plan["k"], len(stage))
                for stage in (trace.get("stages") or {}).values()
            ):
                short.append(side)
        row["short_output"] = ", ".join(short)
        if short:
            finding += " · Short output (" + row["short_output"] + ")"
            if row["status"] == "PASS":
                row["status"] = "REVIEW"
                action = (
                    "Check intended filters and truncation before accepting the change."
                )
        if (
            mode == "all"
            and verdict == 1
            and all(pair[s][key]["hits"] is not None for s in SIDES)
        ):
            prior = set(pair["before"][key]["hits"][:cutoff])
            current = set(pair["after"][key]["hits"][:cutoff])
            lost = sorted(prior.intersection(q["valid"]["before"]) - current)
            if lost:
                finding = "Lost " + ", ".join(lost) + " · " + finding
        row.update(finding=finding, action=action)
        rows.append(row)
    priority = {"HOLD": 0, "INCONCLUSIVE": 1, "MISS": 2, "REVIEW": 3, "PASS": 4}
    rows.sort(key=lambda r: priority[r["status"]])
    planned = {
        side: sum(bool(q["valid"][side]) for q in plan["questions"]) for side in SIDES
    }
    parts = []
    for side, complete, seen in zip(SIDES, counts, observed):
        total = planned[side]
        if not total:
            parts.append("no answerable questions")
        elif total == seen:
            parts.append(f"{complete}/{total} planned · all observed")
        else:
            rate = f"{complete}/{seen} observed" if seen else "no observations"
            parts.append(
                f"{rate} · {complete}/{total} planned · {total - seen} missing"
            )
    summary = "Complete in the ranked window · " + " → ".join(parts)
    if "context_budget_bytes" in plan:
        summary += f" · Declared evidence budget {plan['context_budget_bytes']} bytes"
    return {
        "schema": "vela.report.v1",
        **(
            {"typed": typed, "rank_verdict": STATUS[rank_result(pair)[0]]}
            if (typed := typed_result(pair))
            else {}
        ),
        "version": __version__,
        "verdict": ("PASS", "HOLD", "INCONCLUSIVE")[code],
        "digest": sha256(canonical(pair)).hexdigest(),
        "protect_k": cutoff,
        "k": plan["k"],
        "summary": summary,
        "planned": planned,
        "rows": rows,
        "coverage": {
            s: {"complete": counts[i], "observed": observed[i]}
            for i, s in enumerate(SIDES)
        },
    }


def bundle(pair, folder, verify=False):
    report = build(pair)
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(report["rows"][0]))
    writer.writeheader()
    writer.writerows(report["rows"])
    files = {
        "index.html": render(report).encode(),
        "report.json": canonical(report),
        "cases.csv": stream.getvalue().encode(),
    }
    if verify:
        require(
            folder.is_dir() and not folder.is_symlink(), "expected report directory"
        )
        require(
            {p.name for p in folder.iterdir()} == set(files), "report file set changed"
        )
        for name, expected in files.items():
            path = folder / name
            require(
                not path.is_symlink() and path.is_file(),
                "expected regular report files",
            )
            with path.open("rb") as f:
                require(
                    f.read(len(expected) + 1) == expected, f"report differs: {name}"
                )
    else:
        folder.mkdir(mode=0o700)
        for name, raw in files.items():
            with (folder / name).open("xb") as f:
                f.write(raw)
    return report
