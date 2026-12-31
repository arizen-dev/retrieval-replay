[AI SDLC & Org](https://github.com/arizen-dev/ai-delivery-lab) ↔ **[RAG & Evidence](https://github.com/arizen-dev/retrieval-replay)** ↔ [Agent Runtime](https://github.com/arizen-dev/agent-engineering-lab)

# Retrieval Replay

**Search still finds the right page. Why did the answer lose an important exception?**

Compare two search runs question by question. See where a required source slipped down the list or disappeared as the app built the model’s request.

[When do you actually need RAG?](WHEN_TO_USE_RAG.md) · [Try it in 60 seconds](#try-it-in-60-seconds) · [Ten decisions](#ten-decisions) · [Offline guide](docs/atlas.html)

The examples use fictional records. The Python checks run locally. To use the offline guide, download `docs/atlas.html` and open it in your browser.

## Try it in 60 seconds

A customer asks about returning an engraved item. The rule and its exception still rank first and second. Which one made it into the request?

From the project root on Linux with Python 3.12, run this without installing anything.

```sh
PYTHONPATH=src python3 -B -m retrieval_replay replay examples/context.json
```

Only the rule reached the recorded request. Look for **HOLD** (exit 1) and `context missing: exception`. Check how the app selected passages before changing the search algorithm.

**[Decide whether to ship][ship]** · See which questions lost evidence even when the overall score looks unchanged.

[ship]: docs/field-guide.md

**Follow a change.** [Compare two saved runs](#first-offline-run) (requires installed CLI) · [Find a ranking loss](ABLATION.md) · [Test a repair](#run-a-change-review).

**Check the evidence.** [Inspect bytes and citations](GROUNDING.md) or [follow a disputed fee through two turns](TRACE.md).

**Try a real search.** [Search the guides in this checkout](LEARN.md) and see what changes when you reorder the results.

## Compare your own runs

In a Python 3.12 virtual environment, install the CLI from the project root. Supply two [sanitized local captures](SECURITY.md) and a [plan](docs/usage.md#prepare-the-plan).

```sh
pip install -e .
retrieval-replay diff before.jsonl after.jsonl --plan plan.json
```

For retriever exports, add `--format llamaindex`, `--format otlp`, `--format langsmith` or `--format openai`. Both files need the same format and stable question IDs. These adapters capture ranks only. [Check the accepted export fields](ARCHITECTURE.md#export-contract). Add `--html diff.html` to save a standalone comparison in a new file.

[When a simpler check is enough and how to repeat the 10,000-pair measurement](TRADEOFFS.md)

Each capture has one UTF-8 JSON object per question. Store source IDs in rank order in `hits`. If you record which sources made it into the final model request, put those IDs in `context_ids`. For a complete example, see [Compare two saved runs](#first-offline-run).

## Five-minute review

- **Retrieval.** Did the search find every required source? If the requirements page never appeared, check indexing and access. If it slipped below the protected cutoff, inspect ranking.
- **Context.** If the page still ranks second but disappears from the request, inspect the template and space available for passages. Fetching more results may leave even less room.
- **Answer.** If the recorded IDs look right, compare the actual wording with the cited claim. Replay cannot tell whether the model saw the entire passage or answered faithfully.

## First offline run

A documentation team shortens the input for its package manual. All three questions still have the right sources in the first two hits. Which request changed?

With the [CLI installed](#compare-your-own-runs), paste this block into a fresh directory on Linux. It writes two fictional captures and a plan, then compares them. Keep the files for the [repair check](#run-a-change-review).

```sh
cat > before.jsonl <<'JSONL'
{"id":"install","hits":["setup","requirements"],"context_ids":["setup","requirements"]}
{"id":"upgrade","hits":["migration"],"context_ids":["migration"]}
{"id":"remove","hits":["uninstall"],"context_ids":["uninstall"]}
JSONL
sed 's/"context_ids":\["setup","requirements"\]/"context_ids":["setup"]/' before.jsonl > after.jsonl
cat > plan.json <<'JSON'
{
  "k": 2, "protect_k": 2,
  "allowed": {
    "before": ["setup","requirements","migration","uninstall"],
    "after": ["setup","requirements","migration","uninstall"]
  },
  "questions": [
    {"id":"install","text":"What do I need to install?","match":"all","require_context":true,
     "valid":{"before":["setup","requirements"],"after":["setup","requirements"]}},
    {"id":"upgrade","text":"How do I upgrade?","require_context":true,
     "valid":{"before":["migration"],"after":["migration"]}},
    {"id":"remove","text":"How do I remove it?","require_context":true,
     "valid":{"before":["uninstall"],"after":["uninstall"]}}
  ]
}
JSON
retrieval-replay diff before.jsonl after.jsonl --plan plan.json
```

Expect `HOLD` (exit 1) and `context missing: requirements`. All three questions still have their required sources in the first two hits. Only the installation request lost a source. The capture shows where the gap appears. Inspect the application to find its cause.

## Ten decisions

Before widening a pilot, reproduce the change on saved questions. Compare lookup and review cost per question with verified support at a fixed cutoff. Track protected losses, correct refusals and missing observations separately.

```mermaid
mindmap
  root((RAG and evidence))
    Prepare
      R01 Ingest and trace
      R02 Segment and pack
    Retrieve
      R03 Lexical search
      R04 Semantic candidates
      R05 Fuse and rerank
      R06 SQL and paths
    Control
      R07 Correct and filter
      R08 Route a query
    Verify
      R09 Evaluate by slice
      R10 Diagnose and repair
```

- **Prepare** [R01 Ingest and trace](#r01) · [R02 Segment and pack](#r02)
- **Retrieve** [R03 Lexical search](#r03) · [R04 Semantic candidates](#r04) · [R05 Fuse and rerank](#r05) · [R06 SQL and paths](#r06)
- **Control** [R07 Correct and filter](#r07) · [R08 Route a query](#r08)
- **Verify** [R09 Evaluate by slice](#r09) · [R10 Diagnose and repair](#r10)

- Leader · [R04](#r04) → [R08](#r08) → [R09](#r09) → [R10](#r10)
- Builder · [R01](#r01) → [R02](#r02) → [R03](#r03) → [R04](#r04) → [R05](#r05) → [R06](#r06) → [R07](#r07) → [R08](#r08) → [R10](#r10)
- Operator · [R01](#r01) → [R02](#r02) → [R05](#r05) → [R07](#r07) → [R09](#r09) → [R10](#r10)

| Decision | [Runnable in lab] | [Decision guide / Blueprint] |
|---|---|---|
| [R01 Ingest and trace](#r01) | Import ranks and detect a same-length edit. [test_adapters.py](tests/test_adapters.py) · [test_drift.py](tests/test_drift.py) | [Did the source change under a stable ID?](#r01) A rank export cannot authenticate the original bytes. |
| [R02 Segment and pack](#r02) | Compare grouping, packing and clipped bytes at a UTF-8 boundary. [test_chunks.py](tests/test_chunks.py) · [test_packing.py](tests/test_packing.py) | [Did the exception fit?](#r02) Candidate membership cannot prove final delivery. |
| [R03 Lexical search](#r03) | SQLite FTS5 loses the protected first result when search expands from headings to full guides. [test_learn.py](tests/test_learn.py) | [Which fields should be searched?](#r03) One navigation question cannot establish the better field policy. |
| [R04 Semantic candidates](#r04) | Compare trigram cosine with supplied, simulated dense ranks in separate exercises. [test_learn.py](tests/test_learn.py) · [test_compare.py](tests/test_compare.py) | [What produced the candidate list?](#r04) Neither exercise measures trained embedding quality. |
| [R05 Fuse and rerank](#r05) | Fuse lists and separate rank loss from packing loss. [test_compare.py](tests/test_compare.py) · [test_learn.py](tests/test_learn.py) | [Did the source move or disappear?](#r05) A reranker cannot recover an absent candidate. |
| [R06 SQL and paths](#r06) | Two paths to N on day 8 collapse to one on day 10. [test_paths.py](tests/test_paths.py) · [test_learn.py](tests/test_learn.py) | [Does a matching destination prove the path?](#r06) A final ID alone hides the intermediate vehicle and date. |
| [R07 Correct and filter](#r07) | Conflict holds despite stable ranks. Test withdrawal separately. [test_turns.py](tests/test_turns.py) · [test_drift.py](tests/test_drift.py) | [Can a rank pass hide a conflict?](#r07) A recorded conflict flag cannot enforce access in the serving application. |
| [R08 Route a query](#r08) | An alias adds a call. Price it on a frozen split. [test_trial.py](tests/test_trial.py) · [test_expansion.py](tests/test_expansion.py) | [Is an extra lookup worth its cost?](#r08) A new query mix can reverse the preferred route. |
| [R09 Evaluate by slice](#r09) | The protected first-hit loss holds the expanded route even with both questions complete. [test_trial.py](tests/test_trial.py) · [test_report.py](tests/test_report.py) | [May an aggregate gain erase a regression?](#r09) This local sample cannot establish a production threshold. |
| [R10 Diagnose and repair](#r10) | Check missing context, bytes, citations and repair. [test_context.py](tests/test_context.py) · [test_grounding.py](tests/test_grounding.py) · [test_diff.py](tests/test_diff.py) | [Where did the required evidence disappear?](#r10) A missing observation cannot prove omission. Matching IDs cannot establish that an answer follows from the source. |

If an exception disappears, Retrieval locates the loss, the agent should withhold the action and the delivery owner decides whether to reverse the release. Each project checks its own part of that decision.

Each decision links to a local check and explains what its result means.

## Where the checks fit

Your application enforces access and records the results. Replay joins both captures by question ID in plan order. If you have ranks alone, omit `context_ids` and leave `require_context` out of the plan. An empty list records an observed empty input.

<img src="docs/figures/overview.png" width="382" alt="The app records ranked and selected source IDs before and after a change. Replay checks each question against the plan, then tests repairs against the same starting run.">

[Figure source (D2)](docs/figures/overview.d2) · [Open full size](docs/figures/overview.png)

HOLD means a protected result got worse or a required check failed. Missing required observations give INCONCLUSIVE unless another row exposes a source outside the allowed scope, which gives HOLD. A PASS can still leave an older miss unresolved. [Check the wording](docs/field-guide.md#check-the-actual-wording) and [verify the answer](docs/operations.md#verify-the-last-handoff) separately.

## Choose a route

- **Choosing between searches.** [Predict the decision at one result per query](TRADEOFFS.md#can-a-better-score-still-block-a-change), then run both searches on the local guides. [Check whether extra searches pay off](TRADEOFFS.md#should-a-partial-match-trigger-another-search) on a separate set of links.

- **Designing a retriever.** [Choose a baseline](docs/map.md#choose-a-baseline) and [decide when another stage is worth its cost](docs/map.md#when-to-add-another-stage).
- **Investigating a regression.** [Find the symptom](docs/map.md#diagnose-a-failure) and [compare individual questions](docs/field-guide.md#same-score-different-questions).
- **Testing your system.** Use [saved results](docs/usage.md#start-without-http) or [local endpoints](docs/usage.md#capture-and-review). [Calculate coverage](docs/field-guide.md#evaluate-a-release) and [record the release decision](docs/field-guide.md#reuse-the-worksheet).

## Topic index

| Field | Guides and exercises |
| --- | --- |
| Prepare | [Source versions and permissions](docs/map.md#prepare-the-corpus) · [Parsing, chunking and parent retrieval](docs/chunking.md) |
| Search | [Query planning and corrective retrieval](docs/query-planning.md) · [Sparse, dense and hybrid search](docs/search.md) · [Embedding and index migration](docs/search.md#migrate-embeddings-and-indexes) |
| Rank | [Reciprocal rank fusion](docs/search.md#recompute-a-fusion-decision) · [Cross-encoder reranking](docs/cross-encoders.md) |
| Connect evidence | [SQL, graph paths and entity identity](docs/paths.md) · [Multi-vector, multimodal and federated retrieval](docs/paths.md#if-one-lookup-cannot-finish-the-job) |
| Answer | [Context packing](docs/field-guide.md#inspect-the-packed-bytes) · [Generation, citation and abstention](docs/operations.md) |
| Operate | [Evaluation and splits](docs/operations.md#design-the-comparison) · [Monitoring, cost and rollback](docs/operations.md#run-and-recover) · [CLI and Haystack](docs/usage.md) |

## Run a change review

Use the files from the [offline run](#first-offline-run). Run each line separately. The first comparison and its replay deliberately exit 1. For a control, reuse the intact capture as the corrected output. In a real review, substitute a fresh capture from the repaired application.

```sh
retrieval-replay diff before.jsonl after.jsonl --plan plan.json --export broken.json
retrieval-replay replay broken.json --plain
retrieval-replay diff before.jsonl before.jsonl --plan plan.json --export fixed.json
retrieval-replay repair broken.json fixed.json
```

Look for `REPAIR VERIFIED` and exit 0. Keep the plan and baseline unchanged. Read the verdict alongside the exit code. Missing observations or invalid input can give INCONCLUSIVE (2). An import failure can also exit 1.

[Design and optimize a retrieval pipeline](docs/optimization.md) · [System map](docs/map.md) · [Build a local trial](docs/optimization.md#build-a-local-trial)

For practice, [compare two rankings](docs/exercises/first-run.md), [try a second search](docs/exercises/ferry.md) or [check the recorded wording](docs/exercises/museum.md).

[Install](docs/usage.md#install-from-source) · [HTML, JSON and CSV reports](docs/field-guide.md#find-the-missing-page) · [Contribute](CONTRIBUTING.md) · [Changes](CHANGELOG.md) · [Roadmap](ROADMAP.md)

## Project status

Developer preview 0.1.0a9 · [MIT license](LICENSE). Use synthetic inputs for service tests. Report a problem with a small invented example in [Issues](https://github.com/arizen-dev/retrieval-replay/issues). [Report security issues privately](SECURITY.md). Support is best effort.

## R01

**Did the source change under a stable ID?** Index owner · The exported ranks match and a replacement has the same length. Is the index current?

<details>
<summary>R01-1 [Runnable in lab] · Reveal the check</summary>

The adapters preserve ranks. An equal-length body edit returns stale until the affected tenant rebuilds. The other tenant retains its version.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_adapters test_drift
```

[benchmarks/drift.py](benchmarks/drift.py) · [test_adapters.py](tests/test_adapters.py) · [test_drift.py](tests/test_drift.py)

</details>

**R01-2 [Decision guide / Blueprint]** Validate provenance and unseen layouts separately. Test OCR against known regions before indexing.

**Limit.** A rank export cannot authenticate the original bytes.

[Next · R02](#r02) · [Back to ten decisions](#ten-decisions)

## R02

**Did the exception fit?** Application owner · The pool closure ranks with the hours. Does reducing 45 bytes to 44 keep both?

<details>
<summary>R02-1 [Runnable in lab] · Reveal the check</summary>

At 45 bytes both lines fit. At 44 the section still ranks but only hours arrive. Fixed pairs can miss the closure earlier. A separate check catches clipped UTF-8.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_chunks test_packing
```

[examples/chunks.py](examples/chunks.py) · [test_chunks.py](tests/test_chunks.py) · [test_packing.py](tests/test_packing.py)

The figure uses a different example. In [the reranking comparison](examples/compare.py), the hours and fee need 115 bytes together. Only 112 are available.

![In the comparison fixture one source falls below rank two. Another stays in the first two hits but misses the byte budget.](docs/figures/evidence.png)

[Full PNG](docs/figures/evidence.png) · [Editable D2](docs/figures/evidence.d2)

</details>

**R02-2 [Decision guide / Blueprint]** Compare semantic splitting or parent expansion on observed misses at the same budget.

**Limit.** Candidate membership cannot prove final delivery.

[Next · R03](#r03) · [Back to ten decisions](#ten-decisions)

## R03

**Which fields should be searched?** Search engineer · Would including the whole guide preserve the first hit for “system map”?

<details>
<summary>R03-1 [Runnable in lab] · Reveal the check</summary>

SQLite FTS5 loses the protected first result when search expands from headings to full guides. The same loss appears across capture formats.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_learn
```

[benchmarks/learn.py](benchmarks/learn.py) · [test_learn.py](tests/test_learn.py)

</details>

**R03-2 [Decision guide / Blueprint]** Check language, corpus scale and production index choices on held queries.

**Limit.** One navigation question cannot establish the better field policy.

[Next · R04](#r04) · [Back to ten decisions](#ten-decisions)

## R04

**What produced the candidate list?** Search engineer · Does a vector of character counts demonstrate semantic retrieval?

<details>
<summary>R04-1 [Runnable in lab] · Reveal the check</summary>

The local control scores character trigrams by cosine. The comparison exercise supplies simulated dense ranks. Both can contribute candidates without running a trained encoder.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_learn test_compare
```

[benchmarks/learn.py](benchmarks/learn.py) · [test_learn.py](tests/test_learn.py) · [test_compare.py](tests/test_compare.py)

</details>

**R04-2 [Decision guide / Blueprint]** Evaluate embeddings, vector serving and approximate recall against exact search before paying for scale.

**Limit.** Neither exercise measures trained embedding quality.

[Next · R05](#r05) · [Back to ten decisions](#ten-decisions)

## R05

**Did the source move or disappear?** Ranking owner · The fused pool is unchanged. Can a reorder alone lose the protected result?

<details>
<summary>R05-1 [Runnable in lab] · Reveal the check</summary>

The search guide moves from first to third. In the separate simulated comparison one loss occurs at rank and another at packing despite a top-two hit.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_compare test_learn
```

[examples/compare.py](examples/compare.py) · [test_compare.py](tests/test_compare.py) · [test_learn.py](tests/test_learn.py)

 [Reopen the ranking and packing comparison](#r02).

</details>

**R05-2 [Decision guide / Blueprint]** Hold the candidate pool and byte budget fixed before comparing a trained reranker and live latency.

**Limit.** A reranker cannot recover an absent candidate.

[Next · R06](#r06) · [Back to ten decisions](#ten-decisions)

## R06

**Does a matching destination prove the path?** Data owner · On day 8 how many east vehicles connect motor M to bulletin N?

<details>
<summary>R06-1 [Runnable in lab] · Reveal the check</summary>

Two paths reach N on day 8. Only v2 remains on day 10. West reaches Z. Removing an earlier navigation hop also breaks the destination lookup.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_paths test_learn
```

[examples/paths.py](examples/paths.py) · [test_paths.py](tests/test_paths.py) · [test_learn.py](tests/test_learn.py)

</details>

**R06-2 [Decision guide / Blueprint]** Start with a dated scoped join. Require an unresolved path question before introducing graph extraction or storage.

**Limit.** A final ID alone hides the intermediate vehicle and date.

[Next · R07](#r07) · [Back to ten decisions](#ten-decisions)

## R07

**Can a rank pass hide a conflict?** Policy owner · Ranks are intact but two current notices disagree. Should the request proceed?

<details>
<summary>R07-1 [Runnable in lab] · Reveal the check</summary>

Rank protection passes while typed evidence holds the conflicting editions. A corrected edition clears the conflict. Withdrawal and unknown authority are distinct controls.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_turns test_drift
```

[examples/turns.py](examples/turns.py) · [test_turns.py](tests/test_turns.py) · [test_drift.py](tests/test_drift.py)

</details>

**R07-2 [Decision guide / Blueprint]** Enforce fresh access before serving. Stop on withdrawal. Permit a bounded retry only for an observable search gap.

**Limit.** A recorded conflict flag cannot enforce access in the serving application.

[Next · R08](#r08) · [Back to ten decisions](#ten-decisions)

## R08

**Is an extra lookup worth its cost?** Search owner · An alias supplies a missing page. What did that gain cost?

<details>
<summary>R08-1 [Runnable in lab] · Reveal the check</summary>

One trial moves from 1/2 complete in two calls to 2/2 in three. The frozen navigation comparison prices errors, blanks and extra calls independently.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_trial test_expansion
```

[examples/trial.py](examples/trial.py) · [test_trial.py](tests/test_trial.py) · [test_expansion.py](tests/test_expansion.py)

</details>

**R08-2 [Decision guide / Blueprint]** Declare call limits and costs before comparing a learned router or federating stores.

**Limit.** A new query mix can reverse the preferred route.

[Next · R09](#r09) · [Back to ten decisions](#ten-decisions)

## R09

**May an aggregate gain erase a regression?** Release reviewer · Coverage reaches 2/2 but walk loses its first result. Would you promote?

<details>
<summary>R09-1 [Runnable in lab] · Reveal the check</summary>

The protected first-hit loss holds the expanded route even with both questions complete. The gain without displacement passes.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_trial test_report
```

[examples/trial.py](examples/trial.py) · [test_trial.py](tests/test_trial.py) · [test_report.py](tests/test_report.py)

</details>

**R09-2 [Decision guide / Blueprint]** Freeze a release floor on independently judged traffic. Review paired losses and missing observations by slice.

**Limit.** This local sample cannot establish a production threshold.

[Next · R10](#r10) · [Back to ten decisions](#ten-decisions)

## R10

**Where did the required evidence disappear?** Application owner · The installation guide still ranks alongside its prerequisites. What happens if the application stops recording the assembled request?

<details>
<summary>R10-1 [Runnable in lab] · Reveal the check</summary>

Recorded omission holds. Missing capture leaves delivery unknown. Restoring the original context passes. Byte and citation checks can catch changes under stable IDs.

```sh
PYTHONPATH=src:tests python3 -B -m unittest -v test_context test_grounding test_diff
```

Here `OK` means the tests reproduced the expected decisions, including holds. [See a hold directly](#try-it-in-60-seconds).

[examples/packing.py](examples/packing.py) · [test_context.py](tests/test_context.py) · [test_grounding.py](tests/test_grounding.py) · [test_diff.py](tests/test_diff.py)

[Run the three-question example](#first-offline-run) and [check delivered bytes](GROUNDING.md).

![Compare captured ranks and packed IDs against a plan. Recheck a repair against the same baseline. The model answer stays outside this check.](docs/figures/overview.png)

[Full PNG](docs/figures/overview.png) · [Editable D2](docs/figures/overview.d2)

</details>

**R10-2 [Decision guide / Blueprint]** Ask for the assembly record, authenticate the manifest and verify the repair against the same baseline. Review each cited claim separately.

**Limit.** A missing observation cannot prove omission. Matching IDs cannot establish that an answer follows from the source.

[Next · R01](#r01) · [Back to ten decisions](#ten-decisions)

## What this doesn't do

Replay compares recorded evidence. Your application enforces access. Missing context records leave delivery unknown. Matching IDs alone cannot establish that the text was complete or the answer correct.
