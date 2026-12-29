# When to use Replay

Use Replay when a specific change might displace a required source. A held question gives you an ID to investigate even if another question improved. A PASS can include an unchanged miss. Set an absolute coverage target separately if the baseline is weak.

## When to use another check

| Decision | Better evidence |
| --- | --- |
| Can this reader access a source now? | Enforce authorization in the application and recheck at delivery. An allowlist examines recorded IDs after the fact. |
| Did the final request include the exception verbatim? | Compare the actual delivered bytes to trusted text. Stable IDs can hide truncation or changed content. |
| Did the model answer correctly? | Check individual claims against the source edition and assess refusals separately. |
| Which tool call supplied a result? | Inspect the ordered trace. Multiple calls or mixed retrievers need explicit attribution before comparison. |
| Will the service meet a latency target? | Measure the running service with representative traffic, payloads and concurrency. |

For a single invariant, a direct assertion against the captured list may suffice. Use native JSONL when you have stages or packed IDs. Provider projections discard those details. For larger studies, keep each question pair together, freeze the same policy across batches and account for every batch, including incomplete ones.

## Reproduce the local comparison

On Linux with Python 3.12 and SQLite FTS5, run from the source root. Add `--save NEW_DIR` to retain the 100 plans and 200 JSONL files. Otherwise the files are temporary.

```sh
PYTHONPATH=src python3 -B benchmarks/compare.py
```

[The benchmark](benchmarks/compare.py) indexes ten Markdown guides from this checkout. It runs each query against the whole guide and then restricts matching to lines starting with `#` in the same index. Both searches use OR across terms, FTS5 BM25 order, a source name tie-break and at most three hits. Each search writes its actual ranked IDs in a LangSmith retriever run shape. No SDK or service is required.

**Twenty queries, each reused 500 times.** Each query has one preselected navigation target shared across both searches. The 10,000 pairs exercise file processing and comparison in 100 batches of 100. There are only 20 distinct relevance judgments. Neither the short queries nor their labels constitute a sample of user traffic.

| Target position | Whole guide | Headings only |
| --- | ---: | ---: |
| First | 6,000 | 9,000 |
| Within three | 9,000 | 9,000 |

The same overall top-three count hides two losses. For `vehicle bulletin`, the paths guide fell from first to absent. For `embedding migration`, the search guide fell from third to absent. Both candidate lists were empty. These two unresolved retrieval failures account for all 1,000 held pairs. The 500 first-hit losses are included in those 1,000. No target was absent on both sides.

## What the extra check costs

The plain control independently reads the saved runs and plans with the standard library. It checks first place, membership in the three hits and a newly empty list. Replay uses `diff --format langsmith` on those same files. The script compares both ranks and the decision per question plus each batch exit. A discrepancy or unaccounted question fails the benchmark.

One local run with Python 3.12.13 and SQLite 3.50.4 measured the following wall times.

| Work | Seconds |
| --- | ---: |
| Index, run 20,000 searches and write plans and captures | 1.2181 |
| Plain control | 0.1879 |
| Replay CLI in the same process | 0.9675 |

Both checks reported 5,500 OK, 3,500 GAIN and 1,000 HOLD. All 100 batches held. There were zero row or batch discrepancies and zero unresolved comparisons. Peak RSS for the whole process was 22,688 KiB. Check order alternates by batch. Replay time includes argument parsing, scope validation, console formatting and reading the output back. Timings exclude interpreter startup and cleanup. File caching, host load, SQLite version and guide edits can change the results.

Keep the plain check for this fixed single-target rule if you control the inputs. Replay adds validation, scope checks and a reusable comparison format. This run measures no advantage in detecting these losses. It does not evaluate answer quality, production latency or live provider behavior.
