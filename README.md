# Retrieval Replay

**Which questions lost a required source when you changed search?** Compare saved runs or two local endpoints, inspect recorded rankings and context, then verify the repair against the same baseline. Search engineers supply expected sources. The Python CLI returns a release decision and can export HTML, JSON and CSV.

## Choose a starting point

| What you see | First check | What can wait |
| --- | --- | --- |
| The score stayed flat | [Check which questions changed](docs/field-guide.md#same-score-different-questions) | Compare the lost and gained sources before averaging. |
| A source never appears | [Check its edition, access and candidate lists](docs/field-guide.md#trace-the-system) | A reranker cannot recover an absent candidate. |
| A candidate drops below the cutoff | [Compare hybrid fusion with reranking](docs/field-guide.md#try-the-case) | Keep the corpus and context budget fixed before changing models. |
| Ranking looks right but the prompt is incomplete | [Inspect final context IDs](#catch-a-loss-after-ranking) | Check packing before rebuilding the index. |
| The prompt contains the source but the answer is wrong | [Check the cited passage and claim](docs/field-guide.md#reuse-the-worksheet) | Replay cannot grade an answer or verify text from IDs. |

**First run** · From a source copy on Linux with CPython 3.12. The examples below run offline without an install, model or account. Run each line separately. A deliberate hold exits 1.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -ESB examples/compare.py "$work/test"
python3 -B -m retrieval_replay replay "$work/test/changed.json"
python3 -B -m retrieval_replay replay "$work/test/changed.json" --plain
python3 -B -m retrieval_replay repair "$work/test/changed.json" "$work/test/repaired.json"
```

Both checks hold the change. The boat permit falls from second to third, outside the protected top two. The locker fee stays second but no longer fits the 112-byte evidence budget. Reverting the reranker gives `REPAIR VERIFIED` and exit 0. First-hit coverage alone stays at 2/3 throughout.

The [generator](examples/compare.py) computes reciprocal rank fusion and packs UTF-8 text. The lexical, dense and reranked orders are fictional. This demonstrates how to investigate a change. It gives no evidence that one retrieval model beats another.

[Follow a RAG pipeline from ingestion to monitoring](docs/field-guide.md) · [Connect an existing retriever](docs/usage.md#start-without-http) · [Try a local Haystack index](docs/usage.md#haystack-example) · [Evaluate a release](docs/field-guide.md#evaluate-a-release) · [Contribute a regression](CONTRIBUTING.md)

## See the loss

The first result improves for one question and gets worse for another. The total stays at 1/2. From the source root, run this synthetic comparison. Expect exit 1.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay demo
```

```text
HOLD badge | badge-v1 -> visitors | need badge-v2 | rank 1 -> 2
GAIN fee | lockers -> deposit | need deposit | rank 2 -> 1
Questions with a valid first hit | 1/2 -> 1/2
HOLD | badge / lost top-1 evidence | restore and recheck
```

Exit 1 is deliberate. The new badge instructions are second, behind the visitor policy. These rankings are constructed. The demo runs no search engine.

| Exit | Decision | Next step |
| --- | --- | --- |
| 0 | PASS | Check for old misses before release. |
| 1 | HOLD | Inspect the loss, then verify the repair. |
| 2 | INCONCLUSIVE or command error | Recover the missing observation or correct the input. |

These codes apply to comparisons. An incomplete report shows both observed and planned counts. Check the verdict text too. A failed import can also exit 1.

**Next** · [Verify a repair](#inspect-and-replay) · [Connect a retriever](docs/usage.md) · [Inspect an HTML report](#find-the-missing-page) · [Contribute a test](CONTRIBUTING.md)

## Protect a five-page context

The first hit can stay the same while an answer loses its source. In [this synthetic export](examples/window.json), the application reads five pages. Page `d` falls from fourth to sixth.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay replay examples/window.json
PYTHONPATH=src python3 -B -m retrieval_replay replay examples/window.json --plain
```

Both commands return `HOLD` (exit 1). The detailed report shows `rank 4 -> 6`. Use `k` for the number of results to capture and `protect_k` for the length of the ranked prefix to protect. Without `protect_k`, only first place and refusal behavior are protected. Adding a window keeps those checks in force.

## Catch a loss after ranking

A returns rule and its exception still rank first and second. A smaller prompt drops the exception. Compare the [recorded inputs](examples/context.json) with both checks.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay diagnose examples/context.json
PYTHONPATH=src python3 -B -m retrieval_replay replay examples/context.json --plain
```

Both return HOLD (1). Ranked coverage stays 1/1. The recorded context lacks `exception`. Set `require_context` to true per question and record `context_ids` after assembling the final request. Missing observations return INCONCLUSIVE (2). [Reproduce the loss and repair with Haystack](docs/usage.md#verify-the-assembled-context).

## Find the missing page

The [handover example](examples/handover.json) needs **both** a handbook and a permit. The handbook stays first. The permit appears among candidates but disappears from the two pages given to the application. The share of questions with a valid first hit rises from 1/2 to 2/2 while complete two-page coverage falls from 2/2 to 1/2. Check the filter or reranker before changing the index. Stage names carry no ordering information. A trace alone cannot identify the cause.

```sh
review=$(mktemp -d)
PYTHONPATH=src python3 -B -m retrieval_replay report examples/handover.json "$review/evidence"
PYTHONPATH=src python3 -B -m retrieval_replay verify examples/handover.json "$review/evidence"
```

Open `index.html` inside the new evidence directory. Compare it with `cases.csv` and `report.json`. Both commands exit **1** because the evidence still shows a loss. `VERIFIED | HOLD` means the report reproduced exactly and the change remains blocked. Only run these commands against trusted synthetic inputs.

## Inspect and replay

Run the lines separately in the same shell. The export creates a new file under a temporary directory. Discard that directory to undo it.

```sh
out=$(mktemp -d)
PYTHONPATH=src python3 -B -m retrieval_replay demo --export "$out/change.json"
PYTHONPATH=src python3 -B -m retrieval_replay inspect "$out/change.json"
PYTHONPATH=src python3 -B -m retrieval_replay replay "$out/change.json" --plain
PYTHONPATH=src python3 -B -m retrieval_replay demo missing
PYTHONPATH=src python3 -B -m retrieval_replay replay "$out/change.json"
PYTHONPATH=src python3 -B -m retrieval_replay demo repaired --export "$out/fixed.json"
PYTHONPATH=src python3 -B -m retrieval_replay repair "$out/change.json" "$out/fixed.json"
```

The first three checks each exit 1. Inspection shows `badge-v2` first among candidates and second in the final hits. The [plain checklist](src/retrieval_replay/plain.py) flags the same loss. Both checkers use the same validated data. Retrieval Replay adds before and after IDs, ranks, gains and remaining misses. No speed or accuracy advantage has been established.

A missing ranking leaves the decision open and exits 2. Replaying the complete export restores the evidence and the original HOLD (1). The repaired example passes with 2/2 (0). For a verified repair, require both exit 0 and a first line starting with `REPAIR VERIFIED`. This checks the same plan, identical baseline and removal of the loss. The original capture stays untouched. In automation, check the verdict and exit together. A failed import can also exit 1.

A `REVIEW` note means a reported stage had more candidates than the output returned within the requested limit. Check filtering and truncation. An intentional filter can produce the same pattern. Missing stage data leaves the cause unknown.

**PASS means no new ranking or refusal loss and all explicit final context requirements met on the new side.** Old misses can remain. You supply acceptable source editions for each question. Replay trusts recorded rankings and cannot verify documents, access rights or generated answers.

[Install and connect your system](docs/usage.md) · [Try a real Haystack index](docs/usage.md#haystack-example) · [Contribute a test](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [Roadmap](ROADMAP.md)

## Project status

Developer preview 0.1.0a8 · [MIT license](LICENSE). Use the CLI with trusted synthetic data. Report a problem with a small invented example in [Issues](https://github.com/arizen-dev/retrieval-replay/issues). [Report security issues privately](SECURITY.md). Support is best effort.
