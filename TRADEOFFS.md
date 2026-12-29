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

From the source root on Linux with Python 3.12, run

```sh
PYTHONPATH=src python3 -B benchmarks/compare.py
```

[The benchmark](benchmarks/compare.py) generates 100 independent plans of 100 distinct questions each and 20,000 synthetic Responses records in temporary files. Each baseline ranks two file IDs in the same order. Every tenth candidate reverses them at a protected cutoff of one. The script checks all 100 batch exits and counts question lines separately.

One Linux run on Python 3.12.13 compared **10,000 pairs in 2.5697 seconds** with **19,200 KiB peak process RSS**. It counted **9,000 OK and 1,000 HOLD** rows. All 100 batches held. These counts verify the injected changes.

Elapsed wall time covers repeated in-process CLI parsing, file reads, validation, comparison, captured console output and row counting. It excludes input generation, interpreter startup and cleanup. Peak RSS includes setup and the interpreter. This run used short IDs, two hits, local files and no export. It measures neither a single 10,000-question plan nor live retrieval, other adapters, provider latency or production capacity. Host load and filesystem caching affect timing.
