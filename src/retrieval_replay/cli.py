"""Local command line. Replay never interprets a file as an endpoint."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from . import __version__
from .checks import evaluate, signals
from .demo import fixture
from .evidence import (
    LIMIT,
    ScopeViolation,
    load,
    load_jsonl,
    require,
    validate_pair,
    validate_plan,
)
from .http import capture


def export(path, pair, code, lines):
    report = {"exit": code, "lines": lines}
    raw = json.dumps({**pair, "report": report}, allow_nan=False).encode() + b"\n"
    require(len(raw) <= LIMIT, "export exceeds 4 MiB")
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as f:
        f.write(raw)


def repair(original, candidate):
    """A different test, or a passing example alone, cannot verify a repair."""
    broken, fixed = (validate_pair(load(path)) for path in (original, candidate))
    require(
        broken["plan"] == fixed["plan"], "plan changed; use the original requirements"
    )
    require(
        broken["before"] == fixed["before"],
        "baseline changed; use the original capture",
    )
    for pair in (broken, fixed):
        require(evaluate(pair)[0] == evaluate(pair, plain=True)[0], "checkers disagree")
    require(evaluate(broken)[0] == 1, "original evidence must reproduce a HOLD")
    code, lines = evaluate(fixed)
    if code == 0:
        questions = fixed["plan"]["questions"]
        checked = sum(1 for q in questions if q.get("require_context"))
        print(
            "REPAIR VERIFIED | same baseline and plan | no new loss"
            f" | final context checked for {checked}/{len(questions)} questions"
        )
    print(*lines, sep="\n")
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="retrieval-replay", description="Check paired retrieval evidence."
    )
    parser.add_argument(
        "--version", action="version", version=f"retrieval-replay {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    ground = commands.add_parser(
        "ground",
        help="check ordered chunks and citation digests against a trusted manifest",
    )
    ground.add_argument("capture", type=Path)
    ground.add_argument("--plan", type=Path, required=True)
    ground.add_argument("--format", choices=("json", "sarif"), default="json")
    ablate = commands.add_parser(
        "ablate", help="compare fixed-pool hybrid and reranked stages by slice"
    )
    ablate.add_argument(
        "file", type=Path, help="paired capture with lexical, dense and rrf stages"
    )
    ablate.add_argument(
        "--slices", type=Path, help="JSON map from every question ID to a slice"
    )
    ablate.add_argument(
        "--stages",
        nargs=4,
        metavar=("LEXICAL", "DENSE", "FUSION", "RERANK"),
        help="four distinct stage names in order (default compare.py or learn.py)",
    )
    ablate.add_argument(
        "--rrf-constant",
        type=int,
        default=60,
        help="nonnegative reciprocal rank offset (default 60)",
    )
    ablate.add_argument("--format", choices=("json", "markdown"), default="markdown")
    dry = commands.add_parser(
        "plan", help="validate scope and preview the request budget offline"
    )
    dry.add_argument("file", type=Path)
    check = commands.add_parser(
        "repair", help="check a repair against the same held comparison"
    )
    check.add_argument("broken", type=Path)
    check.add_argument("fixed", type=Path)
    for action, help_text in [
        ("report", "write an offline HTML, JSON and CSV report in a new directory"),
        ("verify", "recompute and check an existing report directory byte for byte"),
    ]:
        sub = commands.add_parser(action, help=help_text)
        sub.add_argument("file", type=Path, help="pair JSON")
        sub.add_argument("directory", type=Path)
    for name, help_text in [
        ("demo", "run a synthetic comparison offline"),
        ("diff", "compare two local JSONL captures against a plan"),
        (
            "pair",
            "join two recorded response maps by question ID without network access",
        ),
        ("compare", "POST plan questions to two local /query endpoints"),
        ("inspect", "show recorded hits, stages and decision offline"),
        ("diagnose", "explain a recorded change offline"),
        ("replay", "recompute a recorded decision offline"),
    ]:
        sub = commands.add_parser(name, help=help_text)
        if name == "diff":
            sub.add_argument(
                "--format",
                choices=("native", "otlp", "langsmith", "llamaindex", "openai"),
                default="native",
                help="JSONL format for both captures (default: native)",
            )
            sub.add_argument(
                "--html", type=Path, help="write a new standalone HTML comparison"
            )
            sub.add_argument("before", type=Path, help="baseline JSONL")
            sub.add_argument("after", type=Path, help="candidate JSONL")
            sub.add_argument("--plan", type=Path, required=True, help="plan JSON")
        elif name == "demo":
            sub.add_argument(
                "case",
                nargs="?",
                choices=("broken", "repaired", "missing"),
                default="broken",
            )
        else:
            sub.add_argument(
                "file",
                type=Path,
                help="plan JSON" if name in ("compare", "pair") else "pair JSON",
            )
        if name == "pair":
            sub.add_argument("before", type=Path)
            sub.add_argument("after", type=Path)
        if name == "compare":
            for side in ("before", "after"):
                sub.add_argument(
                    "--" + side, required=True, metavar="http://127.0.0.1:PORT/query"
                )
        sub.add_argument(
            "--signals",
            action="store_true",
            help="show retrieval signals even for rank-only captures (ignored with --plain)",
        )
        sub.add_argument(
            "--plain", action="store_true", help="use the independent checklist"
        )
        sub.add_argument(
            "--export",
            type=Path,
            metavar="NEW_FILE",
            help="save a replayable JSON report",
        )
    args = parser.parse_args(argv)
    if args.command == "ground":
        from .grounding import run

        return run(args)
    if args.command == "ablate":
        from .ablation import run

        return run(args)
    try:
        if args.command == "repair":
            return repair(args.broken, args.fixed)
        if args.command == "plan":
            plan = load(args.file)
            validate_plan(plan)
            n = len(plan["questions"])
            print(
                f"VALID | {n} questions | compare sends up to {2 * n} requests"
                f" | capture {plan['k']} | protect {plan.get('protect_k', 1)} | offline check only"
            )
            return 0
        if args.command == "diff":
            plan = load(args.plan)
            validate_plan(plan)
            pair = {
                "plan": plan,
                "before": load_jsonl(args.before, plan, args.format),
                "after": load_jsonl(args.after, plan, args.format),
            }
        elif args.command == "pair":
            pair = {
                "plan": load(args.file),
                "before": load(args.before),
                "after": load(args.after),
            }
        elif args.command == "demo":
            pair = fixture(args.case)
        elif args.command == "compare":
            # Avoid sending questions for an already occupied destination.
            # The exclusive write in export still handles late collisions.
            if args.export and os.path.lexists(args.export):
                raise FileExistsError
            pair = capture(load(args.file), args.before, args.after)
        else:
            pair = load(args.file)
        validate_pair(pair)
        if args.command in ("report", "verify"):
            from .report import bundle

            verify = args.command == "verify"
            report = bundle(pair, args.directory, verify)
            print(
                "VERIFIED" if verify else "EXPORTED",
                "|",
                report["verdict"],
                "|",
                report["summary"],
                "|",
                report["digest"],
            )
            return evaluate(pair)[0]
        code, lines = evaluate(
            pair, args.plain, args.command in ("inspect", "diagnose")
        )
        if not args.plain and (
            args.signals
            or "typed_evidence" in pair["plan"]
            or any(
                "score_scale" in row
                or "fallback_penalty" in row
                or "conflicting_passages" in row
                for side in ("before", "after")
                for row in pair[side].values()
            )
        ):
            diagnostics = [
                "Retrieval signals | descriptive only, compare within one score scale"
            ]
            for q in pair["plan"]["questions"]:
                key = q["id"]
                for side in ("before", "after"):
                    diagnostics.append(
                        f"{key} {side} | " + signals(pair[side][key], pair["plan"]["k"])
                    )
            lines = diagnostics + lines
        if args.command == "diff" and args.html:
            from .html_report import render
            from .report import build

            require(not args.export, "choose --html or --export for this run")
            page = render(build(pair)).encode()
            try:
                # Link only after close succeeds. An existing name always wins.
                with tempfile.TemporaryDirectory(
                    dir=args.html.parent, prefix=".report-"
                ) as work:
                    staged = os.path.join(work, "data")
                    with open(
                        staged,
                        "xb",
                        opener=lambda name, flags: os.open(name, flags, 0o600),
                    ) as stream:
                        stream.write(page)
                    os.link(staged, args.html)
            except OSError:
                issue = "HTML write failed | choose a new writable file"
                if code == 1:
                    lines.insert(0, issue)
                else:
                    lines.append("INCONCLUSIVE | " + issue)
                    code = 2
        if args.export:
            export(args.export, pair, code, lines)
    except ScopeViolation as exc:
        print("HOLD |", exc, "| check reader scope")
        return 1
    except FileExistsError:
        print("INCONCLUSIVE | choose a new export file or directory")
        return 2
    except (OSError, OverflowError, RecursionError, UnicodeError):
        print("INCONCLUSIVE | check input size, encoding and file access")
        return 2
    except ValueError as exc:
        print("INCONCLUSIVE |", exc)
        return 2
    print(*lines, sep="\n")
    return code
