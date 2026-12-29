"""Compare lexical retrieval with one optional alias search per question."""

import argparse
import re
from collections import Counter
from pathlib import Path

from retrieval_replay.checks import evaluate
from retrieval_replay.cli import export
from retrieval_replay.evidence import (
    fields,
    load,
    require,
    validate_pair,
    validate_plan,
)


def words(text):
    return set(re.findall(r"\w+", text.casefold()))


def prepare(case):
    fields(case, {"pages", "aliases", "k", "questions"}, "case")
    pages, aliases = case["pages"], case["aliases"]
    require(isinstance(pages, dict) and pages, "expected pages")
    require(
        all(isinstance(t, str) and t.strip() for t in pages.values()), "invalid page"
    )
    require(isinstance(aliases, dict), "expected aliases")
    for pair in aliases.items():
        for term in pair:
            require(
                isinstance(term, str) and term.islower() and re.fullmatch(r"\w+", term),
                "expected a lowercase alias word",
            )
    folded = {key.casefold(): value.casefold() for key, value in aliases.items()}
    require(len(folded) == len(aliases), "duplicate alias after case folding")
    require(isinstance(case["questions"], list), "expected questions")
    questions = []
    for q in case["questions"]:
        fields(q, {"id", "text", "required"}, "question")
        questions.append(
            {
                "id": q["id"],
                "text": q["text"],
                "match": "all",
                "valid": {"before": q["required"], "after": q["required"]},
            }
        )
    plan = {
        "k": case["k"],
        "protect_k": case["k"],
        "questions": questions,
        "allowed": {"before": list(pages), "after": list(pages)},
    }
    validate_plan(plan)
    return (
        plan,
        {doc: words(text) for doc, text in pages.items()},
        folded,
    )


def rank(pages, text, aliases, k):
    terms = words(text)
    extra = {aliases[t] for t in terms if t in aliases} - terms

    def search(query):
        return Counter({doc: len(query & tokens) for doc, tokens in pages.items()})

    scores = search(terms)
    if extra:
        scores.update(search(extra))
    hits = sorted((doc for doc in scores if scores[doc]), key=lambda d: (-scores[d], d))
    return hits[:k], 1 + bool(extra)


def trial(case, output, max_calls, min_complete):
    plan, pages, aliases = prepare(case)
    pair = {"plan": plan}
    complete = {}
    eligible = {}
    summaries = [
        f"Top {plan['k']} | minimum complete {min_complete} | call limit per route {max_calls}"
    ]
    for side, name, expansion in (
        ("before", "baseline", {}),
        ("after", "expanded", aliases),
    ):
        rows, covered, calls = {}, set(), 0
        for q in plan["questions"]:
            hits, cost = rank(pages, q["text"], expansion, plan["k"])
            calls += cost
            rows[q["id"]] = {"hits": hits}
            if set(q["valid"][side]).issubset(hits):
                covered.add(q["id"])
            summaries.append(f"{name} {q['id']} hits {hits}")
        pair[side] = rows
        complete[side] = covered
        gaps = []
        if calls > max_calls:
            gaps.append("over call limit")
        if len(covered) < min_complete:
            gaps.append("below coverage floor")
        eligible[side] = not gaps
        summaries.append(
            f"{name} complete {len(covered)}/{len(rows)} calls {calls} | "
            + (", ".join(gaps) or "within limits")
        )

    code, lines = evaluate(validate_pair(pair))
    export(output, pair, code, lines)
    before, after = complete["before"], complete["after"]
    print(*summaries, sep="\n")
    print("complete gains", sorted(after - before), "losses", sorted(before - after))
    print("Replay", lines[-1])
    if len(after) <= len(before):
        print("No net gain in complete questions")
    if len(after) > len(before) and code == 0 and eligible["after"]:
        print("TRIAL expanded")
    elif eligible["before"]:
        print("KEEP baseline")
    else:
        print("HOLD neither route qualifies")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("case", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--max-calls",
        type=int,
        required=True,
        help="qualifying search count per route across the batch (both routes run)",
    )
    parser.add_argument(
        "--min-complete",
        type=int,
        required=True,
        help="minimum number of questions with all required pages in the top k",
    )
    args = parser.parse_args()
    if args.max_calls < 1 or args.min_complete < 1:
        parser.error("limits must be positive")
    try:
        trial(load(args.case), args.output, args.max_calls, args.min_complete)
    except FileExistsError:
        parser.error("choose a new output file")
    except (OSError, ValueError) as error:
        parser.error(str(error))
