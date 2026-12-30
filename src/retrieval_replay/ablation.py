"""Paired, fixed-pool rank ablations over the recorded compare.py stages."""

import json
from collections import defaultdict

from .checks import context_gap, evaluate
from .evidence import SIDES, ScopeViolation, fields, load, require, token, validate_pair

ARMS = ("lexical", "dense", "hybrid", "candidate")
STATUS = ("PASS", "HOLD", "INCONCLUSIVE")


DEFAULT = ("lexical", "dense", "rrf", "rerank")
LEARN = ("bm25_rank", "trigrams", "rrf", "count")


def orders(before, after, stages=None, constant=60):
    """Prove the two branches, fusion prefix and exact reranked pool agree."""
    a, b = before["stages"] or {}, after["stages"] or {}
    if stages is None:
        # Never guess between overlapping profiles.
        keys = (a.keys() | b.keys()) - {"rrf"}
        profiles = [names for names in (DEFAULT, LEARN) if keys.intersection(names)]
        if len(profiles) != 1:
            return None
        stages = profiles[0]
    *names, rerank = stages
    if rerank in a or any(n not in a or a[n] != b.get(n) for n in names):
        return None
    lexical, dense, hybrid = ([key for key, _ in a[n]] for n in names)
    scores: dict[str, float] = {}
    for branch in (lexical, dense):
        for i, key in enumerate(branch, 1):
            scores[key] = scores.get(key, 0) + 1 / (constant + i)
    fused = sorted(scores, key=lambda key: (-scores[key], key))
    pool, candidate = before["hits"], after["hits"]
    if (
        pool is None
        or candidate is None
        or (not pool and fused)
        or hybrid != fused[: len(hybrid)]
        or pool != hybrid[: len(pool)]
        or set(candidate) != set(pool)
        or ([key for key, _ in b[rerank]] if rerank in b else pool) != candidate
    ):
        return None
    return lexical, dense, pool, candidate


def compare(pair, slices, stages=None, constant=60):
    require(0 <= constant <= 2**31 - 1, "invalid RRF constant")
    if stages is not None:
        require(len(set(stages)) == 4 and all(map(token, stages)), "invalid stages")
    questions = pair["plan"]["questions"]
    k = pair["plan"].get("protect_k", 1)
    if slices is None:
        slices = {
            q["id"]: "multi"
            if q.get("match") == "all" and len(q["valid"]["before"]) > 1
            else "single"
            if q["valid"]["before"]
            else "refusal"
            for q in questions
        }
    fields(slices, [q["id"] for q in questions], "slice map")
    require(all(token(v) for v in slices.values()), "invalid slice")
    require("typed_evidence" not in pair["plan"], "use typed diff")
    rows: list[dict] = []
    clusters: dict[str, list[str]] = defaultdict(list)
    for q in sorted(questions, key=lambda q: q["id"]):
        key = q["id"]
        a, b = (pair[side][key] for side in SIDES)
        valid = set(q["valid"]["before"])
        ranks = (
            orders(a, b, stages, constant)
            if valid == set(q["valid"]["after"])
            else None
        )
        flags = []
        coverage = {}
        one = {
            "plan": dict(pair["plan"], questions=[q]),
            "before": {key: a},
            "after": {key: b},
        }
        code = evaluate(one)[0]
        require(code == evaluate(one, plain=True)[0], "checker disagreement")
        # A missing context must not hide an independently observed rank loss.
        rank_only = dict(
            one, plan=dict(one["plan"], questions=[dict(q, require_context=False)])
        )
        if valid == set(q["valid"]["after"]) and evaluate(rank_only)[0] == 1:
            flags.append("rerank_loss" if ranks else "rank_loss")
        if q.get("require_context"):
            if b.get("context_ids") is not None and context_gap(q, b):
                flags.append("context_gap")
            if any(row.get("context_ids") is None for row in (a, b)):
                flags.append("missing_context")
        if any(f in flags for f in ("rerank_loss", "rank_loss", "context_gap")):
            code = 1
        if ranks is None:
            flags.append("unpaired")
            code = code or 2
        else:
            for arm, hits in zip(ARMS, ranks, strict=True):
                found = valid.intersection(hits[:k])
                coverage[arm] = (
                    not hits
                    if not valid
                    else found == valid
                    if q.get("match") == "all"
                    else bool(found)
                )
            if not coverage["hybrid"] and (coverage["dense"] or coverage["lexical"]):
                flags.append("fusion_miss")
            if not coverage["hybrid"] and not coverage["candidate"]:
                flags.append("persistent_miss")
        for flag in flags:
            clusters[flag].append(key)
        rows.append(
            {
                "id": key,
                "slice": slices[key],
                "covered": coverage,
                "status": STATUS[code],
                "findings": flags,
            }
        )

    totals = {}
    for name in sorted(set(slices.values())):
        group = [r for r in rows if r["slice"] == name]
        paired = [r["covered"] for r in group if r["covered"]]
        totals[name] = {
            "questions": len(group),
            "paired": len(paired),
            "complete": {arm: sum(c[arm] for c in paired) for arm in ARMS},
            "gains": sum(c["candidate"] and not c["hybrid"] for c in paired),
            "losses": sum(c["hybrid"] and not c["candidate"] for c in paired),
        }
    code = (
        1
        if any(r["status"] == "HOLD" for r in rows)
        else 2
        if any(r["status"] == "INCONCLUSIVE" for r in rows)
        else 0
    )
    return {
        "verdict": STATUS[code],
        "exit": code,
        "protect_k": k,
        "slices": totals,
        "clusters": dict(clusters),
        "rows": rows,
    }


def markdown(report):
    lines = [f"## {report['verdict']} · rank ablation"]
    if "error" in report:
        return "\n".join(lines + [report["error"]])
    lines.extend(
        [
            "",
            f"Complete at {report['protect_k']} among paired questions",
            "",
            "| Slice | Paired / total | Lexical | Dense | Hybrid | Candidate | Gains | Losses |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for name, group in report["slices"].items():
        counts = " | ".join(str(group["complete"][arm]) for arm in ARMS)
        lines.append(
            f"|`{name}`|{group['paired']}/{group['questions']}|{counts}|{group['gains']}|{group['losses']}|"
        )
    lines.extend(["", "### Findings by question", ""])
    for row in report["rows"]:
        counts = (
            " → ".join(
                "yes" if row["covered"][arm] else "no"
                for arm in ("hybrid", "candidate")
            )
            if row["covered"]
            else "unpaired"
        )
        lines.append(
            f"- `{row['id']}` (`{row['slice']}`) {counts} · {row['status']} · {', '.join(row['findings']) or 'clear'}"
        )
    for flag, keys in sorted(report["clusters"].items()):
        lines.append(f"\n**{flag}** " + ", ".join(f"`{key}`" for key in keys))
    return "\n".join(lines)


def run(args):
    try:
        pair = validate_pair(load(args.file))
        slices = load(args.slices) if args.slices else None
        require(not args.slices or isinstance(slices, dict), "invalid slice map")
        report = compare(pair, slices, args.stages, args.rrf_constant)
    except ScopeViolation:
        report = {"verdict": "HOLD", "exit": 1, "error": "source outside allowlist"}
    except (OSError, ValueError, OverflowError, RecursionError):
        report = {
            "verdict": "INCONCLUSIVE",
            "exit": 2,
            "error": "check pair and slice map",
        }
    print(
        json.dumps(report, sort_keys=True)
        if args.format == "json"
        else markdown(report)
    )
    return report["exit"]
